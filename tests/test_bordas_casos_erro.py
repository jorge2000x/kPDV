"""Testes de borda e casos de erro — busca de bugs na lógica de negócio.

Estes testes exercitam cenarios extremos, transições de estado invalidas,
concorrência e integridades referenciais para encontrar bugs.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import notas as notas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.domain import totais as totais_mod
from src.domain.dinheiro import aplicar_percentual, multiplicar_centavos
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, StateError
from src.domain.totais import ItemCalc


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture
def setup(conn):
    uid = usuarios_repo.criar(conn, "Test", "test", "senha12345", "admin")
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    cat = produtos_repo.criar_categoria(conn, "Test", setor_impressao="cozinha")
    prod = produtos_repo.criar_produto(conn, cat, "Produto", 1000, "12345678", "102")
    return {"uid": uid, "tid": tid, "cat": cat, "prod": prod}


# ─────────────────────────────────────────────────────────────────────────────
# Bordas em cálculos monetários
# ─────────────────────────────────────────────────────────────────────────────


class TestBordasMonetarias:
    def test_multiplicacao_com_quantidade_fracionaria(self):
        """Quantidade fracionaria (0.333 kg) com arredondamento comercial."""
        # 1000 centavos * 0.333 = 333 centavos (arredondamento HALF_UP)
        resultado = multiplicar_centavos(1000, Decimal("0.333"))
        assert resultado == 333

    def test_multiplicacao_com_quantidade_zero(self):
        """Quantidade zero resulta em zero."""
        assert multiplicar_centavos(1000, Decimal(0)) == 0

    def test_aplicar_percentual_com_valor_zero(self):
        """Percentual sobre zero é zero."""
        assert aplicar_percentual(0, 10) == 0

    def test_aplicar_percentual_100(self):
        """100% do valor é o valor inteiro."""
        assert aplicar_percentual(1000, 100) == 1000

    def test_aplicar_percentual_fracionado(self):
        """Percentual fracionado com arredondamento."""
        # 10% de 1005 = 100.5 → 101 (HALF_UP)
        assert aplicar_percentual(1005, 10) == 101

    def test_total_item_com_desconto_maior_que_bruto(self):
        """Desconto maior que o bruto resulta em zero (nunca negativo)."""
        item = ItemCalc(qtd=Decimal(1), preco_unit=1000, desconto=5000)
        assert totais_mod.total_item(item) == 0

    def test_ratear_desconto_com_subtotal_zero(self):
        """Rateio com subtotal zero e desconto zero retorna zeros."""
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=0)]
        rateios = totais_mod.ratear_desconto(itens, 0)
        assert rateios == [0]

    def test_ratear_desconto_com_subtotal_zero_e_desconto_positivo(self):
        """Rateio com subtotal zero e desconto positivo lança erro."""
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=0)]
        with pytest.raises(RegraDeNegocioError, match="maior que o subtotal"):
            totais_mod.ratear_desconto(itens, 100)

    def test_ratear_desconto_soma_exata(self):
        """Soma dos rateios é exatamente o desconto total."""
        itens = [
            ItemCalc(qtd=Decimal(1), preco_unit=333),
            ItemCalc(qtd=Decimal(1), preco_unit=333),
            ItemCalc(qtd=Decimal(1), preco_unit=334),
        ]
        rateios = totais_mod.ratear_desconto(itens, 100)
        assert sum(rateios) == 100


# ─────────────────────────────────────────────────────────────────────────────
# Transições de estado invalidas
# ─────────────────────────────────────────────────────────────────────────────


class TestTransicoesInvalidas:
    def test_abrir_pedido_sem_turno(self, conn, setup):
        """Não pode abrir pedido sem turno aberto."""
        # Fecha o turno
        caixa_repo.fechar_turno(conn, setup["tid"], setup["uid"], 10000)
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        with pytest.raises(StateError, match="turno.*não está aberto"):
            pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)

    def test_adicionar_item_em_pedido_fechado(self, conn, setup):
        """Não pode adicionar item em pedido fechado."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pid = pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pid, setup["prod"], Decimal(1), 1000)
        pedidos_repo.recalcular(conn, pid)
        pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])
        with pytest.raises(StateError, match="está fechado"):
            pedidos_repo.adicionar_item(conn, pid, setup["prod"], Decimal(1), 1000)

    def test_fechar_pedido_ja_fechado(self, conn, setup):
        """Não pode fechar pedido já fechado."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pid = pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pid, setup["prod"], Decimal(1), 1000)
        pedidos_repo.recalcular(conn, pid)
        pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])
        with pytest.raises(StateError, match="já está fechado"):
            pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])

    def test_cancelar_pedido_com_nota_autorizada(self, conn, setup):
        """Não pode cancelar pedido com NFC-e autorizada (pedido já fechado)."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pid = pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pid, setup["prod"], Decimal(1), 1000)
        pedidos_repo.recalcular(conn, pid)
        pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])
        nota_id = notas_repo.criar_pendente(conn, pid, serie=1, numero=1, ambiente=2)
        notas_repo.atualizar_autorizada(
            conn,
            nota_id,
            chave_acesso="x" * 44,
            protocolo="123",
            url_qrcode=None,
            caminho_xml="/tmp/x.xml",
        )
        # Pedido já está fechado — erro é sobre status, não sobre nota
        with pytest.raises(StateError, match="já está fechado"):
            pedidos_repo.cancelar_pedido(conn, pid, "motivo", "admin")

    def test_abrir_segundo_pedido_na_mesma_mesa(self, conn, setup):
        """Mesa com pedido aberto não aceita segundo pedido."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        with pytest.raises(StateError, match="não livre"):
            pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)


# ─────────────────────────────────────────────────────────────────────────────
# Pagamentos — casos de borda
# ─────────────────────────────────────────────────────────────────────────────


class TestPagamentosBorda:
    def test_pagamento_valor_zero(self):
        """Pagamento de valor zero é rejeitado."""
        with pytest.raises(RegraDeNegocioError, match="positivo"):
            pgto.Pagamento("dinheiro", 0)

    def test_pagamento_forma_invalida(self):
        """Forma de pagamento inválida é rejeitada."""
        with pytest.raises(RegraDeNegocioError, match="inválida"):
            pgto.Pagamento("bitcoin", 1000)

    def test_troco_maior_que_dinheiro(self):
        """Troco é limitado ao valor em dinheiro."""
        # Dinheiro primeiro, depois Pix — Pix não pode exceder restante
        resultado = pgto.validar(
            [pgto.Pagamento("dinheiro", 500), pgto.Pagamento("pix", 1000)],
            total=1000,
        )
        # Pix de 1000 excede o restante de 500 após o dinheiro
        assert any("excede" in e for e in resultado.erros)

    def test_troco_valido_com_dinheiro_suficiente(self):
        """Troco válido quando dinheiro cobre o excedente."""
        resultado = pgto.validar(
            [pgto.Pagamento("pix", 500), pgto.Pagamento("dinheiro", 1000)],
            total=1000,
        )
        # soma=1500, total=1000, troco=500, dinheiro=1000 ≥ 500 ✓
        assert not resultado.erros
        assert resultado.troco == 500

    def test_troco_sem_dinheiro(self):
        """Troco sem pagamento em dinheiro é rejeitado."""
        resultado = pgto.validar(
            [pgto.Pagamento("pix", 1500)],
            total=1000,
        )
        assert any("troco" in e.lower() for e in resultado.erros)

    def test_cartao_excede_restante(self):
        """Cartão que excede o restante é rejeitado."""
        resultado = pgto.validar(
            [pgto.Pagamento("pix", 500), pgto.Pagamento("credito", 600)],
            total=1000,
        )
        assert any("excede" in e for e in resultado.erros)

    def test_dividir_igualmente_com_resto(self):
        """Divisão igualitária com resto distribui nas primeiras."""
        from src.domain.pagamento import dividir_igualmente

        partes = dividir_igualmente(100, 3)
        assert sum(partes) == 100
        assert partes == [34, 33, 33]

    def test_dividir_igualmente_n_zero(self):
        """Divisão por zero é rejeitada."""
        from src.domain.pagamento import dividir_igualmente

        with pytest.raises(RegraDeNegocioError):
            dividir_igualmente(100, 0)


# ─────────────────────────────────────────────────────────────────────────────
# Integridade referencial
# ─────────────────────────────────────────────────────────────────────────────


class TestIntegridadeReferencial:
    def test_adicionar_item_produto_inexistente(self, conn, setup):
        """Não pode adicionar item com produto inexistente."""
        import sqlite3

        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pid = pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        with pytest.raises(sqlite3.IntegrityError):  # FOREIGN KEY constraint
            pedidos_repo.adicionar_item(conn, pid, 99999, Decimal(1), 1000)

    def test_fechar_pedido_inexistente(self, conn, setup):
        """Não pode fechar pedido inexistente."""
        with pytest.raises(ResourceNotFoundError):
            pedidos_repo.fechar_pedido(conn, 99999, [pgto.Pagamento("dinheiro", 1000)])

    def test_obter_nota_inexistente(self, conn):
        with pytest.raises(ResourceNotFoundError):
            notas_repo.obter_nota(conn, 99999)

    def test_abrir_turno_com_valor_negativo(self, conn, setup):
        """Valor inicial negativo é rejeitado."""
        caixa_repo.fechar_turno(conn, setup["tid"], setup["uid"], 10000)
        with pytest.raises(RegraDeNegocioError, match="negativo"):
            caixa_repo.abrir_turno(conn, setup["uid"], valor_inicial_centavos=-100)


# ─────────────────────────────────────────────────────────────────────────────
# Caixa — casos de borda
# ─────────────────────────────────────────────────────────────────────────────


class TestCaixaBorda:
    def test_sangria_com_motivo_vazio(self, conn, setup):
        """Sangria sem motivo é rejeitada."""
        with pytest.raises(RegraDeNegocioError, match="motivo"):
            caixa_repo.registrar_movimento(conn, setup["tid"], "sangria", 100, "")

    def test_sangria_com_valor_zero(self, conn, setup):
        """Sangria de valor zero é rejeitada."""
        with pytest.raises(RegraDeNegocioError, match="positivo"):
            caixa_repo.registrar_movimento(conn, setup["tid"], "sangria", 0, "teste")

    def test_fechar_turno_com_pedido_aberto(self, conn, setup):
        """Não pode fechar turno com pedidos abertos."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedidos_repo.abrir_pedido(conn, "salao", setup["tid"], mesa_id=mid)
        with pytest.raises(StateError, match="pedido.*aberto"):
            caixa_repo.fechar_turno(conn, setup["tid"], setup["uid"], 10000)

    def test_fechar_turno_ja_fechado(self, conn, setup):
        """Não pode fechar turno já fechado."""
        caixa_repo.fechar_turno(conn, setup["tid"], setup["uid"], 10000)
        with pytest.raises(StateError, match="já está fechado"):
            caixa_repo.fechar_turno(conn, setup["tid"], setup["uid"], 10000)


# ─────────────────────────────────────────────────────────────────────────────
# Totais — casos de borda
# ─────────────────────────────────────────────────────────────────────────────


class TestTotaisBorda:
    def test_calcular_sem_itens(self):
        """Cálculo sem itens retorna totais zero."""
        t = totais_mod.calcular([])
        assert t.subtotal == 0
        assert t.total == 0

    def test_desconto_maior_que_subtotal(self):
        """Desconto maior que subtotal é rejeitado."""
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=1000)]
        with pytest.raises(RegraDeNegocioError, match="maior que o subtotal"):
            totais_mod.calcular(itens, desconto_total=2000)

    def test_desconto_negativo(self):
        """Desconto negativo é rejeitado."""
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=1000)]
        with pytest.raises(RegraDeNegocioError, match="negativo"):
            totais_mod.calcular(itens, desconto_total=-100)

    def test_taxa_servico_sobre_base_com_desconto(self):
        """Taxa de serviço é calculada sobre (subtotal - desconto)."""
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=1000)]
        t = totais_mod.calcular(itens, desconto_total=200, taxa_servico_pct=10)
        # subtotal=1000, desconto=200, base=800, taxa=80, total=880
        assert t.subtotal == 1000
        assert t.desconto == 200
        assert t.taxa_servico == 80
        assert t.total == 880
