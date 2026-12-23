"""Quantidades e fatores de estoque: rejeitam NaN, inf, negativos e texto."""

from decimal import Decimal

import pytest

from src.domain.erros import ValidationError
from src.domain.quantidades import fator_conversao, quantidade_nao_negativa


@pytest.mark.parametrize("valor,esperado", [("", 0.0), ("2,5", 2.5), (3, 3.0), (0, 0.0)])
def test_quantidade_valida(valor, esperado):
    assert quantidade_nao_negativa(valor, "Qtd") == Decimal(str(esperado))


@pytest.mark.parametrize("valor", ["nan", "inf", "-1", "abc"])
def test_quantidade_invalida(valor):
    with pytest.raises(ValidationError):
        quantidade_nao_negativa(valor, "Qtd")


@pytest.mark.parametrize("valor", ["0", "-2", "nan", "inf", "x"])
def test_fator_invalido(valor):
    with pytest.raises(ValidationError):
        fator_conversao(valor)


def test_fator_valido():
    assert fator_conversao("12,5") == Decimal("12.5")
