"""Alíquotas do cadastro de produto: vazio = 0, número entre 0 e 100."""

from decimal import Decimal

import pytest

from src.domain.aliquota import aliquota_valida, parse_aliquota


@pytest.mark.parametrize(
    "texto,esperado", [("", "0"), ("18", "18"), ("18,5", "18.5"), (" 7.25 ", "7.25"), ("100", "100")]
)
def test_aliquota_valida(texto, esperado):
    assert parse_aliquota(texto) == Decimal(esperado)
    assert aliquota_valida(texto)


@pytest.mark.parametrize("texto", ["abc", "-1", "101", "nan", "inf", "1,2,3"])
def test_aliquota_invalida(texto):
    with pytest.raises(ValueError):
        parse_aliquota(texto)
    assert not aliquota_valida(texto)
