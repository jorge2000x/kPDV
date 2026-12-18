"""Repositório de mesas."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError


@dataclass
class Mesa:
    id: int
    numero: int
    identificacao: str
    status: str  # 'livre' | 'ocupada' | 'fechamento'


def criar_mesa(conn: sqlite3.Connection, numero: int, identificacao: str) -> int:
    try:
        cur = conn.execute(
            "INSERT INTO mesas (numero, identificacao) VALUES (?, ?)",
            (numero, identificacao),
        )
    except sqlite3.IntegrityError:
        raise RegraDeNegocioError(f"mesa número {numero} já existe") from None
    return cur.lastrowid


def listar_mesas(conn: sqlite3.Connection, status: str | None = None) -> list[Mesa]:
    sql = "SELECT * FROM mesas"
    params: list = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY numero"
    return [
        Mesa(id=r["id"], numero=r["numero"], identificacao=r["identificacao"], status=r["status"])
        for r in conn.execute(sql, params)
    ]


def obter_mesa(conn: sqlite3.Connection, mesa_id: int) -> Mesa:
    row = conn.execute("SELECT * FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"mesa id={mesa_id} não encontrada")
    return Mesa(id=row["id"], numero=row["numero"], identificacao=row["identificacao"], status=row["status"])


def atualizar_status(conn: sqlite3.Connection, mesa_id: int, status: str) -> None:
    if status not in ("livre", "ocupada", "fechamento"):
        raise RegraDeNegocioError(f"status inválido: {status!r}")
    conn.execute("UPDATE mesas SET status = ? WHERE id = ?", (status, mesa_id))
