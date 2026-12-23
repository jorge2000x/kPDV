"""Regras de desconto e troco (domínio puro, sem Qt)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.domain.desconto import exige_autorizacao, resolver_desconto
from src.domain.pagamento import calcular_troco


class TestResolverDesconto:
    def test_valor_em_reais_vira_centavos_e_percentual(self):
        centavos, pct = resolver_desconto(10000, "valor", "12,50")
        assert centavos == 1250
        assert pct == Decimal("12.5")

    def test_percentual_arredonda_no_centavo(self):
        centavos, pct = resolver_desconto(1999, "percentual", "10")
        assert centavos == 200  # 19,99 × 10% = 1,999 -> 2,00
        assert pct == Decimal("10")

    def test_percentual_aceita_virgula(self):
        centavos, _ = resolver_desconto(10000, "percentual", "7,5")
        assert centavos == 750

    @pytest.mark.parametrize("texto", ["0", "-5", ""])
    def test_valor_nao_positivo_recusado(self, texto):
        with pytest.raises(ValueError):
            resolver_desconto(10000, "valor", texto)

    def test_valor_maior_que_subtotal_recusado(self):
        with pytest.raises(ValueError, match="maior que o subtotal"):
            resolver_desconto(10000, "valor", "200,00")

    @pytest.mark.parametrize("texto", ["0", "101", "abc"])
    def test_percentual_fora_da_faixa_recusado(self, texto):
        with pytest.raises(ValueError):
            resolver_desconto(10000, "percentual", texto)

    def test_sem_subtotal_recusado(self):
        with pytest.raises(ValueError):
            resolver_desconto(0, "valor", "1,00")

    def test_modo_desconhecido_recusado(self):
        with pytest.raises(ValueError):
            resolver_desconto(10000, "fixo", "1")


def test_exige_autorizacao_so_acima_do_limite():
    assert exige_autorizacao(Decimal("10.01"), 10) is True
    assert exige_autorizacao(Decimal("10"), 10) is False


class TestCalcularTroco:
    def test_dinheiro_excedente_gera_troco(self):
        assert calcular_troco(1000, [("dinheiro", 2000)]) == 1000

    def test_pagamento_exato_sem_troco(self):
        assert calcular_troco(1000, [("dinheiro", 1000)]) == 0

    def test_cartao_nao_gera_troco(self):
        assert calcular_troco(1000, [("cartao", 1500)]) == 0

    def test_misto_so_o_excedente_em_dinheiro(self):
        # R$ 10 no cartão + R$ 20 em dinheiro para conta de R$ 25 -> troco R$ 5
        assert calcular_troco(2500, [("cartao", 1000), ("dinheiro", 2000)]) == 500

    def test_outros_maiores_que_total_zera(self):
        assert calcular_troco(1000, [("cartao", 1500)]) == 0

    def test_troco_redondo_para_cima(self):
        # troco 342 com múltiplo 10 -> 350 (F-068)
        assert calcular_troco(1000, [("dinheiro", 1342)], 10) == 350

    def test_troco_redondo_sem_troco_nao_altera(self):
        assert calcular_troco(1000, [("dinheiro", 1000)], 10) == 0
