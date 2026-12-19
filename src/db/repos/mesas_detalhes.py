"""Repositório de mesas com dados agregados de pedidos abertos. Plano 04.

Com múltiplas comandas por mesa (M2/F-018) a agregação é por subqueries:
total/itens somam todas as comandas abertas e ``comandas_count`` as conta.
"""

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
    comandas_count: int = 0
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    area: str = "Salão"


def listar_com_pedidos(conn: sqlite3.Connection) -> list[MesaInfo]:
    """Lista mesas com totais agregados das comandas abertas (sem N+1)."""
    rows = conn.execute(
        """SELECT m.id, m.numero, m.identificacao, m.status, m.x, m.y, m.w, m.h, m.area,
                  (SELECT COALESCE(SUM(p.total_centavos), 0) FROM pedidos p
                   WHERE p.mesa_id = m.id AND p.status = 'aberto') AS total,
                  (SELECT COUNT(*) FROM pedidos p
                   WHERE p.mesa_id = m.id AND p.status = 'aberto') AS comandas,
                  (SELECT MIN(p.criado_em) FROM pedidos p
                   WHERE p.mesa_id = m.id AND p.status = 'aberto') AS aberta_desde,
                  (SELECT COALESCE(SUM(
                       (SELECT COUNT(*) FROM itens_pedido i
                        WHERE i.pedido_id = p.id AND i.cancelado_em IS NULL)), 0)
                   FROM pedidos p
                   WHERE p.mesa_id = m.id AND p.status = 'aberto') AS itens_count
           FROM mesas m
           ORDER BY m.numero"""
    ).fetchall()
    return [
        MesaInfo(
            mesa_id=r["id"],
            numero=r["numero"],
            identificacao=r["identificacao"],
            status=r["status"],
            total_centavos=r["total"] or 0,
            aberta_desde=r["aberta_desde"],
            itens_count=r["itens_count"] or 0,
            comandas_count=r["comandas"] or 0,
            x=float(r["x"] or 0),
            y=float(r["y"] or 0),
            w=float(r["w"] or 0),
            h=float(r["h"] or 0),
            area=r["area"] or "Salão",
        )
        for r in rows
    ]
