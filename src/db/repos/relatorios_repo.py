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


# ─────────────────────────────────────────────────────────────────────────────
# Relatórios completos — Fase 2
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class VendasPorPeriodo:
    periodo: str
    data_inicio: str
    data_fim: str
    total_centavos: int
    num_pedidos: int
    ticket_medio_centavos: int
    discounts_centavos: int


@dataclass
class VendasPorForma:
    forma: str
    total_centavos: int
    num_transacoes: int


@dataclass
class VendasPorOperador:
    operador_id: int
    operador_nome: str
    total_centavos: int
    num_pedidos: int


@dataclass
class AuditoriaMovimento:
    data: str
    acao: str
    usuario_id: int
    usuario_nome: str
    pedido_id: int | None
    detalhes: str


def vendas_por_periodo(
    conn: sqlite3.Connection,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    dias: int | None = None,
) -> VendasPorPeriodo:
    """Retorna vendas agregadas por período.

    Se `dias` for fornecido, usa os últimos N dias.
    Senão, usa `data_inicio` e `data_fim` (formato ISO).
    """
    if dias is not None:
        # Parametrizado (nunca interpolar na SQL): mesmo padrão de ticket_medio_por_dia.
        dias_int = int(dias)
        row = conn.execute(
            "SELECT date('now', '-' || ? || ' days') AS di, date('now') AS df",
            (dias_int,),
        ).fetchone()
        data_inicio, data_fim = row["di"], row["df"]
    elif data_inicio is None or data_fim is None:
        # Default: hoje
        row = conn.execute("SELECT date('now') AS d").fetchone()
        data_inicio = data_fim = row["d"]

    row = conn.execute(
        """SELECT COUNT(*) AS num_pedidos,
                  COALESCE(SUM(total_centavos), 0) AS total,
                  COALESCE(SUM(desconto_centavos), 0) AS descontos
           FROM pedidos
           WHERE status = 'fechado'
             AND date(fechado_em) BETWEEN date(?) AND date(?)""",
        (data_inicio, data_fim),
    ).fetchone()
    num = row["num_pedidos"]
    total = row["total"]
    return VendasPorPeriodo(
        periodo=f"{data_inicio} a {data_fim}",
        data_inicio=data_inicio,
        data_fim=data_fim,
        total_centavos=total,
        num_pedidos=num,
        ticket_medio_centavos=(total // num) if num else 0,
        discounts_centavos=row["descontos"],
    )


def vendas_por_forma_pagamento(
    conn: sqlite3.Connection,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[VendasPorForma]:
    """Retorna vendas agrupadas por forma de pagamento."""
    where = "WHERE p.status = 'fechado'"
    params: list = []
    if data_inicio and data_fim:
        where += " AND date(p.fechado_em) BETWEEN date(?) AND date(?)"
        params = [data_inicio, data_fim]

    rows = conn.execute(
        f"""SELECT pg.forma,
                   SUM(pg.valor_centavos) AS total,
                   COUNT(*) AS num_transacoes
            FROM pagamentos pg
            JOIN pedidos p ON p.id = pg.pedido_id
            {where}
            GROUP BY pg.forma
            ORDER BY total DESC""",  # noqa: S608 — fragmentos fixos; filtros via ?
        params,
    ).fetchall()
    return [
        VendasPorForma(
            forma=r["forma"],
            total_centavos=r["total"] or 0,
            num_transacoes=r["num_transacoes"],
        )
        for r in rows
    ]


def vendas_por_operador(
    conn: sqlite3.Connection,
    data_inicio: str | None = None,
    data_fim: str | None = None,
) -> list[VendasPorOperador]:
    """Retorna vendas agrupadas por operador (usuário que abriu o turno)."""
    where = "WHERE p.status = 'fechado'"
    params: list = []
    if data_inicio and data_fim:
        where += " AND date(p.fechado_em) BETWEEN date(?) AND date(?)"
        params = [data_inicio, data_fim]

    rows = conn.execute(
        f"""SELECT u.id AS operador_id,
                   u.nome AS operador_nome,
                   SUM(p.total_centavos) AS total,
                   COUNT(DISTINCT p.id) AS num_pedidos
            FROM pedidos p
            JOIN caixa_turnos ct ON ct.id = p.turno_id
            JOIN usuarios u ON u.id = ct.usuario_abertura_id
            {where}
            GROUP BY u.id, u.nome
            ORDER BY total DESC""",  # noqa: S608 — fragmentos fixos; filtros via ?
        params,
    ).fetchall()
    return [
        VendasPorOperador(
            operador_id=r["operador_id"],
            operador_nome=r["operador_nome"],
            total_centavos=r["total"] or 0,
            num_pedidos=r["num_pedidos"],
        )
        for r in rows
    ]


def auditoria_cancelamentos_descontos(
    conn: sqlite3.Connection,
    data_inicio: str | None = None,
    data_fim: str | None = None,
    limite: int = 100,
) -> list[AuditoriaMovimento]:
    """Retorna auditoria de cancelamentos e descontos."""
    where = "WHERE 1=1"
    params: list = []
    if data_inicio and data_fim:
        where += " AND date(a.criado_em) BETWEEN date(?) AND date(?)"
        params = [data_inicio, data_fim]
    params.append(limite)

    rows = conn.execute(
        f"""SELECT a.criado_em AS data,
                   a.acao,
                   a.usuario_id,
                   u.nome AS usuario_nome,
                   NULL AS pedido_id,
                   a.detalhe
            FROM auditoria a
            LEFT JOIN usuarios u ON u.id = a.usuario_id
            {where}
            AND a.acao IN ('cancelar_pedido', 'cancelar_item', 'aplicar_desconto', 'remover_desconto')
            ORDER BY a.criado_em DESC
            LIMIT ?""",  # noqa: S608 — fragmentos fixos; filtros via ?
        params,
    ).fetchall()
    return [
        AuditoriaMovimento(
            data=r["data"],
            acao=r["acao"],
            usuario_id=r["usuario_id"] or 0,
            usuario_nome=r["usuario_nome"] or "Sistema",
            pedido_id=r["pedido_id"],
            detalhes=r["detalhe"] or "",
        )
        for r in rows
    ]
