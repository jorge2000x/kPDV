"""Gate M4: split em 3 pagamentos, troco redondo, parcial retomável, cancelamento."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database, seed
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import parametros as parametros_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.domain.erros import RegraDeNegocioError, StateError
from src.services import payment_service


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "m4.db")
    database.migrate(c)
    yield c
    c.close()


def _operador(conn, papel="caixa"):
    return usuarios_repo.criar(conn, "Operador", papel, "senha-operador", papel)


def _pedido_em_pre_conta(conn, total_itens=1):
    """Pedido entregue e em pré-conta, pronto para receber pagamentos."""
    seed.seed_cardapio_demo(conn)
    uid = _operador(conn)
    turno = caixa_repo.abrir_turno(conn, uid, 0)
    mesa_id = mesas_repo.criar_mesa(conn, 4, "Mesa 4")
    pid = pedidos_repo.abrir_pedido(conn, "salao", turno, mesa_id=mesa_id, pessoas_qtd=2)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    for _ in range(total_itens):
        pedidos_repo.adicionar_item(conn, pid, burger.id, Decimal(1), burger.preco_centavos)
    pedidos_repo.recalcular(conn, pid)
    pedido = pedidos_repo.obter_pedido(conn, pid)
    pedidos_repo.marcar_itens_impressos(conn, [i.id for i in pedido.itens])
    pedidos_repo.sincronizar_estado_envio(conn, pid)
    for item in pedido.itens:
        pedidos_repo.marcar_item_pronto(conn, item.id, uid)
        pedidos_repo.marcar_item_servido(conn, item.id, uid)
    pedidos_repo.solicitar_pre_conta(conn, pid, uid)
    return uid, pid, mesa_id


# ---------- Domínio ----------

def test_pagamento_parcelas_validacao():
    assert pgto.Pagamento("credito", 1000, parcelas=12).parcelas == 12
    for invalida in (0, 13, -1):
        with pytest.raises(RegraDeNegocioError):
            pgto.Pagamento("credito", 1000, parcelas=invalida)


def test_troco_redondo_dominio():
    assert pgto.aplicar_troco_redondo(342, 10) == (350, 8)
    assert pgto.aplicar_troco_redondo(340, 10) == (340, 0)
    assert pgto.aplicar_troco_redondo(342, 5) == (345, 3)
    assert pgto.aplicar_troco_redondo(342, 0) == (342, 0)
    assert pgto.aplicar_troco_redondo(0, 10) == (0, 0)


# ---------- Gate: 3 pagamentos, saldos exatos ----------

def test_gate_tres_pagamentos_saldos_exatos(conn):
    uid, pid, mesa_id = _pedido_em_pre_conta(conn, total_itens=4)
    total = pedidos_repo.obter_pedido(conn, pid).total_centavos
    assert total == 4 * 1990

    r1 = payment_service.registrar_pagamento(conn, pid, pgto.Pagamento("dinheiro", 2000), uid)
    assert r1["restante"] == total - 2000 and not r1["quitado"]
    assert pedidos_repo.obter_pedido(conn, pid).estado == "parcialmente_pago"

    r2 = payment_service.registrar_pagamento(
        conn, pid, pgto.Pagamento("credito", 3000, parcelas=2, contactless=True), uid
    )
    assert r2["restante"] == total - 5000 and not r2["quitado"]

    restante_final = total - 5000
    r3 = payment_service.registrar_pagamento(
        conn, pid, pgto.Pagamento("dinheiro", restante_final + 750), uid
    )
    assert r3["quitado"] is True and r3["troco"] == 750

    pedido = pedidos_repo.obter_pedido(conn, pid)
    assert pedido.status == "fechado" and pedido.estado == "fechado"
    linhas = payment_service.listar_pagamentos(conn, pid)
    assert [lin["valor"] for lin in linhas] == [2000, 3000, restante_final + 750]
    assert linhas[1]["parcelas"] == 2 and linhas[1]["contactless"] is True
    assert linhas[0]["status"] == linhas[1]["status"] == "confirmed"
    assert sum(lin["valor"] for lin in linhas) - r3["troco"] == total
    assert mesas_repo.obter_mesa(conn, mesa_id).status == "livre"
    row = conn.execute("SELECT fiscal_pending FROM pedidos WHERE id = ?", (pid,)).fetchone()
    assert row["fiscal_pending"] == 1


def test_split_fechamento_direto_tres_formas(conn):
    """Gate pelo fluxo completo: fechar_pedido com dinheiro+cartão 2×+dinheiro."""
    _uid, pid, _mesa = _pedido_em_pre_conta(conn, total_itens=2)
    total = pedidos_repo.obter_pedido(conn, pid).total_centavos  # 3980
    resultado = pedidos_repo.fechar_pedido(conn, pid, [
        pgto.Pagamento("dinheiro", 1000),
        pgto.Pagamento("credito", 2000, parcelas=2, contactless=True),
        pgto.Pagamento("dinheiro", (total - 3000) + 500),  # restante + troco 500
    ])
    assert resultado.quitado and resultado.troco == 500
    linhas = payment_service.listar_pagamentos(conn, pid)
    assert linhas[1]["parcelas"] == 2 and linhas[1]["contactless"] is True
    assert linhas[2]["troco"] == 500
    assert sum(lin["valor"] for lin in linhas) - 500 == total


# ---------- Troco redondo aplicado e visível ----------

def test_troco_redondo_aplicado_e_ajuste_no_recibo(conn):
    parametros_repo.definir(conn, "troco_redondo_centavos", "10")
    _uid, pid, _mesa = _pedido_em_pre_conta(conn, total_itens=1)  # 1990
    resultado = pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 2332)])
    # troco exato 342 -> redondo 350, ajuste 8
    assert resultado.troco == 350 and resultado.troco_ajuste == 8
    linhas = payment_service.listar_pagamentos(conn, pid)
    assert linhas[0]["troco"] == 350 and linhas[0]["ajusteArredondamento"] == 8
    from src.services import escpos_layout as lay
    recibo = lay.recibo_fechamento(
        "Loja", pid, [("1", "X-Burguer", "R$ 19,90")], [("dinheiro", "R$ 23,32")],
        "R$ 3,50", "R$ 19,90", ajuste_arredondamento="R$ 0,08",
    ).decode("cp860")
    assert "Ajuste arredondamento: R$ 0,08" in recibo


# ---------- Parcial + retomada após restart ----------

def test_pagamento_parcial_retomada_apos_restart(tmp_path):
    db_path = tmp_path / "m4.db"
    c = database.connect(db_path)
    database.migrate(c)
    uid, pid, _mesa = _pedido_em_pre_conta(c, total_itens=2)
    total = pedidos_repo.obter_pedido(c, pid).total_centavos
    payment_service.registrar_pagamento(c, pid, pgto.Pagamento("pix", 1000), uid)
    c.close()

    c2 = database.connect(db_path)
    pedido = pedidos_repo.obter_pedido(c2, pid)
    assert pedido.estado == "parcialmente_pago"
    assert payment_service.soma_confirmada(c2, pid) == 1000
    linhas = payment_service.listar_pagamentos(c2, pid)
    assert len(linhas) == 1 and linhas[0]["forma"] == "pix"
    fechamento = payment_service.close_if_settled(c2, pid, uid)
    assert fechamento["quitado"] is False and fechamento["restante"] == total - 1000
    resultado = payment_service.registrar_pagamento(
        c2, pid, pgto.Pagamento("dinheiro", total - 1000), uid
    )
    assert resultado["quitado"] is True
    assert payment_service.close_if_settled(c2, pid, uid)["fiscal_pending"] is True
    c2.close()


# ---------- Cancelamento de pagamento: permissão + auditoria ----------

def test_cancelar_pagamento_exige_permissao_e_audita(conn):
    uid, pid, _mesa = _pedido_em_pre_conta(conn, total_itens=2)
    total = pedidos_repo.obter_pedido(conn, pid).total_centavos
    payment_service.registrar_pagamento(conn, pid, pgto.Pagamento("dinheiro", 1000), uid)
    pagamento_id = payment_service.listar_pagamentos(conn, pid)[0]["id"]

    with pytest.raises(RegraDeNegocioError):
        payment_service.cancelar_pagamento(
            conn, pagamento_id, uid, "lançado por engano", papel="garcom"
        )
    resultado = payment_service.cancelar_pagamento(
        conn, pagamento_id, uid, "lançado por engano", papel="caixa"
    )
    assert resultado["restante"] == total
    assert payment_service.soma_confirmada(conn, pid) == 0
    assert pedidos_repo.obter_pedido(conn, pid).estado == "aguardando_pagamento"
    auditoria = conn.execute(
        "SELECT usuario_id, detalhe FROM auditoria WHERE acao = 'cancelar_pagamento'"
    ).fetchall()
    assert len(auditoria) == 1 and auditoria[0]["usuario_id"] == uid
    assert "lançado por engano" in auditoria[0]["detalhe"]
    # Cancelado não conta mais: fechar exige o total inteiro de novo
    linhas = pedidos_repo.listar_pagamentos(conn, pid, apenas_confirmados=False)
    assert linhas[0]["status"] == "cancelled"
    assert payment_service.listar_pagamentos(conn, pid) == []


def test_cancelar_pagamento_apos_fechamento_e_bloqueado(conn):
    uid, pid, _mesa = _pedido_em_pre_conta(conn, total_itens=1)
    total = pedidos_repo.obter_pedido(conn, pid).total_centavos
    pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", total)])
    pagamento_id = payment_service.listar_pagamentos(conn, pid)[0]["id"]
    with pytest.raises(StateError):
        payment_service.cancelar_pagamento(
            conn, pagamento_id, uid, "engano", papel="admin"
        )
