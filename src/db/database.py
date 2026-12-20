"""Conexão SQLite (WAL), migrações versionadas e backup consistente.

Módulo sem dependência de Qt: pode ser usado em testes, scripts e workers.
A conexão é aberta em modo autocommit (``isolation_level=None``); use
``transaction(conn)`` para blocos atômicos (``BEGIN IMMEDIATE``).
"""

from __future__ import annotations

import os
import re
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_MIGRATION_RE = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")

PRAGMAS = (
    "PRAGMA journal_mode = WAL",
    "PRAGMA synchronous = NORMAL",
    "PRAGMA foreign_keys = ON",
    "PRAGMA busy_timeout = 5000",
)


def id_inserido(cursor: sqlite3.Cursor) -> int:
    """Id da última linha inserida. Após um INSERT o ``lastrowid`` sempre existe;
    se vier ``None`` é bug de uso, então falha alto em vez de propagar ``None``."""
    rowid = cursor.lastrowid
    if rowid is None:
        raise RuntimeError("lastrowid ausente após INSERT")
    return rowid


def connect(path: str | Path) -> sqlite3.Connection:
    """Abre o banco com os PRAGMAs obrigatórios. ``":memory:"`` é aceito (testes)."""
    path_str = str(path)
    conn = sqlite3.connect(path_str, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    for pragma in PRAGMAS:
        conn.execute(pragma)
    if path_str != ":memory:" and os.path.exists(path_str):
        os.chmod(path_str, 0o600)
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Transação atômica que já reserva o lock de escrita (evita deadlock em upgrade).

    Reentrante: se a conexão já estiver em transação, usa SAVEPOINT em vez de
    um segundo BEGIN — assim um repo pode chamar outro repo transacional dentro
    do seu próprio bloco sem erro de "cannot start a transaction within a
    transaction". Nunca use ``with conn:`` para atomicidade: a conexão é
    aberta em autocommit (``isolation_level=None``), então o context manager
    do sqlite3 não inicia transação nenhuma.
    """
    if conn.in_transaction:
        nome = f"kpdv_sp_{uuid.uuid4().hex[:12]}"
        conn.execute(f"SAVEPOINT {nome}")
        try:
            yield conn
        except BaseException:
            conn.execute(f"ROLLBACK TO {nome}")
            conn.execute(f"RELEASE {nome}")
            raise
        else:
            conn.execute(f"RELEASE {nome}")
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")


def _listar_migracoes() -> list[tuple[int, str, Path]]:
    achadas = []
    for arq in sorted(MIGRATIONS_DIR.glob("*.sql")):
        m = _MIGRATION_RE.match(arq.name)
        if not m:
            raise ValueError(f"Nome de migração inválido: {arq.name} (use NNN_nome.sql)")
        achadas.append((int(m.group(1)), m.group(2), arq))
    versoes = [v for v, _, _ in achadas]
    if len(versoes) != len(set(versoes)):
        raise ValueError("Versões de migração duplicadas")
    return achadas


def _backup_pre_migration(conn: sqlite3.Connection) -> Path | None:
    """Backup do banco existente antes de aplicar migrações pendentes (gate M0).

    Só faz sentido para banco em arquivo que já tem versão aplicada: banco
    novo/``:memory:`` não tem o que perder. O backup fica em
    ``<pasta do banco>/backup/pre-migration-<timestamp>.db`` (0600).
    """
    row = conn.execute("PRAGMA database_list").fetchone()
    caminho = row["file"] if row else None
    if not caminho or caminho == ":memory:":
        return None
    origem = Path(caminho)
    if not origem.exists():
        return None
    destino_dir = origem.parent / "backup"
    destino_dir.mkdir(parents=True, exist_ok=True)
    destino = destino_dir / f"pre-migration-{datetime.now():%Y%m%d-%H%M%S}.db"
    dest_conn = sqlite3.connect(str(destino))
    try:
        conn.backup(dest_conn)
    finally:
        dest_conn.close()
    os.chmod(destino, 0o600)
    return destino


def migrate(conn: sqlite3.Connection) -> list[int]:
    """Aplica as migrações pendentes, cada uma em sua transação. Retorna as versões aplicadas.

    Idempotente (versões registradas em ``schema_migrations``). Antes de aplicar
    qualquer migração pendente sobre um banco existente, cria backup automático
    em ``backup/pre-migration-<timestamp>.db``.
    """
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " versao INTEGER PRIMARY KEY,"
        " nome TEXT NOT NULL,"
        " aplicada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))"
    )
    ja_aplicadas = {r["versao"] for r in conn.execute("SELECT versao FROM schema_migrations")}
    pendentes = [m for m in _listar_migracoes() if m[0] not in ja_aplicadas]
    if pendentes and ja_aplicadas:
        _backup_pre_migration(conn)
    aplicadas: list[int] = []
    for versao, nome, arq in pendentes:
        if versao in ja_aplicadas:
            continue
        sql = arq.read_text(encoding="utf-8")
        registro = f"INSERT INTO schema_migrations (versao, nome) VALUES ({versao}, '{nome}');"  # noqa: S608 — migrações vêm de arquivos do repositório
        try:
            conn.executescript(f"BEGIN IMMEDIATE;\n{sql}\n{registro}\nCOMMIT;")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        aplicadas.append(versao)
    # Executa seed idempotente após migrações (fase M0, S-2)
    from src.db import seed

    seed.executar_seed(conn)
    return aplicadas


def backup(conn: sqlite3.Connection, destino: str | Path) -> Path:
    """Snapshot consistente via API ``.backup`` do SQLite (seguro com o app em uso)."""
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    dest_conn = sqlite3.connect(str(destino))
    try:
        conn.backup(dest_conn)
    finally:
        dest_conn.close()
    os.chmod(destino, 0o600)
    return destino
