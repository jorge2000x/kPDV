"""Testes de repositórios de pedidos e caixa (com banco temporário)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.domain.erros import RegraDeNegocioError, StateError


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture()
def usuario_id(conn):
    return usuarios_repo.criar(conn, "Operador", "op", "senha123", "caixa")


@pytest.fixture()
def turno_id(conn, usuario_id):
    return caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=10000)


@pytest.fixture()
def categoria_id(conn):
    return produtos_repo.criar_categoria(conn, "Lanches")


@pytest.fixture()
def produto_id(conn, categoria_id):
    return produtos_repo.criar_produto(conn, categoria_id, "X-Burguer", 1990, "16810100", "102")


@pytest.fixture()
def mesa_id(conn):
    return mesas_repo.criar_mesa(conn, 1, "Mesa 1")


class TestPedidosRepo:
    def test_abrir_pedido_balcao(self, conn, turno_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        p = pedidos_repo.obter_pedido(conn, pid)
        assert p.tipo == "balcao"
        assert p.status == "aberto"
        assert p.mesa_id is None

    def test_abrir_pedido_mesa_ocupa_mesa(self, conn, turno_id, mesa_id):
        pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)
        mesa = mesas_repo.obter_mesa(conn, mesa_id)
        assert mesa.status == "ocupada"
        aberto = pedidos_repo.obter_pedido_aberto_da_mesa(conn, mesa_id)
        assert aberto.id == pid

    def test_abrir_pedido_sem_turno_falha(self, conn):
        with pytest.raises(StateError):
            pedidos_repo.abrir_pedido(conn, "balcao", turno_id=999)

    def test_segundo_pedido_na_mesma_mesa_bloqueado(self, conn, turno_id, mesa_id):
        pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)
        with pytest.raises(StateError):
            pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)

    def test_adicionar_item_e_recalcular(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(2), 1990)
        t = pedidos_repo.recalcular(conn, pid)
        assert t.subtotal == 3980
        assert t.total == 3980
        p = pedidos_repo.obter_pedido(conn, pid)
        assert p.total_centavos == 3980
        assert len(p.itens) == 1

    def test_adicionar_item_com_adicional(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(
            conn,
            pid,
            produto_id,
            Decimal(1),
            1990,
            adicionais=[{"adicional_id": None, "nome": "Bacon", "preco_centavos": 500}],
        )
        t = pedidos_repo.recalcular(conn, pid)
        assert t.subtotal == 2490  # 1990 + 500

    def test_cancelar_item(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        iid = pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990)
        pedidos_repo.cancelar_item(conn, iid, "cliente desistiu")
        t = pedidos_repo.recalcular(conn, pid)
        assert t.subtotal == 0

    def test_fechar_pedido_com_pagamento(self, conn, turno_id, mesa_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pid)
        resultado = pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 2000)])
        assert resultado.troco == 10
        p = pedidos_repo.obter_pedido(conn, pid)
        assert p.status == "fechado"
        mesa = mesas_repo.obter_mesa(conn, mesa_id)
        assert mesa.status == "livre"

    def test_fechar_pedido_pagamento_insuficiente(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pid)
        with pytest.raises(RegraDeNegocioError):
            pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("pix", 1000)])

    def test_fechar_pedido_ja_fechado(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pid)
        pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1990)])
        with pytest.raises(StateError):
            pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1990)])

    def test_cancelar_pedido_sem_permissao(self, conn, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        with pytest.raises(RegraDeNegocioError):
            pedidos_repo.cancelar_pedido(conn, pid, "motivo", papel="garcom")

    def test_cancelar_pedido_com_permissao(self, conn, turno_id, mesa_id):
        pid = pedidos_repo.abrir_pedido(conn, "salao", turno_id, mesa_id=mesa_id)
        pedidos_repo.cancelar_pedido(conn, pid, "cliente foi embora", papel="caixa")
        p = pedidos_repo.obter_pedido(conn, pid)
        assert p.status == "cancelado"
        mesa = mesas_repo.obter_mesa(conn, mesa_id)
        assert mesa.status == "livre"

    def test_listar_itens_nao_impressos(self, conn, turno_id, categoria_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990, observacao="sem cebola")
        grupos = pedidos_repo.listar_itens_nao_impressos(conn, pid)
        assert len(grupos) == 1
        assert grupos[0]["setor"] == "cozinha"
        assert grupos[0]["itens"][0]["observacao"] == "sem cebola"
        pedidos_repo.marcar_itens_impressos(conn, [grupos[0]["itens"][0]["item_id"]])
        assert pedidos_repo.listar_itens_nao_impressos(conn, pid) == []


class TestCaixaRepo:
    def test_abrir_turno(self, conn, usuario_id):
        tid = caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=5000)
        turno = caixa_repo.obter_turno(conn, tid)
        assert turno.status == "aberto"
        assert turno.valor_inicial_centavos == 5000

    def test_segundo_turno_aberto_bloqueado(self, conn, usuario_id, turno_id):
        with pytest.raises(StateError):
            caixa_repo.abrir_turno(conn, usuario_id)

    def test_suprimento_e_sangria(self, conn, turno_id):
        caixa_repo.registrar_movimento(conn, turno_id, "suprimento", 5000, "fundo de troco extra")
        caixa_repo.registrar_movimento(conn, turno_id, "sangria", 2000, "retirada para banco")
        resumo = caixa_repo.resumir_turno(conn, turno_id)
        assert resumo.suprimentos == 5000
        assert resumo.sangrias == 2000
        # esperado = 10000 + 0 + 5000 - 2000 = 13000
        assert resumo.dinheiro_esperado == 13000

    def test_sangria_excede_esperado(self, conn, turno_id):
        with pytest.raises(RegraDeNegocioError):
            caixa_repo.registrar_movimento(conn, turno_id, "sangria", 999999, "muito")

    def test_movimento_sem_motivo(self, conn, turno_id):
        with pytest.raises(RegraDeNegocioError):
            caixa_repo.registrar_movimento(conn, turno_id, "suprimento", 1000, "")

    def test_fechar_turno_sem_pedidos_abertos(self, conn, usuario_id, turno_id):
        resultado = caixa_repo.fechar_turno(conn, turno_id, usuario_id, valor_contado_centavos=10000)
        assert resultado["diferenca"] == 0
        turno = caixa_repo.obter_turno(conn, turno_id)
        assert turno.status == "fechado"

    def test_fechar_turno_com_pedido_aberto_bloqueado(self, conn, usuario_id, turno_id, produto_id):
        pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        with pytest.raises(StateError):
            caixa_repo.fechar_turno(conn, turno_id, usuario_id, valor_contado_centavos=10000)

    def test_fechar_turno_diferenca_sem_justificativa(self, conn, usuario_id, turno_id):
        with pytest.raises(RegraDeNegocioError):
            caixa_repo.fechar_turno(conn, turno_id, usuario_id, valor_contado_centavos=9000)

    def test_fechar_turno_diferenca_com_justificativa(self, conn, usuario_id, turno_id):
        resultado = caixa_repo.fechar_turno(
            conn,
            turno_id,
            usuario_id,
            valor_contado_centavos=9000,
            observacao="falta de R$ 10 no fundo de troco",
        )
        assert resultado["diferenca"] == -1000
        turno = caixa_repo.obter_turno(conn, turno_id)
        assert turno.observacao_fechamento == "falta de R$ 10 no fundo de troco"

    def test_resumo_com_venda_fechada(self, conn, usuario_id, turno_id, produto_id):
        pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
        pedidos_repo.adicionar_item(conn, pid, produto_id, Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pid)
        pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 2000)])
        resumo = caixa_repo.resumir_turno(conn, turno_id)
        assert resumo.vendas_dinheiro_bruto == 2000
        assert resumo.troco_dado == 10
        # esperado = 10000 + (2000 - 10) = 11990
        assert resumo.dinheiro_esperado == 11990
