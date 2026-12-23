import pytest

from src.domain.dinheiro import (
    aplicar_percentual,
    formatar_brl,
    multiplicar_centavos,
    parse_brl,
)


def test_multiplicar_quantidade_inteira():
    assert multiplicar_centavos(1990, 3) == 5970


def test_multiplicar_quantidade_fracionada_arredonda_meio_para_cima():
    assert multiplicar_centavos(1990, "0.5") == 995
    assert multiplicar_centavos(333, "0.5") == 167  # 166,5 -> 167


def test_float_nao_gera_artefato_binario():
    assert multiplicar_centavos(1000, 0.1) == 100


def test_peso_em_kg():
    assert multiplicar_centavos(6990, "0.350") == 2447  # 2446,5 -> 2447


def test_taxa_de_servico_10_por_cento():
    assert aplicar_percentual(10000, 10) == 1000
    assert aplicar_percentual(1999, "10") == 200  # 199,9 -> 200


@pytest.mark.parametrize(
    "texto,esperado",
    [("19,90", 1990), ("1.234,56", 123456), ("R$ 5", 500), ("0,5", 50), ("7", 700)],
)
def test_parse_brl(texto, esperado):
    assert parse_brl(texto) == esperado


@pytest.mark.parametrize("texto", ["", "abc", "R$"])
def test_parse_brl_invalido(texto):
    with pytest.raises(ValueError):
        parse_brl(texto)


@pytest.mark.parametrize(
    "centavos,esperado",
    [(1990, "R$ 19,90"), (123456, "R$ 1.234,56"), (5, "R$ 0,05"), (-250, "-R$ 2,50"), (0, "R$ 0,00")],
)
def test_formatar_brl(centavos, esperado):
    assert formatar_brl(centavos) == esperado
