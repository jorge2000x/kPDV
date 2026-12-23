"""Repositório de auditoria. Plano 12."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import id_inserido


@dataclass
class RegistroAuditoria:
    id: int
    usuario_id: int | None
    acao: str
    detalhe: str | None
    criado_em: str


def registrar(conn: sqlite3.Connection, usuario_id: int | None, acao: str, detalhe: str | None = None) -> int:
    cur = conn.execute(
        "INSERT INTO auditoria (usuario_id, acao, detalhe) VALUES (?, ?, ?)",
        (usuario_id, acao, detalhe),
    )
    return id_inserido(cur)


def listar(
    conn: sqlite3.Connection, usuario_id: int | None = None, acao: str | None = None, limite: int = 100
) -> list[RegistroAuditoria]:
    sql = "SELECT * FROM auditoria WHERE 1=1"
    params: list = []
    if usuario_id is not None:
        sql += " AND usuario_id = ?"
        params.append(usuario_id)
    if acao:
        sql += " AND acao = ?"
        params.append(acao)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limite)
    return [
        RegistroAuditoria(
            id=r["id"],
            usuario_id=r["usuario_id"],
            acao=r["acao"],
            detalhe=r["detalhe"],
            criado_em=r["criado_em"],
        )
        for r in conn.execute(sql, params)
    ]
