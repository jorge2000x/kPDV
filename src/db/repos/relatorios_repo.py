"""Relatórios gerenciais — queries SQLite para faturamento, curva ABC, ticket médio."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass


@dataclass
class FaturamentoPeriodo:
    periodo: str
    total_centavos: int
    num_pedidos: int
    ticket_medio_centavos: int


@dataclass
class ItemMaisVendido:
    produto_id: int
    nome: str
    quantidade: float
    total_centavos: int


def faturamento_por_mes(conn: sqlite3.Connection, meses: int = 12) -> list[FaturamentoPeriodo]:
    """Retorna faturamento dos últimos N meses."""
    rows = conn.execute(
        """SELECT substr(fechado_em, 1, 7) AS mes,
                  SUM(total_centavos) AS total,
                  COUNT(*) AS num_pedidos
           FROM pedidos
           WHERE status = 'fechado' AND fechado_em IS NOT NULL
           GROUP BY mes
           ORDER BY mes DESC
           LIMIT ?""",
        (meses,),
    ).fetchall()
    return [
        FaturamentoPeriodo(
            periodo=r["mes"],
            total_centavos=r["total"] or 0,
            num_pedidos=r["num_pedidos"],
            ticket_medio_centavos=(r["total"] // r["num_pedidos"]) if r["num_pedidos"] else 0,
        )
        for r in rows
    ]


def curva_abc(conn: sqlite3.Connection, limite: int = 10) -> list[ItemMaisVendido]:
    """Retorna os N produtos mais vendidos (curva ABC)."""
    rows = conn.execute(
        """SELECT p.id AS produto_id, p.nome,
                  SUM(i.quantidade) AS quantidade,
                  SUM(i.quantidade * i.preco_unitario_centavos) AS total
           FROM itens_pedido i
           JOIN produtos p ON p.id = i.produto_id
           JOIN pedidos ped ON ped.id = i.pedido_id
           WHERE ped.status = 'fechado' AND i.cancelado_em IS NULL
           GROUP BY p.id, p.nome
           ORDER BY total DESC
           LIMIT ?""",
        (limite,),
    ).fetchall()
    return [
        ItemMaisVendido(
            produto_id=r["produto_id"],
            nome=r["nome"],
            quantidade=float(r["quantidade"]),
            total_centavos=int(r["total"] or 0),
        )
        for r in rows
    ]


def ticket_medio_por_dia(conn: sqlite3.Connection, dias: int = 30) -> list[dict]:
    """Retorna ticket médio dos últimos N dias."""
    rows = conn.execute(
        """SELECT date(fechado_em) AS dia,
                  SUM(total_centavos) AS total,
                  COUNT(*) AS num_pedidos
           FROM pedidos
           WHERE status = 'fechado' AND fechado_em IS NOT NULL
             AND fechado_em >= date('now', '-' || ? || ' days')
           GROUP BY dia
           ORDER BY dia""",
        (dias,),
    ).fetchall()
    return [
        {
            "dia": r["dia"],
            "total_centavos": r["total"] or 0,
            "num_pedidos": r["num_pedidos"],
            "ticket_medio": (r["total"] // r["num_pedidos"]) if r["num_pedidos"] else 0,
        }
        for r in rows
    ]


def exportar_csv_faturamento(conn: sqlite3.Connection, caminho: str) -> str:
    """Exporta faturamento mensal para CSV (UTF-8 com BOM, separador ; para Excel BR)."""
    import csv
    dados = faturamento_por_mes(conn)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["mes", "total_centavos", "num_pedidos", "ticket_medio_centavos"])
        for d in dados:
            writer.writerow([d.periodo, d.total_centavos, d.num_pedidos, d.ticket_medio_centavos])
    return caminho
