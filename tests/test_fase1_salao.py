"""Testes dos critérios de aceite da Fase 1 — Salão e Cozinha de Combate.

Nota: usa SQL direto para evitar transactions aninhadas dos repos.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.domain.erros import ValidationError
from src.domain.salao import (
    calcular_divisao_igual,
    calcular_divisao_por_itens,
    validar_transferencia,
)
from src.domain.totais import ItemCalc


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


# ---------- Critério 1: Dividir R$ 100,00 por 3 = 10000 centavos ----------


def test_divisao_igual_soma_exata():
    """Dividir R$ 100,00 (10000 centavos) por 3 deve somar exatamente 10000."""
    partes = calcular_divisao_igual(10000, 3)
    assert sum(partes) == 10000
    assert partes == [3334, 3333, 3333]


def test_divisao_igual_valida_entradas():
    with pytest.raises(ValidationError):
        calcular_divisao_igual(10000, 1)  # pessoas < 2
    with pytest.raises(ValidationError):
        calcular_divisao_igual(0, 3)  # total <= 0


# ---------- Critério 2: validar_transferencia ----------


def test_validar_transferencia_origem_aberta():
    """Origem deve estar aberta."""
    validar_transferencia("aberto", "livre", "transferir")  # OK
    with pytest.raises(ValidationError):
        validar_transferencia("fechado", "livre", "transferir")
    with pytest.raises(ValidationError):
        validar_transferencia("cancelado", "livre", "transferir")


def test_validar_transferencia_destino_livre():
    """Para transferir, destino deve estar livre."""
    validar_transferencia("aberto", "livre", "transferir")  # OK
    with pytest.raises(ValidationError):
        validar_transferencia("aberto", "ocupada", "transferir")


def test_validar_transferencia_destino_ocupada():
    """Para juntar, destino deve estar ocupada."""
    validar_transferencia("aberto", "ocupada", "juntar")  # OK
    with pytest.raises(ValidationError):
        validar_transferencia("aberto", "livre", "juntar")


# ---------- Critério 3: calcular_divisao_por_itens ----------


def test_divisao_por_itens_basico():
    """Calcula total de itens selecionados."""
    itens = [
        ItemCalc(qtd=Decimal(2), preco_unit=1000, desconto=0, adicionais=()),
        ItemCalc(qtd=Decimal(1), preco_unit=500, desconto=0, adicionais=()),
        ItemCalc(qtd=Decimal(1), preco_unit=300, desconto=0, adicionais=()),
    ]
    total = calcular_divisao_por_itens(itens, {0, 1})
    assert total == 2500


def test_divisao_por_itens_com_desconto():
    """Aplica desconto proporcional."""
    itens = [
        ItemCalc(qtd=Decimal(1), preco_unit=1000, desconto=0, adicionais=()),
        ItemCalc(qtd=Decimal(1), preco_unit=1000, desconto=0, adicionais=()),
    ]
    total = calcular_divisao_por_itens(itens, {0, 1}, desconto_pct=10.0)
    assert total == 1800


def test_divisao_por_itens_com_taxa():
    """Aplica taxa de serviço proporcional."""
    itens = [
        ItemCalc(qtd=Decimal(1), preco_unit=1000, desconto=0, adicionais=()),
    ]
    total = calcular_divisao_por_itens(itens, {0}, taxa_servico_pct=10.0)
    assert total == 1100


def test_divisao_por_itens_sem_selecao():
    with pytest.raises(ValidationError):
        calcular_divisao_por_itens([], set())


# ---------- Critério 4: cálculo de valor por pessoa ----------


def test_calcular_valor_por_pessoa():
    from src.domain.salao import calcular_valor_por_pessoa

    assert calcular_valor_por_pessoa(10000, 3) == 3333
    assert calcular_valor_por_pessoa(10000, 1) == 10000
    with pytest.raises(ValidationError):
        calcular_valor_por_pessoa(10000, 0)
