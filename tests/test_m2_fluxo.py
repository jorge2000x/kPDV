"""Gate M2: máquina de estados (válidas+inválidas), pricing e fluxo completo."""

from __future__ import annotations

import time
from decimal import Decimal

import pytest

from src.db import database, seed
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import order_state, pricing
from src.domain.erros import InvalidTransitionError, RegraDeNegocioError
from src.domain.pagamento import Pagamento
from src.domain.salao import calcular_divisao_por_itens
from src.domain.totais import ItemCalc
from src.services import escpos_layout as lay


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "m2.db")
    database.migrate(c)
    yield c
    c.close()


def _operador(conn):
    return usuarios_repo.criar(conn, "Operador", "operador", "senha-operador", "caixa")


def _turno(conn):
    uid = _operador(conn)
    return uid, caixa_repo.abrir_turno(conn, uid, 0)


# ---------- Máquina de estados: 100% das transições do diagrama ----------


def test_transicoes_pedido_validas_do_diagrama():
    pares = [
        (order_state.StatusPedido.ABERTO, order_state.StatusPedido.PARCIAL_ENVIADO),
        (order_state.StatusPedido.PARCIAL_ENVIADO, order_state.StatusPedido.AGUARDANDO_PRODUCAO),
        (order_state.StatusPedido.AGUARDANDO_PRODUCAO, order_state.StatusPedido.PRONTO),
        (order_state.StatusPedido.PRONTO, order_state.StatusPedido.ENTREGUE),
        (order_state.StatusPedido.ENTREGUE, order_state.StatusPedido.PRE_CONTA),
        (order_state.StatusPedido.PRE_CONTA, order_state.StatusPedido.AGUARDANDO_PAGAMENTO),
        (order_state.StatusPedido.AGUARDANDO_PAGAMENTO, order_state.StatusPedido.PARCIALMENTE_PAGO),
        (order_state.StatusPedido.PARCIALMENTE_PAGO, order_state.StatusPedido.FECHADO),
        (order_state.StatusPedido.ABERTO, order_state.StatusPedido.CANCELADO),
        (order_state.StatusPedido.PARCIAL_ENVIADO, order_state.StatusPedido.CANCELADO),
        (order_state.StatusPedido.PRE_CONTA, order_state.StatusPedido.ABERTO),
    ]
    for atual, destino in pares:
        assert order_state.pode_transicionar(atual, destino), (atual, destino)
        order_state.validar_transicao(atual, destino)  # não levanta


def test_transicoes_pedido_invalidas_rejeitadas():
    invalidas = [
        (order_state.StatusPedido.ABERTO, order_state.StatusPedido.FECHADO),
        # ABERTO->PRE_CONTA virou válido (extensão operacional do caixa); ver
        # test_pre_conta_desde_aberto_e_invalida_apos_pagar.
        (order_state.StatusPedido.FECHADO, order_state.StatusPedido.ABERTO),
        (order_state.StatusPedido.CANCELADO, order_state.StatusPedido.ABERTO),
        (order_state.StatusPedido.PRE_CONTA, order_state.StatusPedido.FECHADO),
        (order_state.StatusPedido.ENTREGUE, order_state.StatusPedido.FECHADO),
        (order_state.StatusPedido.AGUARDANDO_PRODUCAO, order_state.StatusPedido.CANCELADO),
    ]
    for atual, destino in invalidas:
        assert not order_state.pode_transicionar(atual, destino), (atual, destino)
        with pytest.raises(InvalidTransitionError):
            order_state.validar_transicao(atual, destino)


def test_transicoes_item_e_derivacao():
    S = order_state.StatusItem
    assert order_state.pode_transicionar_item(S.PENDING, S.SENT)
    assert order_state.pode_transicionar_item(S.SENT, S.READY)
    assert order_state.pode_transicionar_item(S.READY, S.SERVED)
    assert order_state.pode_transicionar_item(S.SENT, S.CANCELLED)
    with pytest.raises(InvalidTransitionError):
        order_state.validar_transicao_item(S.PENDING, S.SERVED)
    with pytest.raises(InvalidTransitionError):
        order_state.validar_transicao_item(S.SERVED, S.CANCELLED)

    class Item:
        cancelado_em = pronto_em = servido_em = None
        impresso_cozinha = False

    item = Item()
    assert order_state.estado_item(item) == S.PENDING
    item.impresso_cozinha = True
    assert order_state.estado_item(item) == S.SENT
    item.pronto_em = "2026-12-19 12:00:00"
    assert order_state.estado_item(item) == S.READY
    item.servido_em = "2026-12-19 12:05:00"
    assert order_state.estado_item(item) == S.SERVED
    item.cancelado_em = "2026-12-19 12:06:00"
    assert order_state.estado_item(item) == S.CANCELLED


# ---------- Pricing ----------


def test_pricing_meio_a_meio_fracao_couvert_divisao():
    assert pricing.preco_meio_a_meio(2990, 3990) == 3990  # maior metade
    assert pricing.couvert_por_pessoa(500, 2) == 1000


# ---------- Fluxo completo (gate): mesa -> itens -> enviar -> pré-conta -> dividir -> pagar -> fechar ----------


def test_fluxo_completo_mesa_ate_fechado(conn):
    seed.seed_cardapio_demo(conn)
    uid, turno_id = _turno(conn)
    mesa_id = mesas_repo.criar_mesa(conn, 5, "Mesa 5")
    pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id, pessoas_qtd=2, garcom_id=uid)
    pedido = pedidos_repo.obter_pedido(conn, pid)
    assert pedido.ticket == "5-01" and pedido.estado == "aberto"

    pizza = next(p for p in produtos_repo.listar_produtos(conn) if "Margherita" in p.nome)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    preco_pizza_m = produtos_repo.preco_da_grade(pizza, "M")

    # 6 lançamentos: pizza inteira M, pizza fração 0.5, burger c/ adicional, refri...
    pedidos_repo.adicionar_item(conn, pid, pizza.id, Decimal(1), preco_pizza_m)
    pedidos_repo.adicionar_item(conn, pid, pizza.id, Decimal("0.5"), preco_pizza_m)
    ponto = next(
        g for g in produtos_repo.listar_grupos_do_produto(conn, burger.id) if g["nome"] == "Ponto da carne"
    )
    opcao_ponto = ponto["adicionais"][0]
    pedidos_repo.adicionar_item(
        conn,
        pid,
        burger.id,
        Decimal(2),
        burger.preco_centavos,
        adicionais=[
            {"adicional_id": opcao_ponto["id"], "nome": opcao_ponto["nome"], "preco_centavos": 0},
            {"adicional_id": None, "nome": "Queijo extra", "preco_centavos": 300},
        ],
    )
    refri = next(p for p in produtos_repo.listar_produtos(conn) if "Refrigerante" in p.nome)
    pedidos_repo.adicionar_item(conn, pid, refri.id, Decimal(3), refri.preco_centavos)
    pedidos_repo.recalcular(conn, pid, taxa_servico_pct=10)

    # Envio parcial: marca só os dois primeiros itens
    pedido = pedidos_repo.obter_pedido(conn, pid)
    pedidos_repo.marcar_itens_impressos(conn, [i.id for i in pedido.itens[:2]])
    estado = pedidos_repo.sincronizar_estado_envio(conn, pid)
    assert estado == "parcial_enviado"
    # Envio do restante (via repo de não impressos)
    pendentes = pedidos_repo.listar_itens_nao_impressos(conn, pid)
    ids_restantes = [it["item_id"] for g in pendentes for it in g["itens"]]
    pedidos_repo.marcar_itens_impressos(conn, ids_restantes)
    assert pedidos_repo.sincronizar_estado_envio(conn, pid) == "aguardando_producao"

    # Produção/serviço de todos os itens
    pedido = pedidos_repo.obter_pedido(conn, pid)
    for item in pedido.itens:
        pedidos_repo.marcar_item_pronto(conn, item.id, uid)
    assert pedidos_repo.obter_pedido(conn, pid).estado == "pronto"
    for item in pedido.itens:
        pedidos_repo.marcar_item_servido(conn, item.id, uid)
    assert pedidos_repo.obter_pedido(conn, pid).estado == "entregue"

    pedidos_repo.solicitar_pre_conta(conn, pid, uid)
    assert pedidos_repo.obter_pedido(conn, pid).estado == "pre_conta"

    # Divisão por item em 2 subcontas e pagamento em dinheiro (2ª com troco)
    pedido = pedidos_repo.obter_pedido(conn, pid)
    itens_calc = [
        ItemCalc(
            qtd=i.quantidade,
            preco_unit=i.preco_unitario_centavos,
            desconto=i.desconto_centavos,
            adicionais=tuple(a["preco_centavos"] for a in i.adicionais),
        )
        for i in pedido.itens
        if not i.cancelado_em
    ]
    subconta_1 = calcular_divisao_por_itens(itens_calc, {0, 1})
    restante = pedido.total_centavos - subconta_1
    r1 = pedidos_repo.pagar_parcial(conn, pid, Pagamento("dinheiro", subconta_1), uid)
    assert r1["quitado"] is False and r1["restante"] == restante
    assert pedidos_repo.obter_pedido(conn, pid).estado == "parcialmente_pago"
    r2 = pedidos_repo.pagar_parcial(conn, pid, Pagamento("dinheiro", restante + 1000), uid)
    assert r2["quitado"] is True and r2["troco"] == 1000
    fechado = pedidos_repo.obter_pedido(conn, pid)
    assert fechado.status == "fechado" and fechado.estado == "fechado"
    assert mesas_repo.obter_mesa(conn, mesa_id).status == "livre"


def test_pre_conta_desde_aberto_e_invalida_apos_pagar(conn):
    # Extensão operacional: caixa pode pedir a conta de qualquer estado ativo;
    # depois de iniciar pagamento, pedir de novo é transição inválida.
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    mesa_id = mesas_repo.criar_mesa(conn, 7, "Mesa 7")
    pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)
    pedidos_repo.solicitar_pre_conta(conn, pid, _uid)
    assert pedidos_repo.obter_pedido(conn, pid).estado == "pre_conta"
    with pytest.raises(InvalidTransitionError):
        pedidos_repo.solicitar_pre_conta(conn, pid, _uid)


def test_cancelar_item_apos_envio_enfileira_ticket(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    item_id = pedidos_repo.adicionar_item(conn, pid, burger.id, Decimal(1), burger.preco_centavos)
    pedidos_repo.marcar_itens_impressos(conn, [item_id])
    pedidos_repo.cancelar_item(conn, item_id, "cliente desistiu")
    fila = conn.execute("SELECT COUNT(*) AS c FROM fila_impressao WHERE destino = 'cozinha'").fetchone()["c"]
    assert fila >= 1
    pedido = pedidos_repo.obter_pedido(conn, pid)
    assert pedido.itens[0].cancelado_em is not None


# ---------- Comandas múltiplas, layout, couvert/rolha ----------


def test_multiplas_comandas_e_layout_persistem(conn, tmp_path):
    _uid, turno_id = _turno(conn)
    mesa_id = mesas_repo.criar_mesa(conn, 9, "Mesa 9")
    p1 = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id, pessoas_qtd=2)
    p2 = pedidos_repo.abrir_pedido(
        conn,
        "salao",
        turno_id,
        mesa_id=mesa_id,
        pessoas_qtd=4,
        permitir_mesa_ocupada=True,
    )
    comandas = pedidos_repo.listar_comandas_da_mesa(conn, mesa_id)
    assert [c.id for c in comandas] == [p1, p2]
    assert comandas[0].ticket == "9-01" and comandas[1].ticket == "9-02"

    mesas_repo.atualizar_layout(conn, mesa_id, 120, 40, 180, 120, "Varanda")
    conn.close()
    conn2 = database.connect(tmp_path / "m2.db")
    mesa = mesas_repo.obter_mesa(conn2, mesa_id)
    assert (mesa.x, mesa.y, mesa.w, mesa.h, mesa.area) == (120.0, 40.0, 180.0, 120.0, "Varanda")
    detalhes = [
        m
        for m in __import__("src.db.repos.mesas_detalhes", fromlist=["x"]).listar_com_pedidos(conn2)
        if m.mesa_id == mesa_id
    ]
    assert detalhes[0].comandas_count == 2
    conn2.close()


def test_couvert_e_rolha_entram_no_total(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    mesa_id = mesas_repo.criar_mesa(conn, 3, "Mesa 3")
    pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id, pessoas_qtd=2)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    pedidos_repo.adicionar_item(conn, pid, burger.id, Decimal(1), burger.preco_centavos)
    pedidos_repo.recalcular(conn, pid)
    pedidos_repo.definir_couvert_por_pessoa(conn, pid, 500)  # 2 pessoas -> 1000
    pedidos_repo.definir_rolha(conn, pid, 2000)
    pedido = pedidos_repo.obter_pedido(conn, pid)
    assert pedido.couvert_centavos == 1000 and pedido.rolha_centavos == 2000
    assert pedido.total_centavos == 1990 + 1000 + 2000


# ---------- Reimpressão numerada ----------


def test_reimpressao_numerada_no_rodape():
    conf = lay.conferencia_mesa(
        "Loja",
        "5",
        42,
        [("1", "Pizza", "R$ 39,90")],
        "R$ 39,90",
        "R$ 43,89",
        "R$ 43,89",
        1,
        reimpressao=2,
    )
    assert b"REIMPRESS" in conf and b"N" in conf
    rodape = lay.comanda_rodape(reimpressao=1)
    assert b"REIMPRESS" in rodape
    recibo = lay.recibo_fechamento(
        "Loja",
        42,
        [("1", "Pizza", "R$ 39,90")],
        [("dinheiro", "R$ 50,00")],
        "R$ 6,11",
        "R$ 43,89",
        reimpressao=3,
    )
    assert b"RECIBO" in recibo and b"REIMPRESS" in recibo


# ---------- Regressões de revisão: sync em salto duplo + fechar com parcial ----------


def test_envio_total_sync_direto_e_fechar_com_parcial(conn):
    seed.seed_cardapio_demo(conn)
    uid, turno_id = _turno(conn)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    ponto = next(
        g for g in produtos_repo.listar_grupos_do_produto(conn, burger.id) if g["nome"] == "Ponto da carne"
    )
    opcao_ponto = ponto["adicionais"][0]
    item_id = pedidos_repo.adicionar_item(
        conn, pid, burger.id, Decimal(1), burger.preco_centavos,
        adicionais=[
            {"adicional_id": opcao_ponto["id"], "nome": opcao_ponto["nome"], "preco_centavos": 0}
        ],
    )
    pedidos_repo.recalcular(conn, pid)
    pedidos_repo.marcar_itens_impressos(conn, [item_id])
    # Um único sync já sai de aberto direto para aguardando_producao
    assert pedidos_repo.sincronizar_estado_envio(conn, pid) == "aguardando_producao"
    pedidos_repo.marcar_item_pronto(conn, item_id, uid)
    pedidos_repo.marcar_item_servido(conn, item_id, uid)
    pedidos_repo.solicitar_pre_conta(conn, pid, uid)
    total = pedidos_repo.obter_pedido(conn, pid).total_centavos
    metade = total // 2
    r1 = pedidos_repo.pagar_parcial(conn, pid, Pagamento("dinheiro", metade), uid)
    assert not r1["quitado"]
    # Fechar pelo fluxo completo abatendo o parcial já pago (sem cobrança dupla)
    resultado = pedidos_repo.fechar_pedido(conn, pid, [Pagamento("dinheiro", total - metade)])
    assert resultado.quitado
    assert pedidos_repo.obter_pedido(conn, pid).estado == "fechado"


# ---------- Performance do toque (V-5): melhor de 5 < 100 ms ----------


def test_latencia_lancar_item_e_buscar(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    pizza = next(p for p in produtos_repo.listar_produtos(conn) if "Margherita" in p.nome)

    def lancamento():
        pedidos_repo.adicionar_item(conn, pid, pizza.id, Decimal(1), pizza.preco_centavos)
        pedidos_repo.recalcular(conn, pid)

    melhor = min(_tempo(lancamento) for _ in range(5))
    assert melhor < 0.100, f"lançar+recalcular levou {melhor:.3f}s"

    melhor_busca = min(_tempo(lambda: produtos_repo.buscar_produtos(conn, "pizza")) for _ in range(5))
    assert melhor_busca < 0.100, f"busca levou {melhor_busca:.3f}s"


def test_grupos_desvincular_e_validacao_envio(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    grupos = produtos_repo.listar_grupos_do_produto(conn, burger.id)
    ponto = next(g for g in grupos if g["nome"] == "Ponto da carne")
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    # Burger sem adicional do grupo obrigatório: envio deve ser recusado
    item_id = pedidos_repo.adicionar_item(
        conn, pid, burger.id, Decimal(1), burger.preco_centavos
    )
    with pytest.raises(RegraDeNegocioError, match="Ponto da carne"):
        pedidos_repo.validar_min_max_grupos(conn, [item_id])
    # Com a opção do grupo, valida; desvincular remove a exigência
    opcao = ponto["adicionais"][0]
    pedidos_repo.adicionar_item(
        conn, pid, burger.id, Decimal(1), burger.preco_centavos,
        adicionais=[{"adicional_id": opcao["id"], "nome": opcao["nome"], "preco_centavos": 0}],
    )
    pedidos_repo.validar_min_max_grupos(conn, [item_id + 1])
    produtos_repo.desvincular_grupo_produto(conn, burger.id, ponto["grupoId"])
    pedidos_repo.validar_min_max_grupos(conn, [item_id])
    restantes = produtos_repo.listar_grupos_do_produto(conn, burger.id)
    assert all(g["grupoId"] != ponto["grupoId"] for g in restantes)


def test_free_qty_gratis_no_mais_barato(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    refri = next(p for p in produtos_repo.listar_produtos(conn) if "Refrigerante" in p.nome)
    grupo = produtos_repo.criar_grupo_modificador(conn, "Promo", 0, 9, 1)
    advs = []
    for nome, preco in (("Promo barata", 300), ("Promo cara", 400)):
        adv = produtos_repo.criar_adicional(conn, nome, preco)
        produtos_repo.atribuir_adicional_grupo(conn, adv, grupo)
        advs.append({"adicional_id": adv, "nome": nome, "preco_centavos": preco})
    produtos_repo.vincular_grupo_produto(conn, refri.id, grupo)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    pedidos_repo.adicionar_item(conn, pid, refri.id, Decimal(1), refri.preco_centavos, adicionais=advs)
    pedidos_repo.recalcular(conn, pid)
    assert pedidos_repo.obter_pedido(conn, pid).total_centavos == refri.preco_centavos + 400


def test_voltar_pre_conta_restaura_estado_envio(conn):
    seed.seed_cardapio_demo(conn)
    uid, turno_id = _turno(conn)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    pizza = next(p for p in produtos_repo.listar_produtos(conn) if "Margherita" in p.nome)
    item_id = pedidos_repo.adicionar_item(conn, pid, pizza.id, Decimal(1), pizza.preco_centavos)
    pedidos_repo.marcar_itens_impressos(conn, [item_id])
    assert pedidos_repo.sincronizar_estado_envio(conn, pid) == "aguardando_producao"
    pedidos_repo.solicitar_pre_conta(conn, pid, uid)
    pedidos_repo.voltar_pre_conta(conn, pid, uid)
    assert pedidos_repo.obter_pedido(conn, pid).estado == "aguardando_producao"


def _tempo(fn) -> float:
    inicio = time.perf_counter()
    fn()
    return time.perf_counter() - inicio


def test_mover_item_entre_comandas(conn):
    seed.seed_cardapio_demo(conn)
    _uid, turno_id = _turno(conn)
    mesa1 = mesas_repo.criar_mesa(conn, 11, "Mesa 11")
    mesa2 = mesas_repo.criar_mesa(conn, 12, "Mesa 12")
    origem = pedidos_repo.abrir_pedido(
        conn, "salao", turno_id, mesa_id=mesa1, pessoas_qtd=2
    )
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    item_id = pedidos_repo.adicionar_item(
        conn, origem, burger.id, Decimal(1), burger.preco_centavos
    )
    pedidos_repo.recalcular(conn, origem)
    destino = pedidos_repo.abrir_pedido(
        conn, "salao", turno_id, mesa_id=mesa2, pessoas_qtd=1
    )

    abertos = pedidos_repo.listar_pedidos_abertos(conn)
    assert {a["id"] for a in abertos} == {origem, destino}
    assert next(a for a in abertos if a["id"] == destino)["mesaNumero"] == 12

    pedidos_repo.transferir_item(conn, item_id, destino, usuario_id=_uid)
    assert pedidos_repo.obter_pedido(conn, origem).total_centavos == 0
    assert pedidos_repo.obter_pedido(conn, destino).total_centavos == burger.preco_centavos
