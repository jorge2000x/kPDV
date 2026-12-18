"""Repositório de usuários com hash scrypt (sem MD5/SHA simples)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from dataclasses import dataclass

from src.domain.erros import DuplicateError, RegraDeNegocioError, ResourceNotFoundError


@dataclass
class Usuario:
    id: int
    nome: str
    login: str
    papel: str  # 'admin' | 'caixa' | 'garcom'
    ativo: bool


def _hash_senha(senha: str, salt: bytes | None = None) -> str:
    if salt is None:
        salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    dk = hashlib.scrypt(senha.encode(), salt=salt, n=n, r=r, p=p, dklen=64)
    return f"scrypt${n}${r}${p}${salt.hex()}${dk.hex()}"


def _verificar_senha(senha: str, hash_armazenado: str) -> bool:
    try:
        partes = hash_armazenado.split("$")
        if partes[0] != "scrypt":
            return False
        n, r, p = int(partes[1]), int(partes[2]), int(partes[3])
        salt = bytes.fromhex(partes[4])
        hash_esperado = bytes.fromhex(partes[5])
        dk = hashlib.scrypt(senha.encode(), salt=salt, n=n, r=r, p=p, dklen=len(hash_esperado))
        return hmac.compare_digest(dk, hash_esperado)
    except (ValueError, IndexError):
        return False


def criar(conn: sqlite3.Connection, nome: str, login: str, senha: str, papel: str) -> int:
    if papel not in ("admin", "caixa", "garcom"):
        raise RegraDeNegocioError(f"papel inválido: {papel!r}")
    if not senha or len(senha) < 4:
        raise RegraDeNegocioError("senha deve ter pelo menos 4 caracteres")
    try:
        cur = conn.execute(
            "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES (?, ?, ?, ?)",
            (nome, login, _hash_senha(senha), papel),
        )
    except sqlite3.IntegrityError:
        raise DuplicateError(f"login {login!r} já existe") from None
    return cur.lastrowid


def autenticar(conn: sqlite3.Connection, login: str, senha: str) -> Usuario | None:
    row = conn.execute("SELECT * FROM usuarios WHERE login = ? AND ativo = 1", (login,)).fetchone()
    if row is None:
        return None
    if not _verificar_senha(senha, row["senha_hash"]):
        return None
    return Usuario(
        id=row["id"], nome=row["nome"], login=row["login"],
        papel=row["papel"], ativo=bool(row["ativo"]),
    )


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


def obter_por_id(conn: sqlite3.Connection, usuario_id: int) -> Usuario:
    row = conn.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"usuário id={usuario_id} não encontrado")
    return Usuario(
        id=row["id"], nome=row["nome"], login=row["login"],
        papel=row["papel"], ativo=bool(row["ativo"]),
    )
