"""Propriedades (Hypothesis) da aritmética monetária: centavos exatos, rateio e troco."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from src.domain.dinheiro import formatar_brl, multiplicar_centavos, parse_brl
from src.domain.pagamento import Pagamento, aplicar_troco_redondo, dividir_igualmente, validar
from src.domain.pricing import valor_fracao
from src.domain.totais import ItemCalc, ratear_desconto, total_item

centavos = st.integers(min_value=0, max_value=10_000_000)
precos = st.integers(min_value=0, max_value=500_000)
quantidades = st.decimals(min_value=Decimal("0.001"), max_value=Decimal("999"), places=3)


# ---------------------------------------------------------------- dinheiro
@given(preco=precos, qtd=quantidades)
def test_multiplicar_e_inteiro_e_arredondado_half_up(preco, qtd):
    resultado = multiplicar_centavos(preco, qtd)
    assert isinstance(resultado, int)
    exato = Decimal(preco) * qtd
    # Diferença para o valor exato nunca passa de meio centavo (ROUND_HALF_UP)
    assert abs(Decimal(resultado) - exato) <= Decimal("0.5")


def test_half_up_no_meio_exato():
    # 0,5 centavo arredonda para cima (não para o par, como ROUND_HALF_EVEN)
    assert multiplicar_centavos(1, Decimal("0.5")) == 1
    assert multiplicar_centavos(3, Decimal("0.5")) == 2  # 1,5 -> 2
    assert multiplicar_centavos(5, Decimal("0.5")) == 3  # 2,5 -> 3


@given(valor=st.integers(min_value=0, max_value=5_000_000), pct=st.integers(min_value=0, max_value=100))
def test_valor_fracao_nunca_excede_inteiro(valor, pct):
    assert 0 <= valor_fracao(valor, Decimal(pct) / 100) <= valor


@given(centavos_=st.integers(min_value=-(10**9), max_value=10**9))
def test_formatar_e_parse_sao_inversos(centavos_):
    texto = formatar_brl(centavos_)
    assert parse_brl(texto) == centavos_


# ---------------------------------------------------------------- rateio
@st.composite
def itens_com_desconto(draw):
    n = draw(st.integers(min_value=1, max_value=12))
    itens = [
        ItemCalc(
            qtd=draw(st.decimals(min_value=Decimal("0.5"), max_value=Decimal(5), places=2)),
            preco_unit=draw(st.integers(min_value=1, max_value=20_000)),
        )
        for _ in range(n)
    ]
    subtotal = sum(total_item(i) for i in itens)
    desconto = draw(st.integers(min_value=0, max_value=subtotal))
    return itens, desconto


@given(dados=itens_com_desconto())
def test_rateio_soma_exatamente_o_desconto(dados):
    itens, desconto = dados
    rateios = ratear_desconto(itens, desconto)
    assert len(rateios) == len(itens)
    assert sum(rateios) == desconto
    assert all(r >= 0 for r in rateios)


@given(dados=itens_com_desconto())
def test_rateio_nao_excede_valor_do_item(dados):
    itens, desconto = dados
    for item, rateio in zip(itens, ratear_desconto(itens, desconto), strict=True):
        assert 0 <= rateio <= total_item(item)


# ---------------------------------------------------------------- divisão / troco
@given(total=centavos, n=st.integers(min_value=1, max_value=50))
def test_dividir_igualmente_soma_exata_e_diferenca_de_um_centavo(total, n):
    partes = dividir_igualmente(total, n)
    assert sum(partes) == total
    assert max(partes) - min(partes) <= 1
    assert partes == sorted(partes, reverse=True)


@given(troco=st.integers(min_value=1, max_value=10_000_000), multiplo=st.sampled_from([0, 5, 10, 50, 100]))
def test_troco_redondo_sobe_ao_multiplo(troco, multiplo):
    final, ajuste = aplicar_troco_redondo(troco, multiplo)
    assert final >= troco
    assert ajuste == final - troco
    if multiplo:
        assert final % multiplo == 0
        assert ajuste < multiplo
    else:
        assert final == troco and ajuste == 0


@given(total=st.integers(min_value=1, max_value=1_000_000), extra=st.integers(min_value=1, max_value=1_000_000))
def test_troco_em_dinheiro_fecha_a_conta(total, extra):
    pagos = [Pagamento("dinheiro", total + extra)]
    res = validar(pagos, total)
    assert res.erros == []
    assert res.troco == extra
    assert res.restante == 0
    assert res.quitado


@given(total=st.integers(min_value=1, max_value=1_000_000), cartao=st.integers(min_value=1, max_value=2_000_000))
def test_troco_nunca_em_cartao(total, cartao):
    if cartao <= total:
        return  # sem excesso, não há troco a validar
    res = validar([Pagamento("credito", cartao)], total)
    assert res.troco == 0
    assert res.erros, "excesso em cartão deve gerar erro"


@pytest.mark.parametrize("bruto", ["19,90", "1.234,56", "R$ 5", "-3,10", "19.90"])
def test_parse_brl_aceita_formatos_comuns(bruto):
    assert isinstance(parse_brl(bruto), int)


def test_regressao_rateio_nao_fica_negativo():
    # Antes: 4 itens de R$ 0,01 com desconto de 2 centavos davam [1, 1, 1, -1]
    itens = [ItemCalc(qtd=Decimal("0.5"), preco_unit=1) for _ in range(4)]
    rateios = ratear_desconto(itens, 2)
    assert sum(rateios) == 2
    assert all(0 <= r <= total_item(i) for i, r in zip(itens, rateios, strict=True))
