"""Pricing de venda (M2/V-2): frações, pizza meio-a-meio, acréscimos e divisão.

Tudo em centavos (``int``) via ``dinheiro`` (Decimal + ROUND_HALF_UP) — nunca float.
A taxa de serviço aqui recebe a *base* já decidida pelo chamador: no fluxo
atual do projeto a base é (subtotal − desconto do pedido), como em
``totais.calcular``; esta função só aplica o percentual sobre a base dada.
"""

from __future__ import annotations

from decimal import Decimal

from src.domain.dinheiro import aplicar_percentual, multiplicar_centavos
from src.domain.erros import ValidationError


def valor_fracao(preco_centavos: int, fracao: Decimal | float | str) -> int:
    """Valor de uma fração do item (½, ¼, 0,350 kg…) arredondado ao centavo."""
    if preco_centavos < 0:
        raise ValidationError("preço não pode ser negativo")
    return multiplicar_centavos(preco_centavos, fracao)


def preco_meio_a_meio(preco_metade_a: int, preco_metade_b: int) -> int:
    """Pizza meio a meio: cobra o maior valor entre as metades (regra V-2)."""
    if preco_metade_a < 0 or preco_metade_b < 0:
        raise ValidationError("preços das metades não podem ser negativos")
    return max(preco_metade_a, preco_metade_b)


def taxa_servico(base_centavos: int, percentual: Decimal | float | str) -> int:
    """Taxa de serviço (ex.: 10%) sobre a base informada pelo chamador."""
    if base_centavos < 0:
        raise ValidationError("base da taxa de serviço não pode ser negativa")
    return aplicar_percentual(base_centavos, percentual)


def couvert_por_pessoa(valor_por_pessoa_centavos: int, pessoas: int) -> int:
    """Couvert: valor fixo por pessoa × número de pessoas da mesa/comanda."""
    if valor_por_pessoa_centavos < 0:
        raise ValidationError("couvert não pode ser negativo")
    if pessoas < 1:
        raise ValidationError("número de pessoas deve ser >= 1")
    return valor_por_pessoa_centavos * pessoas


def dividir_por_valor(saldo_centavos: int, valor_parcial_centavos: int) -> tuple[int, int]:
    """Divisão por valor (F-023): retorna ``(pago, restante)`` de uma parcela.

    Os itens não são repartidos — só o pagamento é quebrado; valor acima do
    saldo é limitado ao saldo (o troco é calculado sobre o pago a mais).
    """
    if saldo_centavos < 0 or valor_parcial_centavos <= 0:
        raise ValidationError("saldo/parcela inválidos para divisão por valor")
    pago = min(valor_parcial_centavos, saldo_centavos)
    return pago, saldo_centavos - pago


def dividir_por_pessoa(total_centavos: int, pessoas: int) -> list[int]:
    """Igualitária com resto de centavos nas primeiras parcelas (ver ``salao``)."""
    from src.domain.salao import calcular_divisao_igual

    return calcular_divisao_igual(total_centavos, pessoas)
