"""Repositório de estoque — insumos, ficha técnica, Movimentações e CMP."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from src.db.database import transaction
from src.domain.erros import ValidationError


@dataclass
class Insumo:
    id: int
    nome: str
    unidade: str
    estoque_atual: float
    estoque_minimo: float
    custo_medio_centavos: int
    ativo: int


@dataclass
class FichaTecnicaItem:
    id: int
    produto_id: int
    insumo_id: int
    quantidade: float
    fator_perda_pct: float


@dataclass
class Movimentacao:
    id: int
    insumo_id: int
    tipo: str
    quantidade: float
    custo_unitario_centavos: int | None
    referencia_tipo: str | None
    referencia_id: int | None
    usuario_id: int | None
    motivo: str | None
    criado_em: str


def _row_para_insumo(row: sqlite3.Row) -> Insumo:
    return Insumo(
        id=row["id"],
        nome=row["nome"],
        unidade=row["unidade"],
        estoque_atual=row["estoque_atual"],
        estoque_minimo=row["estoque_minimo"],
        custo_medio_centavos=row["custo_medio_centavos"],
        ativo=row["ativo"],
    )


# ─────────────────────────────────────────────────────────────────────────────
# Insumos
# ─────────────────────────────────────────────────────────────────────────────


def criar_insumo(
    conn: sqlite3.Connection,
    nome: str,
    unidade: str = "UN",
    estoque_atual: float = 0,
    estoque_minimo: float = 0,
    custo_medio_centavos: int = 0,
) -> Insumo:
    if not nome.strip():
        raise ValidationError("nome do insumo é obrigatório")
    cursor = conn.execute(
        """INSERT INTO insumos (nome, unidade, estoque_atual, estoque_minimo, custo_medio_centavos)
           VALUES (?, ?, ?, ?, ?)""",
        (nome.strip(), unidade, estoque_atual, estoque_minimo, custo_medio_centavos),
    )
    row = conn.execute("SELECT * FROM insumos WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _row_para_insumo(row)


def listar_insumos(conn: sqlite3.Connection, apenas_ativos: bool = True) -> list[Insumo]:
    sql = "SELECT * FROM insumos"
    if apenas_ativos:
        sql += " WHERE ativo = 1"
    sql += " ORDER BY nome"
    rows = conn.execute(sql).fetchall()
    return [_row_para_insumo(r) for r in rows]


def obter_insumo(conn: sqlite3.Connection, insumo_id: int) -> Insumo | None:
    row = conn.execute("SELECT * FROM insumos WHERE id = ?", (insumo_id,)).fetchone()
    return _row_para_insumo(row) if row else None


_CAMPOS_ATUALIZAVEIS = {
    "nome",
    "unidade",
    "estoque_atual",
    "estoque_minimo",
    "custo_medio_centavos",
    "ativo",
}


def atualizar_insumo(conn: sqlite3.Connection, insumo_id: int, **campos) -> Insumo:
    if not campos:
        raise ValidationError("nenhum campo para atualizar")
    invalidos = set(campos) - _CAMPOS_ATUALIZAVEIS
    if invalidos:
        raise ValidationError(f"campos inválidos para atualizar: {sorted(invalidos)}")
    sets = ", ".join(f"{k} = ?" for k in campos)
    valores = [*list(campos.values()), insumo_id]
    conn.execute(f"UPDATE insumos SET {sets} WHERE id = ?", valores)  # noqa: S608 — colunas só de allowlist; valores via ?
    row = conn.execute("SELECT * FROM insumos WHERE id = ?", (insumo_id,)).fetchone()
    if row is None:
        raise ValidationError(f"insumo {insumo_id} não encontrado")
    return _row_para_insumo(row)


def insumos_abaixo_minimo(conn: sqlite3.Connection) -> list[Insumo]:
    rows = conn.execute(
        "SELECT * FROM insumos WHERE ativo = 1 AND estoque_atual <= estoque_minimo ORDER BY nome"
    ).fetchall()
    return [_row_para_insumo(r) for r in rows]


# ─────────────────────────────────────────────────────────────────────────────
# Ficha técnica
# ─────────────────────────────────────────────────────────────────────────────


def definir_ficha_tecnica(
    conn: sqlite3.Connection,
    produto_id: int,
    itens: list[dict],
) -> None:
    """Define a ficha técnica de um produto. `itens`: [{insumo_id, quantidade, fator_perda_pct}]."""
    with transaction(conn):
        conn.execute("DELETE FROM ficha_tecnica_itens WHERE produto_id = ?", (produto_id,))
        for item in itens:
            conn.execute(
                """INSERT INTO ficha_tecnica_itens
                   (produto_id, insumo_id, quantidade, fator_perda_pct)
                   VALUES (?, ?, ?, ?)""",
                (produto_id, item["insumo_id"], item["quantidade"], item.get("fator_perda_pct", 0)),
            )


def obter_ficha_tecnica(conn: sqlite3.Connection, produto_id: int) -> list[FichaTecnicaItem]:
    rows = conn.execute("SELECT * FROM ficha_tecnica_itens WHERE produto_id = ?", (produto_id,)).fetchall()
    return [
        FichaTecnicaItem(
            id=r["id"],
            produto_id=r["produto_id"],
            insumo_id=r["insumo_id"],
            quantidade=r["quantidade"],
            fator_perda_pct=r["fator_perda_pct"],
        )
        for r in rows
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Movimentações
# ─────────────────────────────────────────────────────────────────────────────


def registrar_movimentacao(
    conn: sqlite3.Connection,
    insumo_id: int,
    tipo: str,
    quantidade: float,
    custo_unitario_centavos: int | None = None,
    referencia_tipo: str | None = None,
    referencia_id: int | None = None,
    usuario_id: int | None = None,
    motivo: str | None = None,
) -> None:
    """Registra uma movimentação e atualiza o saldo do insumo."""
    if tipo not in ("entrada_compra", "saida_venda", "estorno_cancelamento", "ajuste", "perda"):
        raise ValidationError(f"tipo de movimentação inválido: {tipo}")
    if quantidade <= 0:
        raise ValidationError("quantidade deve ser positiva")

    with transaction(conn):
        insumo = obter_insumo(conn, insumo_id)
        if insumo is None:
            raise ValidationError(f"insumo {insumo_id} não encontrado")

        # Sinal do tipo: entrada/estorno Positive, saída/perda/ajuste negativo
        delta = quantidade if tipo in ("entrada_compra", "estorno_cancelamento") else -quantidade

        novo_saldo = insumo.estoque_atual + delta
        if novo_saldo < 0 and tipo != "ajuste":
            raise ValidationError(f"Saldo insuficiente para {insumo.nome}: {insumo.estoque_atual} - {quantidade}")

        conn.execute(
            "UPDATE insumos SET estoque_atual = ? WHERE id = ?",
            (novo_saldo, insumo_id),
        )
        conn.execute(
            """INSERT INTO estoque_movimentos
               (insumo_id, tipo, quantidade, custo_unitario_centavos,
                referencia_tipo, referencia_id, usuario_id, motivo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (insumo_id, tipo, quantidade, custo_unitario_centavos, referencia_tipo, referencia_id, usuario_id, motivo),
        )


def listar_movimentacoes(
    conn: sqlite3.Connection,
    insumo_id: int | None = None,
    limite: int = 100,
) -> list[Movimentacao]:
    sql = "SELECT * FROM estoque_movimentos"
    params: list = []
    if insumo_id is not None:
        sql += " WHERE insumo_id = ?"
        params.append(insumo_id)
    sql += " ORDER BY criado_em DESC LIMIT ?"
    params.append(limite)
    rows = conn.execute(sql, params).fetchall()
    return [
        Movimentacao(
            id=r["id"],
            insumo_id=r["insumo_id"],
            tipo=r["tipo"],
            quantidade=r["quantidade"],
            custo_unitario_centavos=r["custo_unitario_centavos"],
            referencia_tipo=r["referencia_tipo"],
            referencia_id=r["referencia_id"],
            usuario_id=r["usuario_id"],
            motivo=r["motivo"],
            criado_em=r["criado_em"],
        )
        for r in rows
    ]


# ─────────────────────────────────────────────────────────────────────────────
# Baixa automática na venda
# ─────────────────────────────────────────────────────────────────────────────


def bajar_estoque_pedido(conn: sqlite3.Connection, pedido_id: int, usuario_id: int | None = None) -> None:
    """Baixa insumos automaticamente ao fechar um pedido.

    Para cada item com controla_estoque=1, baixa quantidade * ficha.quantidade * (1 + perda%).
    """
    from src.db.repos import pedidos as pedidos_repo
    from src.db.repos import produtos as produtos_repo

    pedido = pedidos_repo.obter_pedido(conn, pedido_id)
    for item in pedido.itens:
        if item.cancelado_em:
            continue
        prod = produtos_repo.obter_produto(conn, item.produto_id)
        if prod is None or not prod.controla_estoque:
            continue

        ficha = obter_ficha_tecnica(conn, item.produto_id)
        for ft in ficha:
            quantidade_baixa = float(item.quantidade) * ft.quantidade * (1 + ft.fator_perda_pct / 100)
            registrar_movimentacao(
                conn,
                ft.insumo_id,
                "saida_venda",
                quantidade_baixa,
                referencia_tipo="pedido",
                referencia_id=pedido_id,
                usuario_id=usuario_id,
                motivo=f"Venda pedido #{pedido_id}",
            )


def estornar_estoque_pedido(conn: sqlite3.Connection, pedido_id: int, usuario_id: int | None = None) -> None:
    """Estorna o estoque de um pedido cancelado (recompõe saldo)."""
    from src.db.repos import pedidos as pedidos_repo
    from src.db.repos import produtos as produtos_repo

    pedido = pedidos_repo.obter_pedido(conn, pedido_id)
    for item in pedido.itens:
        if item.cancelado_em:
            continue
        prod = produtos_repo.obter_produto(conn, item.produto_id)
        if prod is None or not prod.controla_estoque:
            continue

        ficha = obter_ficha_tecnica(conn, item.produto_id)
        for ft in ficha:
            quantidade_estorno = float(item.quantidade) * ft.quantidade * (1 + ft.fator_perda_pct / 100)
            registrar_movimentacao(
                conn,
                ft.insumo_id,
                "estorno_cancelamento",
                quantidade_estorno,
                referencia_tipo="pedido",
                referencia_id=pedido_id,
                usuario_id=usuario_id,
                motivo=f"Estorno pedido #{pedido_id}",
            )


# ─────────────────────────────────────────────────────────────────────────────
# Custo médio ponderado (CMP)
# ─────────────────────────────────────────────────────────────────────────────


def atualizar_custo_medio(
    conn: sqlite3.Connection,
    insumo_id: int,
    quantidade_entrada: float,
    custo_entrada_centavos: int,
) -> int:
    """Atualiza o custo médio ponderado após uma entrada de compra.

    Retorna o novo custo médio em centavos.
    """
    insumo = obter_insumo(conn, insumo_id)
    if insumo is None:
        raise ValidationError(f"insumo {insumo_id} não encontrado")

    if insumo.estoque_atual <= 0:
        novo_custo = custo_entrada_centavos
    else:
        valor_total_atual = Decimal(str(insumo.estoque_atual)) * insumo.custo_medio_centavos
        valor_total_entrada = Decimal(str(quantidade_entrada)) * custo_entrada_centavos
        novo_saldo = Decimal(str(insumo.estoque_atual)) + Decimal(str(quantidade_entrada))
        novo_custo = int(
            ((valor_total_atual + valor_total_entrada) / novo_saldo).quantize(Decimal(1), rounding=ROUND_HALF_UP)
        )

    conn.execute(
        "UPDATE insumos SET custo_medio_centavos = ? WHERE id = ?",
        (novo_custo, insumo_id),
    )
    return novo_custo
