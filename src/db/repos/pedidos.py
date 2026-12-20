"""Repositório de pedidos, itens e pagamentos."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

from src.db.database import id_inserido, transaction
from src.db.repos import mesas as mesas_repo
from src.db.repos import parametros as parametros_repo
from src.domain import order_state, pricing
from src.domain import pagamento as pgto
from src.domain import totais as totais_mod
from src.domain.erros import (
    RegraDeNegocioError,
    ResourceNotFoundError,
    StateError,
    ValidationError,
)
from src.domain.totais import ItemCalc, Totais


@dataclass
class ItemPedido:
    id: int | None
    produto_id: int
    nome_produto: str
    quantidade: Decimal
    preco_unitario_centavos: int
    desconto_centavos: int = 0
    observacao: str | None = None
    adicionais: list[dict] = field(default_factory=list)
    cancelado_em: str | None = None
    impresso_cozinha: bool = False
    pronto_em: str | None = None
    servido_em: str | None = None


@dataclass
class Pedido:
    id: int
    tipo: str
    status: str
    mesa_id: int | None
    turno_id: int | None
    cliente_cpf_cnpj: str | None
    subtotal_centavos: int = 0
    desconto_centavos: int = 0
    acrescimo_centavos: int = 0
    total_centavos: int = 0
    itens: list[ItemPedido] = field(default_factory=list)
    # Estado fino (M2) + comandas múltiplas/acréscimos — defaults p/ bancos antigos em teste
    estado: str = "aberto"
    ticket: str | None = None
    garcom_id: int | None = None
    couvert_centavos: int = 0
    rolha_centavos: int = 0
    taxa_entrega_centavos: int = 0
    pessoas_qtd: int = 1
    cliente_id: int | None = None


def abrir_pedido(
    conn: sqlite3.Connection,
    tipo: str,
    turno_id: int,
    mesa_id: int | None = None,
    pessoas_qtd: int = 1,
    garcom_id: int | None = None,
    ticket: str | None = None,
    permitir_mesa_ocupada: bool = False,
) -> int:
    """Abre um pedido. Mesa passa a `ocupada` na mesma transação.

    ``permitir_mesa_ocupada=True`` abre comanda adicional na mesma mesa
    (múltiplas comandas, F-018); sem ``ticket``, gera ``<mesa>-<seq>``.
    """
    if tipo not in ("salao", "balcao", "delivery"):
        raise RegraDeNegocioError(f"tipo inválido: {tipo!r}")
    if pessoas_qtd < 1:
        raise ValidationError("número de pessoas deve ser >= 1")
    turno = conn.execute("SELECT id FROM caixa_turnos WHERE id = ? AND status = 'aberto'", (turno_id,)).fetchone()
    if turno is None:
        raise StateError(f"turno id={turno_id} não está aberto")
    mesa_obj = None
    if mesa_id is not None:
        mesa_obj = mesas_repo.obter_mesa(conn, mesa_id)
        # Comanda extra só em mesa ocupada; mesa em fechamento nunca abre comanda.
        permitido = permitir_mesa_ocupada and mesa_obj.status == "ocupada"
        if mesa_obj.status != "livre" and not permitido:
            raise StateError(f"mesa {mesa_obj.numero} está {mesa_obj.status}, não livre")
    if (
        garcom_id is not None
        and conn.execute("SELECT 1 FROM usuarios WHERE id = ? AND ativo = 1", (garcom_id,)).fetchone() is None
    ):
        raise ResourceNotFoundError(f"garçom id={garcom_id} não encontrado")
    with transaction(conn):
        ticket_final = ticket
        if ticket_final is None and mesa_obj is not None:
            seq = conn.execute("SELECT COUNT(*) AS c FROM pedidos WHERE mesa_id = ?", (mesa_id,)).fetchone()["c"] + 1
            ticket_final = f"{mesa_obj.numero}-{seq:02d}"
        cur = conn.execute(
            """INSERT INTO pedidos (tipo, mesa_id, turno_id, estado, pessoas_qtd,
                                    garcom_id, ticket)
               VALUES (?, ?, ?, 'aberto', ?, ?, ?)""",
            (tipo, mesa_id, turno_id, pessoas_qtd, garcom_id, ticket_final),
        )
        if mesa_id is not None:
            mesas_repo.atualizar_status(conn, mesa_id, "ocupada")
    return id_inserido(cur)


def listar_pedidos_abertos(conn: sqlite3.Connection) -> list[dict]:
    """Pedidos abertos (destinos p/ mover item), leves, sem carregar itens."""
    rows = conn.execute(
        """SELECT p.id, p.tipo, p.ticket, p.total_centavos, p.estado, m.numero AS mesa_numero
           FROM pedidos p LEFT JOIN mesas m ON m.id = p.mesa_id
           WHERE p.status = 'aberto' ORDER BY p.mesa_id, p.id"""
    ).fetchall()
    return [
        {
            "id": r["id"],
            "tipo": r["tipo"],
            "ticket": r["ticket"] or "",
            "totalCentavos": r["total_centavos"],
            "estado": r["estado"] or "aberto",
            "mesaNumero": r["mesa_numero"],
        }
        for r in rows
    ]


def listar_comandas_da_mesa(conn: sqlite3.Connection, mesa_id: int) -> list[Pedido]:
    """Comandas abertas (abas) de uma mesa, da mais antiga para a mais nova."""
    rows = conn.execute(
        "SELECT * FROM pedidos WHERE mesa_id = ? AND status = 'aberto' ORDER BY id",
        (mesa_id,),
    ).fetchall()
    return [_row_para_pedido(conn, r) for r in rows]


def obter_pedido(conn: sqlite3.Connection, pedido_id: int) -> Pedido:
    row = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    return _row_para_pedido(conn, row)


def obter_pedido_aberto_da_mesa(conn: sqlite3.Connection, mesa_id: int) -> Pedido | None:
    row = conn.execute("SELECT * FROM pedidos WHERE mesa_id = ? AND status = 'aberto'", (mesa_id,)).fetchone()
    return _row_para_pedido(conn, row) if row else None


def adicionar_item(
    conn: sqlite3.Connection,
    pedido_id: int,
    produto_id: int,
    quantidade: Decimal,
    preco_unitario_centavos: int,
    desconto_centavos: int = 0,
    observacao: str | None = None,
    adicionais: list[dict] | None = None,
) -> int:
    """Adiciona item ao pedido. Adicionais: dicts {adicional_id, nome, preco_centavos}."""
    pedido = conn.execute("SELECT status, estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    if pedido["status"] != "aberto":
        raise StateError(f"pedido id={pedido_id} está {pedido['status']}")
    if (pedido["estado"] or "aberto") in (
        "pre_conta",
        "aguardando_pagamento",
        "parcialmente_pago",
    ):
        raise StateError(f"pedido em {pedido['estado']} não aceita itens novos; volte ao consumo antes")
    with transaction(conn):
        cur = conn.execute(
            """INSERT INTO itens_pedido
               (pedido_id, produto_id, quantidade, preco_unitario_centavos, desconto_centavos, observacao)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (pedido_id, produto_id, float(quantidade), preco_unitario_centavos, desconto_centavos, observacao),
        )
        item_id = id_inserido(cur)
        for adv in adicionais or []:
            conn.execute(
                "INSERT INTO itens_pedido_adicionais (item_id, adicional_id, nome, preco_centavos) VALUES (?, ?, ?, ?)",
                (item_id, adv.get("adicional_id"), adv["nome"], adv["preco_centavos"]),
            )
    return item_id


def cancelar_item(conn: sqlite3.Connection, item_id: int, motivo: str) -> None:
    """Cancela um item. Se já foi impresso na cozinha, enfileira ticket de cancelamento."""
    with transaction(conn):
        # Busca info do item antes de cancelar
        item = conn.execute(
            """SELECT i.*, p.nome AS produto_nome, c.setor_impressao
               FROM itens_pedido i
               JOIN produtos p ON p.id = i.produto_id
               JOIN categorias c ON c.id = p.categoria_id
               WHERE i.id = ?""",
            (item_id,),
        ).fetchone()
        if item is None:
            raise ResourceNotFoundError(f"item id={item_id} não encontrado")
        ja_impresso = bool(item["impresso_cozinha"])
        setor = item["setor_impressao"]

        conn.execute(
            "UPDATE itens_pedido SET cancelado_em = datetime('now','localtime'), "
            "motivo_cancelamento = ? WHERE id = ? AND cancelado_em IS NULL",
            (motivo, item_id),
        )

        # Se já foi impresso, enfileira ticket de cancelamento na cozinha
        if ja_impresso and setor != "nenhum":
            from src.services import escpos_layout as lay

            bytes_cancel = lay.comanda_cabecalho(
                f"CANCELAMENTO — Pedido #{item['pedido_id']}",
                __import__("datetime").datetime.now().strftime("%H:%M"),
            )
            bytes_cancel += lay.comanda_item(
                str(item["quantidade"]),
                item["produto_nome"],
                cancelado=True,
            )
            bytes_cancel += lay.comanda_rodape()
            from src.db.repos import fila_impressao as fila_repo

            fila_repo.enfileirar(conn, setor, bytes_cancel)


def definir_cliente_doc(conn: sqlite3.Connection, pedido_id: int, cpf_cnpj: str | None) -> None:
    with transaction(conn):
        conn.execute("UPDATE pedidos SET cliente_cpf_cnpj = ? WHERE id = ?", (cpf_cnpj, pedido_id))


def _coletar_itens_calc(conn: sqlite3.Connection, pedido_id: int) -> list[ItemCalc]:
    return [calc for _, calc in _itens_calc_com_id(conn, pedido_id)]


def total_por_item(conn: sqlite3.Connection, pedido_id: int) -> dict[int, int]:
    """Total de cada item (centavos), com a mesma regra do recálculo do pedido.

    Usado pelos documentos (NFC-e, DANFE, recibo) para os valores de item bater
    com o subtotal: adicionais de grupo com free_qty saem de graça aqui também.
    """
    from src.domain.totais import total_item

    return {item_id: total_item(calc) for item_id, calc in _itens_calc_com_id(conn, pedido_id)}


def _itens_calc_com_id(conn: sqlite3.Connection, pedido_id: int) -> list[tuple[int, ItemCalc]]:
    itens: list[tuple[int, ItemCalc]] = []
    rows = conn.execute(
        "SELECT * FROM itens_pedido WHERE pedido_id = ? AND cancelado_em IS NULL",
        (pedido_id,),
    ).fetchall()
    for r in rows:
        advs = conn.execute(
            """SELECT ia.preco_centavos, a.grupo_id FROM itens_pedido_adicionais ia
               LEFT JOIN adicionais a ON a.id = ia.adicional_id
               WHERE ia.item_id = ? ORDER BY ia.id""",
            (r["id"],),
        ).fetchall()
        # free_qty do grupo: os mais baratos do grupo saem de graça (determinístico,
        # independente da ordem em que foram marcados)
        precos = [a["preco_centavos"] for a in advs]
        por_grupo: dict[int, list[int]] = {}
        for i, a in enumerate(advs):
            if a["grupo_id"] is not None:
                por_grupo.setdefault(a["grupo_id"], []).append(i)
        for gid, idxs in por_grupo.items():
            grow = conn.execute("SELECT free_qty FROM grupos_modificadores WHERE id = ?", (gid,)).fetchone()
            livres = int(grow["free_qty"]) if grow else 0
            for i in sorted(idxs, key=lambda j: advs[j]["preco_centavos"])[:livres]:
                precos[i] = 0
        itens.append(
            (
                r["id"],
                ItemCalc(
                    qtd=Decimal(str(r["quantidade"])),
                    preco_unit=r["preco_unitario_centavos"],
                    desconto=r["desconto_centavos"],
                    adicionais=tuple(precos),
                ),
            )
        )
    return itens


def validar_min_max_grupos(conn: sqlite3.Connection, item_ids: list[int]) -> None:
    """Valida min/max dos grupos de modificadores de cada item (envio à cozinha)."""
    from src.db.repos import produtos as produtos_repo

    if not item_ids:
        return
    rows = conn.execute(
        f"SELECT id, produto_id FROM itens_pedido WHERE id IN ({', '.join('?' for _ in item_ids)})",  # noqa: S608 — só placeholders, valores vão parametrizados
        item_ids,
    ).fetchall()
    for r in rows:
        grupos = produtos_repo.listar_grupos_do_produto(conn, r["produto_id"])
        if not grupos:
            continue
        contagens = {
            c["grupo_id"]: c["n"]
            for c in conn.execute(
                """SELECT a.grupo_id AS grupo_id, COUNT(*) AS n
                   FROM itens_pedido_adicionais ia JOIN adicionais a ON a.id = ia.adicional_id
                   WHERE ia.item_id = ? AND a.grupo_id IS NOT NULL GROUP BY a.grupo_id""",
                (r["id"],),
            ).fetchall()
        }
        for g in grupos:
            n = contagens.get(g["grupoId"], 0)
            if n < g["minSelect"]:
                raise RegraDeNegocioError(f"selecione ao menos {g['minSelect']} opção(ões) do grupo '{g['nome']}'")
            if n > g["maxSelect"]:
                raise RegraDeNegocioError(f"máximo de {g['maxSelect']} opção(ões) no grupo '{g['nome']}'")


def _validar_grupos_do_pedido(conn: sqlite3.Connection, pedido_id: int) -> None:
    """Min/max dos grupos para todos os itens ativos do pedido (fechamento)."""
    ids = [
        r["id"]
        for r in conn.execute(
            "SELECT id FROM itens_pedido WHERE pedido_id = ? AND cancelado_em IS NULL", (pedido_id,)
        ).fetchall()
    ]
    validar_min_max_grupos(conn, ids)


def recalcular(
    conn: sqlite3.Connection,
    pedido_id: int,
    desconto_total: int | None = None,
    taxa_servico_pct: Decimal | float | str | None = None,
) -> Totais:
    """Recalcula e grava totais. Se desconto_total/taxa_servico_pct forem None,
    preserva os valores já salvos no pedido."""
    atual = conn.execute(
        """SELECT desconto_total_centavos, taxa_servico_pct, taxa_entrega_centavos,
                  couvert_centavos, rolha_centavos
           FROM pedidos WHERE id = ?""",
        (pedido_id,),
    ).fetchone()
    if atual is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    if desconto_total is None:
        desconto_total = int(atual["desconto_total_centavos"] or 0)
    if taxa_servico_pct is None:
        taxa_servico_pct = float(atual["taxa_servico_pct"] or 0) or None
    acrescimos_fixos = (
        int(atual["taxa_entrega_centavos"] or 0)
        + int(atual["couvert_centavos"] or 0)
        + int(atual["rolha_centavos"] or 0)
    )

    itens = _coletar_itens_calc(conn, pedido_id)
    t = totais_mod.calcular(itens, desconto_total=desconto_total, taxa_servico_pct=taxa_servico_pct)
    with transaction(conn):
        conn.execute(
            """UPDATE pedidos SET subtotal_centavos = ?, desconto_centavos = ?,
               desconto_total_centavos = ?, taxa_servico_pct = ?,
               acrescimo_centavos = ?, total_centavos = ? WHERE id = ?""",
            (
                t.subtotal,
                t.desconto,
                desconto_total,
                float(taxa_servico_pct) if taxa_servico_pct else 0,
                t.taxa_servico,
                t.total + acrescimos_fixos,
                pedido_id,
            ),
        )
    return t


def listar_itens_nao_impressos(
    conn: sqlite3.Connection, pedido_id: int, item_ids: list[int] | None = None
) -> list[dict]:
    """Itens pendentes agrupados por estação (K-3, envio parcial selecionável).

    Roteamento (K-1): estação do produto vence; sem ela, o setor da categoria;
    ``item_ids`` restringe aos itens selecionados na tela (None = todos pendentes).
    """
    sql = """SELECT i.id, i.quantidade, i.observacao, i.preco_unitario_centavos,
                    p.nome AS produto_nome, p.estacao AS estacao_produto,
                    c.setor_impressao
             FROM itens_pedido i
             JOIN produtos p ON p.id = i.produto_id
             JOIN categorias c ON c.id = p.categoria_id
             WHERE i.pedido_id = ? AND i.impresso_cozinha = 0 AND i.cancelado_em IS NULL"""
    params: list = [pedido_id]
    if item_ids is not None:
        if not item_ids:
            return []
        sql += f" AND i.id IN ({', '.join('?' for _ in item_ids)})"
        params.extend(int(i) for i in item_ids)
    sql += " ORDER BY i.id"
    rows = conn.execute(sql, params).fetchall()
    por_setor: dict[str, list[dict]] = {}
    for r in rows:
        advs = conn.execute(
            "SELECT nome, preco_centavos FROM itens_pedido_adicionais WHERE item_id = ? ORDER BY id",
            (r["id"],),
        ).fetchall()
        setor = (r["estacao_produto"] or "").strip() or r["setor_impressao"]
        por_setor.setdefault(setor, []).append(
            {
                "item_id": r["id"],
                "produto": r["produto_nome"],
                "quantidade": r["quantidade"],
                "observacao": r["observacao"],
                "adicionais": [{"nome": a["nome"], "preco_centavos": a["preco_centavos"]} for a in advs],
            }
        )
    return [{"setor": s, "itens": items} for s, items in por_setor.items()]


def marcar_itens_impressos(
    conn: sqlite3.Connection, item_ids: list[int], kot_id: int | None = None, estacao: str | None = None
) -> None:
    """Marca itens como enviados; com estação, grava enviado_em/estacao/kot (K-3)."""
    with transaction(conn):
        for iid in item_ids:
            if estacao is not None:
                conn.execute(
                    """UPDATE itens_pedido SET impresso_cozinha = 1,
                       enviado_em = datetime('now','localtime'),
                       estacao_envio = ?, kot_id = ? WHERE id = ?""",
                    (estacao, kot_id, iid),
                )
            else:
                conn.execute("UPDATE itens_pedido SET impresso_cozinha = 1 WHERE id = ?", (iid,))


def _criar_rascunho_fiscal(conn: sqlite3.Connection, pedido_id: int) -> None:
    """Reserva o número e cria a NFC-e rascunho na MESMA transação do fechamento (§11.4)."""
    from src.db.repos import config_emitente as config_repo
    from src.db.repos import notas as notas_repo

    cfg = config_repo.obter(conn)
    serie, numero = config_repo.reservar_proximo_numero_nfce(conn)
    notas_repo.criar_pendente(conn, pedido_id, serie, numero, cfg.ambiente)


def fechar_pedido(
    conn: sqlite3.Connection,
    pedido_id: int,
    pagamentos: list[pgto.Pagamento],
    criar_documento_fiscal: bool = False,
) -> pgto.ResultadoPagamento:
    """Fecha o pedido em UMA transação atômica: valida, grava pagamentos (troco único),
    status=fechado, mesa=livre."""
    with transaction(conn):
        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if pedido is None:
            raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
        if pedido["status"] != "aberto":
            raise StateError(f"pedido id={pedido_id} já está {pedido['status']}")

        total = pedido["total_centavos"]
        if total <= 0:
            raise RegraDeNegocioError("Pedido sem itens ou total zerado")
        _validar_grupos_do_pedido(conn, pedido_id)

        # Pagamentos parciais já registrados (pagar_parcial) abatem o devido —
        # sem isto, fechar pelo fluxo completo cobraria em dobro.
        ja_pago = soma_paga_confirmada(conn, pedido_id)
        devido = total - ja_pago
        if devido <= 0:
            raise StateError("pedido já quitado por pagamentos parciais")
        resultado = pgto.validar(pagamentos, devido)
        if resultado.erros:
            raise RegraDeNegocioError("; ".join(resultado.erros))
        if resultado.restante > 0:
            raise RegraDeNegocioError(f"pagamento insuficiente: restante {resultado.restante} centavos")

        # Troco redondo configurável (F-068): arredonda para cima, ajuste no recibo
        multiplo = parametros_repo.obter_int(conn, "troco_redondo_centavos", 0)
        resultado.troco, resultado.troco_ajuste = pgto.aplicar_troco_redondo(resultado.troco, multiplo)

        # Grava troco apenas na ÚLTIMA parcela em dinheiro
        ultimo_idx_dinheiro = max(
            (i for i, p in enumerate(pagamentos) if p.forma == "dinheiro"),
            default=-1,
        )
        ultimo_pagamento_id = 0
        for i, p in enumerate(pagamentos):
            troco_deste = resultado.troco if i == ultimo_idx_dinheiro else 0
            ajuste_deste = resultado.troco_ajuste if i == ultimo_idx_dinheiro else 0
            cursor = conn.execute(
                """INSERT INTO pagamentos
                   (pedido_id, forma, codigo_tpag, valor_centavos, troco_centavos,
                    bandeira, codigo_autorizacao, parcelas, contactless, status,
                    ajuste_arredondamento_centavos)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?)""",
                (
                    pedido_id,
                    p.forma,
                    pgto.TPAG[p.forma],
                    p.valor,
                    troco_deste,
                    p.bandeira,
                    p.autorizacao,
                    p.parcelas,
                    1 if p.contactless else 0,
                    ajuste_deste,
                ),
            )
            assert cursor.lastrowid is not None
            ultimo_pagamento_id = cursor.lastrowid
        # Divisão persistida: fechamento quita todas as parcelas pendentes
        _liquidar_parcelas_divisao(conn, pedido_id, ultimo_pagamento_id, sum(p.valor for p in pagamentos), quitado=True)

        conn.execute(
            """UPDATE pedidos SET status = 'fechado', estado = 'fechado',
               fiscal_pending = 1,
               fechado_em = datetime('now','localtime') WHERE id = ?""",
            (pedido_id,),
        )
        if pedido["mesa_id"] is not None:
            mesas_repo.atualizar_status(conn, pedido["mesa_id"], "livre")
        if criar_documento_fiscal:
            _criar_rascunho_fiscal(conn, pedido_id)
    # Baixa automática de estoque FORA da transação (Fase 4)
    try:
        from src.db.repos import estoque_repo

        estoque_repo.bajar_estoque_pedido(conn, pedido_id)
    except Exception as e:
        import logging

        logging.getLogger("kpdv").warning(f"Falha ao baixar estoque do pedido {pedido_id}: {e}")
    return resultado


def cancelar_pedido(conn: sqlite3.Connection, pedido_id: int, motivo: str, papel: str) -> None:
    """Cancela pedido aberto (sem nota autorizada). Exige papel admin/caixa."""
    if papel not in ("admin", "caixa"):
        raise RegraDeNegocioError("apenas admin ou caixa podem cancelar pedidos")
    pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    if pedido["status"] != "aberto":
        raise StateError(f"pedido já está {pedido['status']}")
    # Máquina de estados: cancelar só de aberto/parcial_enviado (F-009)
    estado_atual = order_state.StatusPedido(pedido["estado"] or "aberto")
    order_state.validar_transicao(estado_atual, order_state.StatusPedido.CANCELADO)
    nota = conn.execute(
        "SELECT id FROM notas_fiscais WHERE pedido_id = ? AND status IN ('autorizada','contingencia')",
        (pedido_id,),
    ).fetchone()
    if nota:
        raise StateError("pedido tem NFC-e autorizada/contingência; cancele a nota primeiro (plano 09)")
    with transaction(conn):
        conn.execute(
            """UPDATE pedidos SET status = 'cancelado', estado = 'cancelado',
               fechado_em = datetime('now','localtime'), motivo_cancelamento = ?
               WHERE id = ?""",
            (motivo, pedido_id),
        )
        if pedido["mesa_id"] is not None:
            mesas_repo.atualizar_status(conn, pedido["mesa_id"], "livre")


def _row_para_pedido(conn: sqlite3.Connection, row: sqlite3.Row) -> Pedido:
    itens_rows = conn.execute(
        """SELECT i.*, p.nome AS produto_nome FROM itens_pedido i
           JOIN produtos p ON p.id = i.produto_id WHERE i.pedido_id = ? ORDER BY i.id""",
        (row["id"],),
    ).fetchall()
    itens = []
    for ir in itens_rows:
        advs = conn.execute(
            "SELECT adicional_id, nome, preco_centavos FROM itens_pedido_adicionais WHERE item_id = ?",
            (ir["id"],),
        ).fetchall()
        chaves_item = ir.keys()
        itens.append(
            ItemPedido(
                id=ir["id"],
                produto_id=ir["produto_id"],
                nome_produto=ir["produto_nome"],
                quantidade=Decimal(str(ir["quantidade"])),
                preco_unitario_centavos=ir["preco_unitario_centavos"],
                desconto_centavos=ir["desconto_centavos"],
                observacao=ir["observacao"],
                adicionais=[dict(a) for a in advs],
                cancelado_em=ir["cancelado_em"],
                impresso_cozinha=bool(ir["impresso_cozinha"]),
                pronto_em=ir["pronto_em"] if "pronto_em" in chaves_item else None,
                servido_em=ir["servido_em"] if "servido_em" in chaves_item else None,
            )
        )
    chaves = row.keys()
    return Pedido(
        id=row["id"],
        tipo=row["tipo"],
        status=row["status"],
        mesa_id=row["mesa_id"],
        turno_id=row["turno_id"],
        cliente_cpf_cnpj=row["cliente_cpf_cnpj"],
        subtotal_centavos=row["subtotal_centavos"],
        desconto_centavos=row["desconto_centavos"],
        acrescimo_centavos=row["acrescimo_centavos"],
        total_centavos=row["total_centavos"],
        itens=itens,
        estado=row["estado"] if "estado" in chaves and row["estado"] else "aberto",
        ticket=row["ticket"] if "ticket" in chaves else None,
        garcom_id=row["garcom_id"] if "garcom_id" in chaves else None,
        couvert_centavos=row["couvert_centavos"] or 0 if "couvert_centavos" in chaves else 0,
        rolha_centavos=row["rolha_centavos"] or 0 if "rolha_centavos" in chaves else 0,
        taxa_entrega_centavos=(row["taxa_entrega_centavos"] or 0 if "taxa_entrega_centavos" in chaves else 0),
        pessoas_qtd=row["pessoas_qtd"] or 1 if "pessoas_qtd" in chaves else 1,
        cliente_id=row["cliente_id"] if "cliente_id" in chaves else None,
    )


def transferir_mesa(
    conn: sqlite3.Connection,
    pedido_id: int,
    nova_mesa_id: int,
    usuario_id: int | None = None,
    motivo: str | None = None,
) -> None:
    """Transfere um pedido aberto de uma mesa para outra (mesma transação).

    Grava histórico em pedidos_transferencias e auditoria.
    """
    with transaction(conn):
        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ? AND status = 'aberto'", (pedido_id,)).fetchone()
        if pedido is None:
            raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado ou não aberto")
        if pedido["mesa_id"] is None:
            raise RegraDeNegocioError("pedido é de balcão, não de mesa")
        nova_mesa = mesas_repo.obter_mesa(conn, nova_mesa_id)
        if nova_mesa.status != "livre":
            raise StateError(f"mesa destino está {nova_mesa.status}, não livre")
        mesa_origem_id = pedido["mesa_id"]
        # Libera a mesa original
        mesas_repo.atualizar_status(conn, mesa_origem_id, "livre")
        # Ocupa a nova mesa
        mesas_repo.atualizar_status(conn, nova_mesa_id, "ocupada")
        # Move o pedido
        conn.execute("UPDATE pedidos SET mesa_id = ? WHERE id = ?", (nova_mesa_id, pedido_id))
        # Grava histórico de transferência
        conn.execute(
            """INSERT INTO pedidos_transferencias
               (pedido_origem_id, mesa_origem_id, mesa_destino_id, tipo, usuario_id, motivo)
               VALUES (?, ?, ?, 'transferir_mesa', ?, ?)""",
            (pedido_id, mesa_origem_id, nova_mesa_id, usuario_id, motivo),
        )
        # Auditoria
        if usuario_id is not None:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(conn, usuario_id, "transferir_mesa", f"pedido={pedido_id}")


def juntar_mesas(
    conn: sqlite3.Connection,
    mesa_origem_id: int,
    mesa_destino_id: int,
    usuario_id: int | None = None,
    motivo: str | None = None,
) -> dict:
    """Junta dois pedidos de mesas diferentes no pedido da mesa destino.

    Retorna dict com info do pedido destino e mesas. A mesa origem fica livre.
    Grava histórico em pedidos_transferencias e auditoria.
    """
    with transaction(conn):
        pedido_origem = conn.execute(
            "SELECT * FROM pedidos WHERE mesa_id = ? AND status = 'aberto'",
            (mesa_origem_id,),
        ).fetchone()
        pedido_destino = conn.execute(
            "SELECT * FROM pedidos WHERE mesa_id = ? AND status = 'aberto'",
            (mesa_destino_id,),
        ).fetchone()
        if pedido_origem is None:
            raise ResourceNotFoundError("mesa origem sem pedido aberto")
        if pedido_destino is None:
            raise ResourceNotFoundError("mesa destino sem pedido aberto")
        # Busca números das mesas para ticket
        mesa_origem = mesas_repo.obter_mesa(conn, mesa_origem_id)
        mesa_destino = mesas_repo.obter_mesa(conn, mesa_destino_id)
        # Move itens do pedido origem para o destino (preserva impresso_cozinha)
        # Adicionais ficam vinculados ao item_id, que não muda — nada a fazer
        conn.execute(
            "UPDATE itens_pedido SET pedido_id = ? WHERE pedido_id = ?",
            (pedido_destino["id"], pedido_origem["id"]),
        )
        # Cancela o pedido origem
        conn.execute(
            "UPDATE pedidos SET status = 'cancelado', fechado_em = datetime('now','localtime') WHERE id = ?",
            (pedido_origem["id"],),
        )
        # Libera a mesa origem
        mesas_repo.atualizar_status(conn, mesa_origem_id, "livre")
        # Grava histórico de junção
        conn.execute(
            """INSERT INTO pedidos_transferencias
               (pedido_origem_id, pedido_destino_id, mesa_origem_id, mesa_destino_id,
                tipo, usuario_id, motivo)
               VALUES (?, ?, ?, ?, 'juntar_mesas', ?, ?)""",
            (pedido_origem["id"], pedido_destino["id"], mesa_origem_id, mesa_destino_id, usuario_id, motivo),
        )
        # Auditoria
        if usuario_id is not None:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(
                conn,
                usuario_id,
                "juntar_mesas",
                f"origem={pedido_origem['id']} destino={pedido_destino['id']}",
            )
    # Recalcula FORA da transação (recalcular abre sua própria transação)
    recalcular(conn, pedido_destino["id"])
    return {
        "pedido_destino_id": pedido_destino["id"],
        "mesa_origem_numero": mesa_origem.numero,
        "mesa_destino_numero": mesa_destino.numero,
    }


def transferir_item(
    conn: sqlite3.Connection, item_id: int, pedido_destino_id: int, usuario_id: int | None = None
) -> None:
    """Move um único item de um pedido para outro.

    Grava histórico em pedidos_transferencias com tipo 'separar_item'.
    """
    with transaction(conn):
        item = conn.execute(
            "SELECT * FROM itens_pedido WHERE id = ? AND cancelado_em IS NULL",
            (item_id,),
        ).fetchone()
        if item is None:
            raise ResourceNotFoundError(f"item id={item_id} não encontrado ou cancelado")
        pedido_origem_id = item["pedido_id"]
        if pedido_origem_id == pedido_destino_id:
            raise RegraDeNegocioError("item já está no pedido de destino")
        # Verifica se o pedido destino existe e está aberto
        destino = conn.execute(
            "SELECT id FROM pedidos WHERE id = ? AND status = 'aberto'",
            (pedido_destino_id,),
        ).fetchone()
        if destino is None:
            raise ResourceNotFoundError(f"pedido destino id={pedido_destino_id} não encontrado ou não aberto")
        # Move o item (adicionais ficam vinculados ao item_id, que não muda)
        conn.execute(
            "UPDATE itens_pedido SET pedido_id = ? WHERE id = ?",
            (pedido_destino_id, item_id),
        )
        # Grava histórico
        conn.execute(
            """INSERT INTO pedidos_transferencias
               (pedido_origem_id, pedido_destino_id, tipo, usuario_id, motivo)
               VALUES (?, ?, 'separar_item', ?, ?)""",
            (pedido_origem_id, pedido_destino_id, usuario_id, f"item={item_id}"),
        )
        if usuario_id is not None:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(
                conn,
                usuario_id,
                "transferir_item",
                f"item={item_id} origem={pedido_origem_id} destino={pedido_destino_id}",
            )
    # Recalcula FORA da transação
    recalcular(conn, pedido_origem_id)
    recalcular(conn, pedido_destino_id)


def cancelar_item_pos_envio(conn: sqlite3.Connection, item_id: int, usuario_id: int, motivo: str) -> dict:
    """Cancela um item já enviado à cozinha.

    Exige que o item esteja com impresso_cozinha=1. Retorna info para enfileirar ticket.
    """
    with transaction(conn):
        item = conn.execute(
            """SELECT i.*, p.nome AS produto_nome, c.setor_impressao, c.nome AS categoria_nome
               FROM itens_pedido i
               JOIN produtos p ON p.id = i.produto_id
               JOIN categorias c ON c.id = p.categoria_id
               WHERE i.id = ?""",
            (item_id,),
        ).fetchone()
        if item is None:
            raise ResourceNotFoundError(f"item id={item_id} não encontrado")
        if not item["impresso_cozinha"]:
            raise StateError("item ainda não foi enviado à cozinha")
        if item["cancelado_em"] is not None:
            raise StateError("item já está cancelado")
        # Marca como cancelado com usuário
        conn.execute(
            """UPDATE itens_pedido SET cancelado_em = datetime('now','localtime'),
               motivo_cancelamento = ?, usuario_cancelamento_id = ?
               WHERE id = ?""",
            (motivo, usuario_id, item_id),
        )
        # Auditoria
        from src.db.repos import auditoria as auditoria_repo

        auditoria_repo.registrar(
            conn,
            usuario_id,
            "cancelar_item_pos_envio",
            f"item={item_id} motivo={motivo}",
        )
    # Recalcula FORA da transação
    recalcular(conn, item["pedido_id"])
    # Estorna estoque se o pedido já foi fechado (estoque já baixado)
    pedido_status = conn.execute("SELECT status FROM pedidos WHERE id = ?", (item["pedido_id"],)).fetchone()
    if pedido_status and pedido_status["status"] == "fechado":
        from src.db.repos import estoque_repo
        from src.db.repos import produtos as produtos_repo

        prod = produtos_repo.obter_produto(conn, item["produto_id"])
        if prod is not None and prod.controla_estoque:
            ficha = estoque_repo.obter_ficha_tecnica(conn, item["produto_id"])
            for ft in ficha:
                qtd_estorno = float(item["quantidade"]) * ft.quantidade * (1 + ft.fator_perda_pct / 100)
                estoque_repo.registrar_movimentacao(
                    conn,
                    ft.insumo_id,
                    "estorno_cancelamento",
                    qtd_estorno,
                    referencia_tipo="item",
                    referencia_id=item_id,
                    usuario_id=usuario_id,
                    motivo=f"Cancelamento item #{item_id}",
                )
    return {
        "item_id": item_id,
        "pedido_id": item["pedido_id"],
        "produto_nome": item["produto_nome"],
        "quantidade": str(item["quantidade"]),
        "setor_impressao": item["setor_impressao"],
        "motivo": motivo,
    }


def dividir_conta_igual(
    conn: sqlite3.Connection, pedido_id: int, pessoas: int, usuario_id: int | None = None
) -> list[int]:
    """Divide a conta do pedido igualmente entre N pessoas.

    Cria registros em conta_divisoes. Retorna lista de valores em centavos.
    """
    from src.domain.salao import calcular_divisao_igual

    with transaction(conn):
        # Status e total lidos dentro da transação (BEGIN IMMEDIATE): sem janela de corrida
        pedido = conn.execute(
            "SELECT total_centavos, status FROM pedidos WHERE id = ?",
            (pedido_id,),
        ).fetchone()
        if pedido is None:
            raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
        if pedido["status"] != "aberto":
            raise StateError(f"pedido está {pedido['status']}, não aberto")
        valores = calcular_divisao_igual(pedido["total_centavos"], pessoas)
        # Redividir substitui as divisões não pagas (antes duplicava a cada chamada)
        ja_pagas = conn.execute(
            "SELECT COUNT(*) AS n FROM conta_divisoes WHERE pedido_id = ? AND status = 'pago'",
            (pedido_id,),
        ).fetchone()["n"]
        if ja_pagas:
            raise StateError("já há parcelas pagas; não é possível redividir a conta")
        conn.execute("DELETE FROM conta_divisoes WHERE pedido_id = ?", (pedido_id,))
        # Atualiza pessoas_qtd no pedido
        conn.execute(
            "UPDATE pedidos SET pessoas_qtd = ? WHERE id = ?",
            (pessoas, pedido_id),
        )
        # Cria divisões
        for idx, valor in enumerate(valores, 1):
            conn.execute(
                """INSERT INTO conta_divisoes
                   (pedido_id, numero_parcela, descricao, valor_centavos)
                   VALUES (?, ?, ?, ?)""",
                (pedido_id, idx, f"Pessoa {idx}", valor),
            )
        if usuario_id is not None:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(
                conn,
                usuario_id,
                "dividir_conta",
                f"pedido={pedido_id} pessoas={pessoas}",
            )
    return valores


def marcar_parcela_paga(conn: sqlite3.Connection, divisao_id: int, pagamento_id: int) -> None:
    """Marca uma parcela de divisão de conta como paga."""
    with transaction(conn):
        conn.execute(
            "UPDATE conta_divisoes SET status = 'pago', pagamento_id = ? WHERE id = ?",
            (pagamento_id, divisao_id),
        )


def _liquidar_parcelas_divisao(
    conn: sqlite3.Connection, pedido_id: int, pagamento_id: int, valor_pagamento: int, quitado: bool
) -> None:
    """Baixa parcelas persistidas de divisão de conta com este pagamento.

    Sem divisão persistida, não faz nada. Com pedido quitado, baixa todas as
    pendentes (cobre o troco, em que o valor entregue excede a última parcela).
    """
    rows = conn.execute(
        "SELECT id, valor_centavos FROM conta_divisoes WHERE pedido_id = ? AND status = 'pendente'"
        " ORDER BY numero_parcela",
        (pedido_id,),
    ).fetchall()
    restante = valor_pagamento
    for r in rows:
        if quitado or restante >= r["valor_centavos"]:
            marcar_parcela_paga(conn, r["id"], pagamento_id)
            restante -= r["valor_centavos"]


# ---------- Máquina de estados, pré-conta e pagamento parcial (M2/V-1, V-4) ----------


def _estado_atual(conn: sqlite3.Connection, pedido_id: int) -> order_state.StatusPedido:
    row = conn.execute("SELECT status, estado FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    return order_state.StatusPedido(row["estado"] or "aberto")


def _auditar(conn, usuario_id, acao: str, detalhe: str) -> None:
    if usuario_id is not None:
        from src.db.repos import auditoria as auditoria_repo

        auditoria_repo.registrar(conn, usuario_id, acao, detalhe)


def sincronizar_estado_envio(conn: sqlite3.Connection, pedido_id: int) -> str:
    """Recalcula parcial_enviado/aguardando_producao após envio à cozinha."""
    atual = _estado_atual(conn, pedido_id)
    totais = conn.execute(
        """SELECT COUNT(*) AS total,
                  COALESCE(SUM(impresso_cozinha), 0) AS enviados
           FROM itens_pedido WHERE pedido_id = ? AND cancelado_em IS NULL""",
        (pedido_id,),
    ).fetchone()
    destino = order_state.proximo_estado_envio(totais["total"], int(totais["enviados"]))
    if destino == atual or totais["total"] == 0:
        return atual.value
    if atual not in (
        order_state.StatusPedido.ABERTO,
        order_state.StatusPedido.PARCIAL_ENVIADO,
        order_state.StatusPedido.AGUARDANDO_PRODUCAO,
    ):
        return atual.value
    # Salto aberto->aguardando passa por parcial_enviado no mesmo sync.
    with transaction(conn):
        while destino != atual:
            passo = (
                destino if order_state.pode_transicionar(atual, destino) else order_state.StatusPedido.PARCIAL_ENVIADO
            )
            order_state.validar_transicao(atual, passo)
            conn.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (passo.value, pedido_id))
            atual = passo
    return destino.value


def marcar_item_pronto(conn: sqlite3.Connection, item_id: int, usuario_id: int | None = None) -> None:
    """KDS/cozinha conclui o item: sent/producing -> ready (+ sync do pedido)."""
    pedido = obter_pedido(conn, _pedido_do_item(conn, item_id))
    item = next(i for i in pedido.itens if i.id == item_id)
    order_state.validar_transicao_item(order_state.estado_item(item), order_state.StatusItem.READY)
    with transaction(conn):
        conn.execute(
            "UPDATE itens_pedido SET pronto_em = datetime('now','localtime') WHERE id = ?",
            (item_id,),
        )
        _auditar(conn, usuario_id, "item_pronto", f"item={item_id} pedido={pedido.id}")
    _sincronizar_estado_producao(conn, pedido.id)


def marcar_item_servido(conn: sqlite3.Connection, item_id: int, usuario_id: int | None = None) -> None:
    """Salão serve o item: ready -> served (+ sync do pedido)."""
    pedido = obter_pedido(conn, _pedido_do_item(conn, item_id))
    item = next(i for i in pedido.itens if i.id == item_id)
    order_state.validar_transicao_item(order_state.estado_item(item), order_state.StatusItem.SERVED)
    with transaction(conn):
        conn.execute(
            "UPDATE itens_pedido SET servido_em = datetime('now','localtime') WHERE id = ?",
            (item_id,),
        )
        _auditar(conn, usuario_id, "item_servido", f"item={item_id} pedido={pedido.id}")
    _sincronizar_estado_producao(conn, pedido.id)


def _pedido_do_item(conn: sqlite3.Connection, item_id: int) -> int:
    row = conn.execute("SELECT pedido_id FROM itens_pedido WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"item id={item_id} não encontrado")
    return row["pedido_id"]


def _sincronizar_estado_producao(conn: sqlite3.Connection, pedido_id: int) -> None:
    pedido = obter_pedido(conn, pedido_id)
    ativos = [i for i in pedido.itens if not i.cancelado_em]
    if not ativos:
        return
    atual = order_state.StatusPedido(pedido.estado or "aberto")
    destino = None
    if all(i.servido_em for i in ativos) and atual == order_state.StatusPedido.PRONTO:
        destino = order_state.StatusPedido.ENTREGUE
    elif all(i.pronto_em for i in ativos) and atual == order_state.StatusPedido.AGUARDANDO_PRODUCAO:
        destino = order_state.StatusPedido.PRONTO
    if destino is not None:
        order_state.validar_transicao(atual, destino)
        with transaction(conn):
            conn.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (destino.value, pedido_id))


def solicitar_pre_conta(conn: sqlite3.Connection, pedido_id: int, usuario_id: int | None = None) -> None:
    """estado ativo -> pre_conta (V-4; any estado ativo, ver order_state).

    Transição inválida levanta InvalidTransitionError.
    """
    atual = _estado_atual(conn, pedido_id)
    order_state.validar_transicao(atual, order_state.StatusPedido.PRE_CONTA)
    with transaction(conn):
        conn.execute("UPDATE pedidos SET estado = 'pre_conta' WHERE id = ?", (pedido_id,))
        _auditar(conn, usuario_id, "solicitar_pre_conta", f"pedido={pedido_id}")


def voltar_pre_conta(conn: sqlite3.Connection, pedido_id: int, usuario_id: int | None = None) -> None:
    """pre_conta -> aberto (voltar ao consumo; permissão checada no controller)."""
    atual = _estado_atual(conn, pedido_id)
    order_state.validar_transicao(atual, order_state.StatusPedido.ABERTO)
    with transaction(conn):
        conn.execute("UPDATE pedidos SET estado = 'aberto' WHERE id = ?", (pedido_id,))
        _auditar(conn, usuario_id, "voltar_pre_conta", f"pedido={pedido_id}")
    # Restaura parcial_enviado/aguardando conforme os itens já enviados
    sincronizar_estado_envio(conn, pedido_id)


def pagar_parcial(
    conn: sqlite3.Connection,
    pedido_id: int,
    pagamento: pgto.Pagamento,
    usuario_id: int | None = None,
    criar_documento_fiscal: bool = False,
) -> dict:
    """Registra um pagamento parcial (ou final) do fechamento dividido (V-4).

    Fluxo: pre_conta -> aguardando_pagamento -> parcialmente_pago -> fechado.
    Dinheiro acima do restante gera troco e quita; não-dinheiro acima do
    restante é rejeitado pelas regras de ``pagamento.validar``.
    """
    resultado_tx: dict = {}
    with transaction(conn):
        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        if pedido is None:
            raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
        if pedido["status"] != "aberto":
            raise StateError(f"pedido id={pedido_id} já está {pedido['status']}")
        estado = order_state.StatusPedido(pedido["estado"] or "aberto")
        if estado == order_state.StatusPedido.PRE_CONTA:
            order_state.validar_transicao(estado, order_state.StatusPedido.AGUARDANDO_PAGAMENTO)
            estado = order_state.StatusPedido.AGUARDANDO_PAGAMENTO
        elif estado not in (order_state.StatusPedido.AGUARDANDO_PAGAMENTO, order_state.StatusPedido.PARCIALMENTE_PAGO):
            raise StateError(f"pedido em estado {estado.value} não aceita pagamento; solicite a pré-conta")
        pago = soma_paga_confirmada(conn, pedido_id)
        restante = int(pedido["total_centavos"]) - pago
        if restante <= 0:
            raise StateError("pedido já quitado")
        validacao = pgto.validar([pagamento], restante)
        if validacao.erros:
            raise RegraDeNegocioError("; ".join(validacao.erros))
        _validar_grupos_do_pedido(conn, pedido_id)
        quitado = validacao.restante == 0
        troco = validacao.troco if quitado else 0
        ajuste = 0
        if quitado and troco > 0:
            multiplo = parametros_repo.obter_int(conn, "troco_redondo_centavos", 0)
            troco, ajuste = pgto.aplicar_troco_redondo(troco, multiplo)
        cursor = conn.execute(
            """INSERT INTO pagamentos
               (pedido_id, forma, codigo_tpag, valor_centavos, troco_centavos,
                bandeira, codigo_autorizacao, parcelas, contactless, status,
                ajuste_arredondamento_centavos)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?)""",
            (
                pedido_id,
                pagamento.forma,
                pgto.TPAG[pagamento.forma],
                pagamento.valor,
                troco,
                pagamento.bandeira,
                pagamento.autorizacao,
                pagamento.parcelas,
                1 if pagamento.contactless else 0,
                ajuste,
            ),
        )
        assert cursor.lastrowid is not None
        _liquidar_parcelas_divisao(conn, pedido_id, cursor.lastrowid, pagamento.valor, quitado)
        if quitado:
            destino = order_state.StatusPedido.FECHADO
            order_state.validar_transicao(estado, destino)
            conn.execute(
                """UPDATE pedidos SET status = 'fechado', estado = 'fechado',
                   fiscal_pending = 1,
                   fechado_em = datetime('now','localtime') WHERE id = ?""",
                (pedido_id,),
            )
            if pedido["mesa_id"] is not None:
                mesas_repo.atualizar_status(conn, pedido["mesa_id"], "livre")
            if criar_documento_fiscal:
                _criar_rascunho_fiscal(conn, pedido_id)
            _auditar(conn, usuario_id, "pagamento_final", f"pedido={pedido_id}")
        else:
            destino = order_state.StatusPedido.PARCIALMENTE_PAGO
            if destino != estado:  # 2º+ parcial apenas permanece no estado
                order_state.validar_transicao(estado, destino)
            conn.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (destino.value, pedido_id))
            _auditar(conn, usuario_id, "pagamento_parcial", f"pedido={pedido_id}")
        resultado_tx = {
            "restante": validacao.restante,
            "troco": troco,
            "troco_ajuste": ajuste,
            "quitado": quitado,
            "estado": destino.value,
        }
    if resultado_tx.get("quitado"):
        try:
            from src.db.repos import estoque_repo

            estoque_repo.bajar_estoque_pedido(conn, pedido_id)
        except Exception as e:
            import logging

            logging.getLogger("kpdv").warning(f"Falha ao baixar estoque do pedido {pedido_id}: {e}")
    return resultado_tx


def soma_paga_confirmada(conn: sqlite3.Connection, pedido_id: int) -> int:
    """Soma dos pagamentos confirmados (cancelados não contam)."""
    return int(
        conn.execute(
            """SELECT COALESCE(SUM(valor_centavos), 0) AS s FROM pagamentos
           WHERE pedido_id = ? AND status = 'confirmed'""",
            (pedido_id,),
        ).fetchone()["s"]
    )


def listar_pagamentos(conn: sqlite3.Connection, pedido_id: int, apenas_confirmados: bool = True) -> list[dict]:
    """Pagamentos do pedido p/ retomada após restart e recibo (M4)."""
    sql = "SELECT * FROM pagamentos WHERE pedido_id = ?"
    if apenas_confirmados:
        sql += " AND status = 'confirmed'"
    sql += " ORDER BY id"
    rows = conn.execute(sql, (pedido_id,)).fetchall()
    return [
        {
            "id": r["id"],
            "forma": r["forma"],
            "valor": r["valor_centavos"],
            "troco": r["troco_centavos"],
            "parcelas": r["parcelas"] or 1,
            "contactless": bool(r["contactless"]),
            "status": r["status"],
            "bandeira": r["bandeira"],
            "autorizacao": r["codigo_autorizacao"],
            "ajusteArredondamento": r["ajuste_arredondamento_centavos"] or 0,
        }
        for r in rows
    ]


def cancelar_pagamento(
    conn: sqlite3.Connection, pagamento_id: int, usuario_id: int | None, motivo: str, papel: str = "caixa"
) -> dict:
    """Cancela pagamento confirmado por engano (permissão + auditoria, gate M4).

    Só antes do fechamento: pedido fechado segue o caminho de estorno fiscal.
    Volta o estado para aguardando/parcialmente conforme o saldo restante.
    """
    if papel not in ("admin", "caixa"):
        raise RegraDeNegocioError("apenas admin ou caixa podem cancelar pagamentos")
    if not motivo or len(motivo.strip()) < 3:
        raise ValidationError("motivo do cancelamento do pagamento é obrigatório")
    row = conn.execute(
        """SELECT pg.*, p.status AS pstatus, p.total_centavos, p.mesa_id
           FROM pagamentos pg JOIN pedidos p ON p.id = pg.pedido_id
           WHERE pg.id = ?""",
        (pagamento_id,),
    ).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"pagamento id={pagamento_id} não encontrado")
    if row["pstatus"] != "aberto":
        raise StateError("pedido já fechado: cancelamento exige estorno fiscal (M5+)")
    if row["status"] != "confirmed":
        raise StateError(f"pagamento já está {row['status']}")
    pedido_id = row["pedido_id"]
    with transaction(conn):
        conn.execute("UPDATE pagamentos SET status = 'cancelled' WHERE id = ?", (pagamento_id,))
        # Parcelas de divisão baixadas por este pagamento voltam a pendentes
        conn.execute(
            "UPDATE conta_divisoes SET status = 'pendente', pagamento_id = NULL WHERE pagamento_id = ?",
            (pagamento_id,),
        )
        _auditar(
            conn,
            usuario_id,
            "cancelar_pagamento",
            f"pedido={pedido_id} pagamento={pagamento_id} valor={row['valor_centavos']} motivo={motivo.strip()}",
        )
        restante = int(row["total_centavos"]) - soma_paga_confirmada(conn, pedido_id)
        pago_restante = soma_paga_confirmada(conn, pedido_id)
        novo_estado = (
            order_state.StatusPedido.PARCIALMENTE_PAGO.value
            if pago_restante > 0
            else order_state.StatusPedido.AGUARDANDO_PAGAMENTO.value
        )
        conn.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (novo_estado, pedido_id))
    return {"restante": restante, "estado": novo_estado}


def finalizar_se_quitado(
    conn: sqlite3.Connection,
    pedido_id: int,
    usuario_id: int | None = None,
    criar_documento_fiscal: bool = False,
) -> dict:
    """P-4: soma confirmados == total -> fecha local e marca fiscal_pending.

    No M5 o fechamento vira pagamento+documento numa transação única; aqui o
    fechamento conclui localmente e deixa a pendência fiscal sinalizada.
    """
    pedido = obter_pedido(conn, pedido_id)
    if pedido.status == "fechado":
        return {"quitado": True, "restante": 0, "estado": "fechado", "fiscal_pending": True}
    pago = soma_paga_confirmada(conn, pedido_id)
    restante = pedido.total_centavos - pago
    if restante > 0:
        return {"quitado": False, "restante": restante, "estado": pedido.estado, "fiscal_pending": False}
    with transaction(conn):
        conn.execute(
            """UPDATE pedidos SET status = 'fechado', estado = 'fechado',
               fiscal_pending = 1, fechado_em = datetime('now','localtime')
               WHERE id = ?""",
            (pedido_id,),
        )
        if pedido.mesa_id is not None:
            mesas_repo.atualizar_status(conn, pedido.mesa_id, "livre")
        if criar_documento_fiscal:
            _criar_rascunho_fiscal(conn, pedido_id)
        _auditar(conn, usuario_id, "fechar_pedido", f"pedido={pedido_id}")
    try:
        from src.db.repos import estoque_repo

        estoque_repo.bajar_estoque_pedido(conn, pedido_id)
    except Exception as e:
        import logging

        logging.getLogger("kpdv").warning(f"Falha ao baixar estoque do pedido {pedido_id}: {e}")
    return {"quitado": True, "restante": 0, "estado": "fechado", "fiscal_pending": True}


def definir_couvert_por_pessoa(conn: sqlite3.Connection, pedido_id: int, valor_por_pessoa_centavos: int) -> None:
    """Couvert por pessoa (F-006): grava o total e recalcula."""
    pedido = obter_pedido(conn, pedido_id)
    total_couvert = pricing.couvert_por_pessoa(valor_por_pessoa_centavos, pedido.pessoas_qtd or 1)
    with transaction(conn):
        conn.execute(
            "UPDATE pedidos SET couvert_centavos = ? WHERE id = ?",
            (total_couvert, pedido_id),
        )
    recalcular(conn, pedido_id)


def definir_rolha(conn: sqlite3.Connection, pedido_id: int, centavos: int) -> None:
    """Taxa de rolha fixa (F-006): grava e recalcula o total."""
    if centavos < 0:
        raise ValidationError("taxa de rolha não pode ser negativa")
    obter_pedido(conn, pedido_id)  # levanta se não existir
    with transaction(conn):
        conn.execute("UPDATE pedidos SET rolha_centavos = ? WHERE id = ?", (centavos, pedido_id))
    recalcular(conn, pedido_id)


def listar_itens_kds(conn: sqlite3.Connection, estacao: str | None = None) -> list[dict]:
    """Itens enviados em produção/serviço (KDS), mais antigos primeiro."""
    sql = """SELECT i.id AS item_id, i.quantidade, i.observacao, i.enviado_em,
                    i.pronto_em, i.estacao_envio, i.pedido_id,
                    p.ticket, m.numero AS mesa_numero, pr.nome AS produto_nome
             FROM itens_pedido i
             JOIN pedidos p ON p.id = i.pedido_id
             LEFT JOIN mesas m ON m.id = p.mesa_id
             JOIN produtos pr ON pr.id = i.produto_id
             WHERE i.impresso_cozinha = 1 AND i.cancelado_em IS NULL
               AND i.servido_em IS NULL AND p.status = 'aberto'"""
    params: list = []
    if estacao:
        sql += " AND i.estacao_envio = ?"
        params.append(estacao)
    sql += " ORDER BY i.enviado_em, i.id"
    rows = conn.execute(sql, params).fetchall()
    return [
        {
            "itemId": r["item_id"],
            "pedidoId": r["pedido_id"],
            "produto": r["produto_nome"],
            "quantidade": r["quantidade"],
            "observacao": r["observacao"] or "",
            "estacao": r["estacao_envio"] or "",
            "ticket": r["ticket"] or "",
            "mesaNumero": r["mesa_numero"],
            "enviadoEm": r["enviado_em"] or "",
            "pronto": r["pronto_em"] is not None,
        }
        for r in rows
    ]


def listar_itens_por_envio(conn: sqlite3.Connection, pedido_id: int, impressos: bool) -> list[dict]:
    """Itens (impressos ou não) agrupados por setor — base da reimpressão."""
    flag = 1 if impressos else 0
    rows = conn.execute(
        """SELECT i.id, i.quantidade, i.observacao, p.nome AS produto_nome,
                  c.setor_impressao
           FROM itens_pedido i
           JOIN produtos p ON p.id = i.produto_id
           JOIN categorias c ON c.id = p.categoria_id
           WHERE i.pedido_id = ? AND i.impresso_cozinha = ? AND i.cancelado_em IS NULL
           ORDER BY c.setor_impressao, i.id""",
        (pedido_id, flag),
    ).fetchall()
    por_setor: dict[str, list[dict]] = {}
    for r in rows:
        advs = conn.execute(
            "SELECT nome, preco_centavos FROM itens_pedido_adicionais WHERE item_id = ? ORDER BY id",
            (r["id"],),
        ).fetchall()
        por_setor.setdefault(r["setor_impressao"], []).append(
            {
                "item_id": r["id"],
                "produto": r["produto_nome"],
                "quantidade": r["quantidade"],
                "observacao": r["observacao"],
                "adicionais": [{"nome": a["nome"], "preco_centavos": a["preco_centavos"]} for a in advs],
            }
        )
    return [{"setor": s, "itens": items} for s, items in por_setor.items()]
