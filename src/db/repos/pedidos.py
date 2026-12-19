"""Repositório de pedidos, itens e pagamentos."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

from src.db.database import transaction
from src.db.repos import mesas as mesas_repo
from src.domain import pagamento as pgto
from src.domain import totais as totais_mod
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, StateError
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


def abrir_pedido(conn: sqlite3.Connection, tipo: str, turno_id: int,
                  mesa_id: int | None = None) -> int:
    """Abre um pedido. Mesa passa a `ocupada` na mesma transação."""
    if tipo not in ("salao", "balcao", "delivery"):
        raise RegraDeNegocioError(f"tipo inválido: {tipo!r}")
    turno = conn.execute(
        "SELECT id FROM caixa_turnos WHERE id = ? AND status = 'aberto'", (turno_id,)
    ).fetchone()
    if turno is None:
        raise StateError(f"turno id={turno_id} não está aberto")
    if mesa_id is not None:
        mesa = mesas_repo.obter_mesa(conn, mesa_id)
        if mesa.status != "livre":
            raise StateError(f"mesa {mesa.numero} está {mesa.status}, não livre")
    with transaction(conn):
        cur = conn.execute(
            "INSERT INTO pedidos (tipo, mesa_id, turno_id) VALUES (?, ?, ?)",
            (tipo, mesa_id, turno_id),
        )
        if mesa_id is not None:
            mesas_repo.atualizar_status(conn, mesa_id, "ocupada")
    return cur.lastrowid


def obter_pedido(conn: sqlite3.Connection, pedido_id: int) -> Pedido:
    row = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    return _row_para_pedido(conn, row)


def obter_pedido_aberto_da_mesa(conn: sqlite3.Connection, mesa_id: int) -> Pedido | None:
    row = conn.execute(
        "SELECT * FROM pedidos WHERE mesa_id = ? AND status = 'aberto'", (mesa_id,)
    ).fetchone()
    return _row_para_pedido(conn, row) if row else None


def adicionar_item(conn: sqlite3.Connection, pedido_id: int, produto_id: int,
                    quantidade: Decimal, preco_unitario_centavos: int,
                    desconto_centavos: int = 0, observacao: str | None = None,
                    adicionais: list[dict] | None = None) -> int:
    """Adiciona item ao pedido. Adicionais: dicts {adicional_id, nome, preco_centavos}."""
    pedido = conn.execute("SELECT status FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    if pedido["status"] != "aberto":
        raise StateError(f"pedido id={pedido_id} está {pedido['status']}")
    with transaction(conn):
        cur = conn.execute(
            """INSERT INTO itens_pedido
               (pedido_id, produto_id, quantidade, preco_unitario_centavos, desconto_centavos, observacao)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (pedido_id, produto_id, float(quantidade), preco_unitario_centavos,
             desconto_centavos, observacao),
        )
        item_id = cur.lastrowid
        for adv in adicionais or []:
            conn.execute(
                "INSERT INTO itens_pedido_adicionais (item_id, adicional_id, nome, preco_centavos) "
                "VALUES (?, ?, ?, ?)",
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
                str(item["quantidade"]), item["produto_nome"],
                cancelado=True,
            )
            bytes_cancel += lay.comanda_rodape()
            from src.db.repos import fila_impressao as fila_repo
            fila_repo.enfileirar(conn, setor, bytes_cancel)


def definir_cliente_doc(conn: sqlite3.Connection, pedido_id: int, cpf_cnpj: str | None) -> None:
    with transaction(conn):
        conn.execute("UPDATE pedidos SET cliente_cpf_cnpj = ? WHERE id = ?", (cpf_cnpj, pedido_id))


def _coletar_itens_calc(conn: sqlite3.Connection, pedido_id: int) -> list[ItemCalc]:
    itens = []
    rows = conn.execute(
        "SELECT * FROM itens_pedido WHERE pedido_id = ? AND cancelado_em IS NULL",
        (pedido_id,),
    ).fetchall()
    for r in rows:
        advs = conn.execute(
            "SELECT preco_centavos FROM itens_pedido_adicionais WHERE item_id = ?", (r["id"],)
        ).fetchall()
        itens.append(ItemCalc(
            qtd=Decimal(str(r["quantidade"])),
            preco_unit=r["preco_unitario_centavos"],
            desconto=r["desconto_centavos"],
            adicionais=tuple(a["preco_centavos"] for a in advs),
        ))
    return itens


def recalcular(conn: sqlite3.Connection, pedido_id: int, desconto_total: int | None = None,
                taxa_servico_pct: Decimal | float | str | None = None) -> Totais:
    """Recalcula e grava totais. Se desconto_total/taxa_servico_pct forem None,
    preserva os valores já salvos no pedido."""
    atual = conn.execute(
        "SELECT desconto_total_centavos, taxa_servico_pct FROM pedidos WHERE id = ?",
        (pedido_id,),
    ).fetchone()
    if desconto_total is None:
        desconto_total = int(atual["desconto_total_centavos"] or 0) if atual else 0
    if taxa_servico_pct is None:
        taxa_servico_pct = float(atual["taxa_servico_pct"] or 0) if atual else None
        if taxa_servico_pct == 0:
            taxa_servico_pct = None

    itens = _coletar_itens_calc(conn, pedido_id)
    t = totais_mod.calcular(itens, desconto_total=desconto_total, taxa_servico_pct=taxa_servico_pct)
    with transaction(conn):
        conn.execute(
            """UPDATE pedidos SET subtotal_centavos = ?, desconto_centavos = ?,
               desconto_total_centavos = ?, taxa_servico_pct = ?,
               acrescimo_centavos = ?, total_centavos = ? WHERE id = ?""",
            (t.subtotal, t.desconto, desconto_total,
             float(taxa_servico_pct) if taxa_servico_pct else 0,
             t.taxa_servico, t.total, pedido_id),
        )
    return t


def listar_itens_nao_impressos(conn: sqlite3.Connection, pedido_id: int) -> list[dict]:
    """Itens ainda não enviados à cozinha, agrupados por setor de impressão."""
    rows = conn.execute(
        """SELECT i.id, i.quantidade, i.observacao, i.preco_unitario_centavos,
                  p.nome AS produto_nome, c.setor_impressao
           FROM itens_pedido i
           JOIN produtos p ON p.id = i.produto_id
           JOIN categorias c ON c.id = p.categoria_id
           WHERE i.pedido_id = ? AND i.impresso_cozinha = 0 AND i.cancelado_em IS NULL
           ORDER BY c.setor_impressao, i.id""",
        (pedido_id,),
    ).fetchall()
    por_setor: dict[str, list[dict]] = {}
    for r in rows:
        advs = conn.execute(
            "SELECT nome, preco_centavos FROM itens_pedido_adicionais WHERE item_id = ? ORDER BY id",
            (r["id"],),
        ).fetchall()
        setor = r["setor_impressao"]
        por_setor.setdefault(setor, []).append({
            "item_id": r["id"],
            "produto": r["produto_nome"],
            "quantidade": r["quantidade"],
            "observacao": r["observacao"],
            "adicionais": [{"nome": a["nome"], "preco_centavos": a["preco_centavos"]} for a in advs],
        })
    return [{"setor": s, "itens": items} for s, items in por_setor.items()]


def marcar_itens_impressos(conn: sqlite3.Connection, item_ids: list[int]) -> None:
    with transaction(conn):
        for iid in item_ids:
            conn.execute("UPDATE itens_pedido SET impresso_cozinha = 1 WHERE id = ?", (iid,))


def fechar_pedido(conn: sqlite3.Connection, pedido_id: int,
                   pagamentos: list[pgto.Pagamento]) -> pgto.ResultadoPagamento:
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

        resultado = pgto.validar(pagamentos, total)
        if resultado.erros:
            raise RegraDeNegocioError("; ".join(resultado.erros))
        if resultado.restante > 0:
            raise RegraDeNegocioError(f"pagamento insuficiente: restante {resultado.restante} centavos")

        # Grava troco apenas uma vez — na última parcela em dinheiro
        troco_pendente = resultado.troco
        for p in pagamentos:
            troco_deste = 0
            if p.forma == "dinheiro" and troco_pendente > 0:
                troco_deste = min(p.valor, troco_pendente)
                troco_pendente -= troco_deste
            conn.execute(
                """INSERT INTO pagamentos
                   (pedido_id, forma, codigo_tpag, valor_centavos, troco_centavos, bandeira, codigo_autorizacao)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (pedido_id, p.forma, pgto.TPAG[p.forma], p.valor, troco_deste,
                 p.bandeira, p.autorizacao),
            )

        conn.execute(
            "UPDATE pedidos SET status = 'fechado', fechado_em = datetime('now','localtime') WHERE id = ?",
            (pedido_id,),
        )
        if pedido["mesa_id"] is not None:
            mesas_repo.atualizar_status(conn, pedido["mesa_id"], "livre")
    return resultado


def cancelar_pedido(conn: sqlite3.Connection, pedido_id: int, motivo: str,
                     papel: str) -> None:
    """Cancela pedido aberto (sem nota autorizada). Exige papel admin/caixa."""
    if papel not in ("admin", "caixa"):
        raise RegraDeNegocioError("apenas admin ou caixa podem cancelar pedidos")
    pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
    if pedido is None:
        raise ResourceNotFoundError(f"pedido id={pedido_id} não encontrado")
    if pedido["status"] != "aberto":
        raise StateError(f"pedido já está {pedido['status']}")
    nota = conn.execute(
        "SELECT id FROM notas_fiscais WHERE pedido_id = ? AND status IN ('autorizada','contingencia')",
        (pedido_id,),
    ).fetchone()
    if nota:
        raise StateError("pedido tem NFC-e autorizada/contingência; cancele a nota primeiro (plano 09)")
    with transaction(conn):
        conn.execute(
            "UPDATE pedidos SET status = 'cancelado', fechado_em = datetime('now','localtime') WHERE id = ?",
            (pedido_id,),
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
        itens.append(ItemPedido(
            id=ir["id"], produto_id=ir["produto_id"], nome_produto=ir["produto_nome"],
            quantidade=Decimal(str(ir["quantidade"])),
            preco_unitario_centavos=ir["preco_unitario_centavos"],
            desconto_centavos=ir["desconto_centavos"], observacao=ir["observacao"],
            adicionais=[dict(a) for a in advs], cancelado_em=ir["cancelado_em"],
            impresso_cozinha=bool(ir["impresso_cozinha"]),
        ))
    return Pedido(
        id=row["id"], tipo=row["tipo"], status=row["status"], mesa_id=row["mesa_id"],
        turno_id=row["turno_id"], cliente_cpf_cnpj=row["cliente_cpf_cnpj"],
        subtotal_centavos=row["subtotal_centavos"], desconto_centavos=row["desconto_centavos"],
        acrescimo_centavos=row["acrescimo_centavos"], total_centavos=row["total_centavos"],
        itens=itens,
    )


def transferir_mesa(conn: sqlite3.Connection, pedido_id: int, nova_mesa_id: int,
                    usuario_id: int | None = None, motivo: str | None = None) -> None:
    """Transfere um pedido aberto de uma mesa para outra (mesma transação).

    Grava histórico em pedidos_transferencias e auditoria.
    """
    with transaction(conn):
        pedido = conn.execute(
            "SELECT * FROM pedidos WHERE id = ? AND status = 'aberto'", (pedido_id,)
        ).fetchone()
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


def juntar_mesas(conn: sqlite3.Connection, mesa_origem_id: int, mesa_destino_id: int,
                  usuario_id: int | None = None, motivo: str | None = None) -> int:
    """Junta dois pedidos de mesas diferentes no pedido da mesa destino.

    Retorna o id do pedido destino. A mesa origem fica livre.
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
        # Move itens do pedido origem para o destino (preserva impresso_cozinha)
        conn.execute(
            "UPDATE itens_pedido SET pedido_id = ? WHERE pedido_id = ?",
            (pedido_destino["id"], pedido_origem["id"]),
        )
        # Move adicionais dos itens movidos
        conn.execute(
            """UPDATE itens_pedido_adicionais SET item_id = (
                   SELECT id FROM itens_pedido WHERE pedido_id = ? AND produto_id = itens_pedido_adicionais.item_id
               ) WHERE item_id IN (SELECT id FROM itens_pedido WHERE pedido_id = ?)""",
            (pedido_destino["id"], pedido_origem["id"]),
        )
        # Cancela o pedido origem
        conn.execute(
            "UPDATE pedidos SET status = 'cancelado', fechado_em = datetime('now','localtime') WHERE id = ?",
            (pedido_origem["id"],),
        )
        # Libera a mesa origem
        mesas_repo.atualizar_status(conn, mesa_origem_id, "livre")
        # Recalcula o pedido destino
        recalcular(conn, pedido_destino["id"])
        # Grava histórico de junção
        conn.execute(
            """INSERT INTO pedidos_transferencias
               (pedido_origem_id, pedido_destino_id, mesa_origem_id, mesa_destino_id,
                tipo, usuario_id, motivo)
               VALUES (?, ?, ?, ?, 'juntar_mesas', ?, ?)""",
            (pedido_origem["id"], pedido_destino["id"], mesa_origem_id,
             mesa_destino_id, usuario_id, motivo),
        )
        # Auditoria
        if usuario_id is not None:
            from src.db.repos import auditoria as auditoria_repo
            auditoria_repo.registrar(
                conn, usuario_id, "juntar_mesas",
                f"origem={pedido_origem['id']} destino={pedido_destino['id']}",
            )
        return pedido_destino["id"]
