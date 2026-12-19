"""Repositório de mesas com dados agregados de pedidos abertos. Plano 04."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class MesaInfo:
    mesa_id: int
    numero: int
    identificacao: str
    status: str
    total_centavos: int = 0
    aberta_desde: str | None = None
    itens_count: int = 0


def listar_com_pedidos(conn: sqlite3.Connection) -> list[MesaInfo]:
    """Lista mesas com dados do pedido aberto (query agregada, sem N+1)."""
    rows = conn.execute(
        """SELECT m.id, m.numero, m.identificacao, m.status,
                  p.id AS pedido_id, p.criado_em, p.total_centavos,
                  (SELECT COUNT(*) FROM itens_pedido i
                   WHERE i.pedido_id = p.id AND i.cancelado_em IS NULL) AS itens_count
           FROM mesas m
           LEFT JOIN pedidos p ON p.mesa_id = m.id AND p.status = 'aberto'
           ORDER BY m.numero"""
    ).fetchall()
    return [
        MesaInfo(
            mesa_id=r["id"], numero=r["numero"], identificacao=r["identificacao"],
            status=r["status"], total_centavos=r["total_centavos"] or 0,
            aberta_desde=r["criado_em"], itens_count=r["itens_count"] or 0,
        )
        for r in rows
    ]
