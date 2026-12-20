"""Contagem de cédulas e moedas do fechamento de caixa (domínio puro, sem Qt)."""

from __future__ import annotations

import pytest

from src.domain.contagem import CEDULAS_MOEDAS_CENTAVOS, total_contagem_centavos


def test_contagem_vazia_zera():
    assert total_contagem_centavos([0] * len(CEDULAS_MOEDAS_CENTAVOS)) == 0


def test_contagem_soma_cedulas_e_moedas():
    # 2 notas de R$ 100 + 1 moeda de R$ 0,50 + 3 moedas de R$ 0,05 = R$ 200,65
    qtds = [0, 2, 0, 0, 0, 0, 0, 0, 1, 0, 0, 3]
    assert total_contagem_centavos(qtds) == 20065


def test_contagem_uma_de_cada_soma_o_total_de_denominacoes():
    assert total_contagem_centavos([1] * len(CEDULAS_MOEDAS_CENTAVOS)) == sum(
        CEDULAS_MOEDAS_CENTAVOS
    )


def test_quantidade_grande_nao_perde_precisao():
    qtds = [0] * len(CEDULAS_MOEDAS_CENTAVOS)
    qtds[-1] = 10**6  # 1 milhão de moedas de R$ 0,05
    assert total_contagem_centavos(qtds) == 5 * 10**6


def test_quantidade_negativa_recusada():
    qtds = [0] * len(CEDULAS_MOEDAS_CENTAVOS)
    qtds[0] = -1
    with pytest.raises(ValueError):
        total_contagem_centavos(qtds)


def test_quantidade_nao_inteira_recusada():
    qtds = [0] * len(CEDULAS_MOEDAS_CENTAVOS)
    qtds[0] = 1.5  # type: ignore[list-item]
    with pytest.raises(ValueError):
        total_contagem_centavos(qtds)


def test_booleano_nao_conta_como_quantidade():
    qtds = [0] * len(CEDULAS_MOEDAS_CENTAVOS)
    qtds[0] = True  # type: ignore[list-item]
    with pytest.raises(ValueError):
        total_contagem_centavos(qtds)


def test_numero_de_posicoes_errado_recusado():
    with pytest.raises(ValueError):
        total_contagem_centavos([0, 0, 0])
