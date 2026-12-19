"""Conexão SQLite (WAL), migrações versionadas e backup consistente.

Módulo sem dependência de Qt: pode ser usado em testes, scripts e workers.
A conexão é aberta em modo autocommit (``isolation_level=None``); use
``transaction(conn)`` para blocos atômicos (``BEGIN IMMEDIATE``).
"""

from __future__ import annotations

import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_MIGRATION_RE = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")

PRAGMAS = (
    "PRAGMA journal_mode = WAL",
    "PRAGMA synchronous = NORMAL",
    "PRAGMA foreign_keys = ON",
    "PRAGMA busy_timeout = 5000",
)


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
    """Transação atômica que já reserva o lock de escrita (evita deadlock em upgrade)."""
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


def migrate(conn: sqlite3.Connection) -> list[int]:
    """Aplica as migrações pendentes, cada uma em sua transação. Retorna as versões aplicadas."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " versao INTEGER PRIMARY KEY,"
        " nome TEXT NOT NULL,"
        " aplicada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))"
    )
    ja_aplicadas = {r["versao"] for r in conn.execute("SELECT versao FROM schema_migrations")}
    aplicadas: list[int] = []
    for versao, nome, arq in _listar_migracoes():
        if versao in ja_aplicadas:
            continue
        sql = arq.read_text(encoding="utf-8")
        registro = f"INSERT INTO schema_migrations (versao, nome) VALUES ({versao}, '{nome}');"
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
