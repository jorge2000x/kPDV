"""Validação dos parâmetros gravados pela tela de configurações."""

import pytest

from src.domain.erros import ValidationError
from src.domain.parametros import validar_parametro


def test_chave_fora_da_allowlist_recusada():
    with pytest.raises(ValidationError):
        validar_parametro("senha_admin", "x")


@pytest.mark.parametrize("valor", ["2", "true", ""])
def test_flag_so_zero_ou_um(valor):
    with pytest.raises(ValidationError):
        validar_parametro("kot_por_item", valor)


def test_flag_valida():
    assert validar_parametro("kot_por_item", " 1 ") == "1"


@pytest.mark.parametrize("valor", ["150", "-1", "abc"])
def test_percentual_faixa(valor):
    with pytest.raises(ValidationError):
        validar_parametro("taxa_servico_percentual", valor)


def test_percentual_valido():
    assert validar_parametro("taxa_servico_percentual", "10") == "10"


@pytest.mark.parametrize("valor", ["3", "20"])
def test_troco_redondo_so_0_5_10(valor):
    with pytest.raises(ValidationError):
        validar_parametro("troco_redondo_centavos", valor)


def test_inteiro_nao_negativo():
    with pytest.raises(ValidationError):
        validar_parametro("limite_cpf_obrigatorio_centavos", "-5")
