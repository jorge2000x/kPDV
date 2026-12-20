"""Taxa de entrega digitada pelo operador (texto -> centavos)."""

import pytest

from src.domain.dinheiro import parse_taxa_entrega


@pytest.mark.parametrize(
    "texto,esperado",
    [("", 0), ("   ", 0), ("5", 500), ("12,50", 1250), ("1.234,56", 123456), ("R$ 7,90", 790)],
)
def test_taxa_valida(texto, esperado):
    assert parse_taxa_entrega(texto) == esperado


@pytest.mark.parametrize("texto", ["abc", "-3", "1,2,3"])
def test_taxa_invalida_lanca(texto):
    with pytest.raises(ValueError):
        parse_taxa_entrega(texto)
