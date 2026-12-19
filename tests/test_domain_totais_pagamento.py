"""Testes de domain/totais.py, domain/pagamento.py e domain/caixa.py (funções puras)."""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from src.domain import caixa as caixa_domain
from src.domain import pagamento as pgto
from src.domain import totais as tot
from src.domain.erros import RegraDeNegocioError


def item(preco: int, qtd: str = "1", desconto: int = 0, adicionais: tuple[int, ...] = ()) -> tot.ItemCalc:
    return tot.ItemCalc(qtd=Decimal(qtd), preco_unit=preco, desconto=desconto, adicionais=adicionais)


class TestTotais:
    def test_total_item_simples(self):
        assert tot.total_item(item(1990)) == 1990

    def test_total_item_com_quantidade_fracionada(self):
        # 0,350 kg de item a 1000 centavos/kg = 350 centavos
        assert tot.total_item(item(1000, qtd="0.350")) == 350

    def test_total_item_com_adicionais(self):
        # (1000 + 300 + 200) × 2 = 3000
        assert tot.total_item(item(1000, qtd="2", adicionais=(300, 200))) == 3000

    def test_total_item_com_desconto(self):
        assert tot.total_item(item(1000, desconto=200)) == 800

    def test_total_item_nunca_negativo(self):
        assert tot.total_item(item(1000, desconto=5000)) == 0

    def test_calcular_subtotal(self):
        t = tot.calcular([item(1000), item(2000, qtd="2")])
        assert t.subtotal == 5000
        assert t.total == 5000

    def test_calcular_com_desconto(self):
        t = tot.calcular([item(1000), item(2000)], desconto_total=500)
        assert t.subtotal == 3000
        assert t.desconto == 500
        assert t.total == 2500

    def test_calcular_com_taxa_servico(self):
        t = tot.calcular([item(1000)], taxa_servico_pct=10)
        assert t.subtotal == 1000
        assert t.taxa_servico == 100
        assert t.total == 1100

    def test_calcular_desconto_e_taxa(self):
        # subtotal 1000, desconto 200 → base 800, taxa 10% = 80, total 880
        t = tot.calcular([item(1000)], desconto_total=200, taxa_servico_pct=10)
        assert t.total == 880

    def test_desconto_maior_que_subtotal(self):
        with pytest.raises(RegraDeNegocioError):
            tot.calcular([item(1000)], desconto_total=2000)

    def test_desconto_negativo(self):
        with pytest.raises(RegraDeNegocioError):
            tot.calcular([item(1000)], desconto_total=-100)

    def test_ratear_desconto_soma_exata(self):
        itens = [item(333), item(333), item(334)]
        rateios = tot.ratear_desconto(itens, 100)
        assert sum(rateios) == 100
        assert len(rateios) == 3

    def test_ratear_desconto_zero(self):
        assert tot.ratear_desconto([item(1000)], 0) == [0]

    def test_propiedade_soma_sempre_bate_1000_combinacoes(self):
        rng = random.Random(42)
        for _ in range(1000):
            n = rng.randint(1, 5)
            itens = [
                item(rng.randint(1, 5000), qtd=str(rng.choice(["1", "2", "0.5", "1.5"])),
                     desconto=rng.randint(0, 200))
                for _ in range(n)
            ]
            subtotal = sum(tot.total_item(i) for i in itens)
            desc = rng.randint(0, subtotal) if subtotal > 0 else 0
            pct = rng.choice([None, 0, 5, 10, 12.5])
            t = tot.calcular(itens, desconto_total=desc, taxa_servico_pct=pct)
            assert t.subtotal == subtotal
            assert t.total >= 0
            rateios = tot.ratear_desconto(itens, desc)
            assert sum(rateios) == desc


class TestPagamento:
    def test_pagamento_unico_dinheiro_exato(self):
        r = pgto.validar([pgto.Pagamento("dinheiro", 1000)], 1000)
        assert r.quitado
        assert r.restante == 0
        assert r.troco == 0

    def test_pagamento_dinheiro_com_troco(self):
        r = pgto.validar([pgto.Pagamento("dinheiro", 2000)], 1000)
        assert r.quitado
        assert r.troco == 1000

    def test_pagamento_insuficiente(self):
        r = pgto.validar([pgto.Pagamento("dinheiro", 500)], 1000)
        assert not r.quitado
        assert r.restante == 500

    def test_pagamento_dividido(self):
        pags = [
            pgto.Pagamento("pix", 500),
            pgto.Pagamento("credito", 300),
            pgto.Pagamento("dinheiro", 200),
        ]
        r = pgto.validar(pags, 1000)
        assert r.quitado
        assert r.troco == 0

    def test_cartao_nao_pode_exceder(self):
        pags = [pgto.Pagamento("credito", 1500)]
        r = pgto.validar(pags, 1000)
        assert r.erros

    def test_troco_so_com_dinheiro(self):
        pags = [pgto.Pagamento("pix", 1500)]
        r = pgto.validar(pags, 1000)
        assert r.erros

    def test_forma_invalida(self):
        with pytest.raises(RegraDeNegocioError):
            pgto.Pagamento("bitcoin", 100)

    def test_valor_negativo(self):
        with pytest.raises(RegraDeNegocioError):
            pgto.Pagamento("dinheiro", -100)

    def test_nenhum_pagamento(self):
        r = pgto.validar([], 1000)
        assert r.restante == 1000
        assert r.erros

    def test_dividir_igualmente(self):
        partes = pgto.dividir_igualmente(1000, 3)
        assert sum(partes) == 1000
        assert partes == [334, 333, 333]

    def test_dividir_igualmente_exato(self):
        assert pgto.dividir_igualmente(1200, 4) == [300, 300, 300, 300]

    def test_tpag_mapping(self):
        assert pgto.TPAG["dinheiro"] == "01"
        assert pgto.TPAG["pix"] == "17"
        assert pgto.TPAG["credito"] == "03"


class TestCaixaDomain:
    def test_dinheiro_esperado_basico(self):
        r = caixa_domain.ResumoCaixa(valor_inicial=10000)
        assert r.dinheiro_esperado == 10000

    def test_dinheiro_esperado_com_vendas_e_troco(self):
        # Cenário do plano 06: 100 inicial + 300 dinheiro − 20 troco − 50 sangria = 330
        r = caixa_domain.ResumoCaixa(
            valor_inicial=10000,
            vendas_dinheiro_bruto=30000,
            troco_dado=2000,
            sangrias=5000,
        )
        assert r.vendas_dinheiro_liquido == 28000
        assert r.dinheiro_esperado == 10000 + 28000 - 5000  # 33000 = R$ 330,00

    def test_diferenca(self):
        r = caixa_domain.ResumoCaixa(valor_inicial=10000)
        assert r.diferenca(10000) == 0
        assert r.diferenca(10500) == 500   # sobra
        assert r.diferenca(9500) == -500   # falta

    def test_resumir_com_dados(self):
        pagamentos = [
            {"forma": "dinheiro", "valor_centavos": 5000, "troco_centavos": 1000},
            {"forma": "pix", "valor_centavos": 3000, "troco_centavos": 0},
            {"forma": "credito", "valor_centavos": 2000, "troco_centavos": 0},
        ]
        movements = [
            {"tipo": "suprimento", "valor_centavos": 1000},
            {"tipo": "sangria", "valor_centavos": 500},
        ]
        pedidos = [
            {"desconto_centavos": 200, "acrescimo_centavos": 100, "status": "fechado"},
            {"desconto_centavos": 0, "acrescimo_centavos": 0, "status": "cancelado"},
        ]
        notas = [
            {"status": "autorizada"},
            {"status": "contingencia"},
            {"status": "cancelada"},
        ]
        r = caixa_domain.resumir(10000, pagamentos, movements, pedidos, notas)
        assert r.vendas_dinheiro_bruto == 5000
        assert r.troco_dado == 1000
        assert r.vendas_pix == 3000
        assert r.vendas_cartao == 2000
        assert r.suprimentos == 1000
        assert r.sangrias == 500
        assert r.descontos == 200
        assert r.taxas_servico == 100
        assert r.notas_emitidas == 1
        assert r.notas_contingencia == 1
        assert r.notas_canceladas == 1
        assert r.pedidos_cancelados == 1
        # esperado = 10000 + (5000-1000) + 1000 - 500 = 14500
        assert r.dinheiro_esperado == 14500
