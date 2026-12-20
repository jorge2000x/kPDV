"""Repositório de usuários. Hash de senha vem de domain/seguranca.py."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import id_inserido
from src.domain import seguranca as seg
from src.domain.erros import DuplicateError, RegraDeNegocioError, ResourceNotFoundError


@dataclass
class Usuario:
    id: int
    nome: str
    login: str
    papel: str  # 'admin' | 'caixa' | 'garcom'
    ativo: bool


def criar(conn: sqlite3.Connection, nome: str, login: str, senha: str, papel: str) -> int:
    if papel not in seg.PAPEIS:
        raise RegraDeNegocioError(f"papel inválido: {papel!r}")
    min_len = 4 if login == "pin" else 8
    if not senha or len(senha) < min_len:
        raise RegraDeNegocioError(f"senha deve ter pelo menos {min_len} caracteres")
    try:
        cur = conn.execute(
            "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES (?, ?, ?, ?)",
            (nome, login, seg.hash_senha(senha), papel),
        )
    except sqlite3.IntegrityError:
        raise DuplicateError(f"login {login!r} já existe") from None
    return id_inserido(cur)


def autenticar(conn: sqlite3.Connection, login: str, senha: str) -> Usuario | None:
    row = conn.execute("SELECT * FROM usuarios WHERE login = ? AND ativo = 1", (login,)).fetchone()
    if row is None:
        return None
    if not seg.verificar_senha(senha, row["senha_hash"]):
        return None
    return Usuario(
        id=row["id"],
        nome=row["nome"],
        login=row["login"],
        papel=row["papel"],
        ativo=bool(row["ativo"]),
    )


def pin_disponivel(conn: sqlite3.Connection, pin: str, exceto_usuario_id: int | None = None) -> bool:
    """True se nenhum OUTRO usuário ativo já usa este PIN.

    Hash salgado não se compara por igualdade: verifica cada PIN ativo. Com PIN
    repetido, ``autenticar_pin`` devolveria sempre o primeiro e o outro usuário
    nunca conseguiria entrar.
    """
    rows = conn.execute("SELECT id, pin_hash FROM usuarios WHERE ativo = 1 AND pin_hash IS NOT NULL").fetchall()
    for row in rows:
        if exceto_usuario_id is not None and row["id"] == exceto_usuario_id:
            continue
        if seg.verificar_senha(pin, row["pin_hash"]):
            return False
    return True


def definir_pin(conn: sqlite3.Connection, usuario_id: int, pin: str) -> None:
    """Define o PIN rápido (4–6 dígitos) do usuário, com hash scrypt. PIN único entre usuários ativos."""
    obter_por_id(conn, usuario_id)  # levanta se não existir
    hash_pin = seg.hash_pin(pin)  # valida formato antes de checar unicidade
    if not pin_disponivel(conn, pin, exceto_usuario_id=usuario_id):
        raise DuplicateError("PIN já está em uso por outro usuário")
    conn.execute("UPDATE usuarios SET pin_hash = ? WHERE id = ?", (hash_pin, usuario_id))


def autenticar_pin(conn: sqlite3.Connection, pin: str) -> Usuario | None:
    """Autentica pelo PIN pessoal do usuário (``pin_hash``), sem login compartilhado."""
    rows = conn.execute("SELECT * FROM usuarios WHERE ativo = 1 AND pin_hash IS NOT NULL").fetchall()
    for row in rows:
        if seg.verificar_senha(pin, row["pin_hash"]):
            return Usuario(
                id=row["id"],
                nome=row["nome"],
                login=row["login"],
                papel=row["papel"],
                ativo=bool(row["ativo"]),
            )
    return None


def listar(conn: sqlite3.Connection, incluir_inativos: bool = False) -> list[Usuario]:
    sql = "SELECT id, nome, login, papel, ativo FROM usuarios"
    if not incluir_inativos:
        sql += " WHERE ativo = 1"
    sql += " ORDER BY nome"
    return [
        Usuario(id=r["id"], nome=r["nome"], login=r["login"], papel=r["papel"], ativo=bool(r["ativo"]))
        for r in conn.execute(sql)
    ]


def desativar(conn: sqlite3.Connection, usuario_id: int) -> None:
    conn.execute("UPDATE usuarios SET ativo = 0 WHERE id = ?", (usuario_id,))


def reativar(conn: sqlite3.Connection, usuario_id: int) -> None:
    from src.db.database import transaction

    with transaction(conn):
        conn.execute("UPDATE usuarios SET ativo = 1 WHERE id = ?", (usuario_id,))


def atualizar(conn: sqlite3.Connection, usuario_id: int, nome: str, papel: str) -> None:
    from src.db.database import transaction

    if papel not in seg.PAPEIS:
        raise RegraDeNegocioError(f"papel inválido: {papel!r}")
    with transaction(conn):
        conn.execute(
            "UPDATE usuarios SET nome = ?, papel = ? WHERE id = ?",
            (nome, papel, usuario_id),
        )


def obter_por_id(conn: sqlite3.Connection, usuario_id: int) -> Usuario:
    row = conn.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"usuário id={usuario_id} não encontrado")
    return Usuario(
        id=row["id"],
        nome=row["nome"],
        login=row["login"],
        papel=row["papel"],
        ativo=bool(row["ativo"]),
    )


def alterar_senha(conn: sqlite3.Connection, usuario_id: int, senha_nova: str) -> None:
    user = obter_por_id(conn, usuario_id)
    min_len = 4 if user.login == "pin" else 8
    if len(senha_nova) < min_len:
        raise RegraDeNegocioError(f"senha deve ter pelo menos {min_len} caracteres")
    conn.execute(
        "UPDATE usuarios SET senha_hash = ? WHERE id = ?",
        (seg.hash_senha(senha_nova), usuario_id),
    )
