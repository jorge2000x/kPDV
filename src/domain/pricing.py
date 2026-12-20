"""Pricing de venda (M2/V-2): pizza meio-a-meio e couvert por pessoa.

Só o que tem uso real no fluxo (carrinho meio-a-meio e acréscimo de couvert
no pedido). Divisão de conta vive em ``salao``/``pagamento`` e frações são
``multiplicar_centavos`` direto — sem wrappers especulativos aqui.
Tudo em centavos (``int``) — nunca float.
"""

from __future__ import annotations

from decimal import Decimal

from src.domain.dinheiro import multiplicar_centavos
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


def couvert_por_pessoa(valor_por_pessoa_centavos: int, pessoas: int) -> int:
    """Couvert: valor fixo por pessoa × número de pessoas da mesa/comanda."""
    if valor_por_pessoa_centavos < 0:
        raise ValidationError("couvert não pode ser negativo")
    if pessoas < 1:
        raise ValidationError("número de pessoas deve ser >= 1")
    return valor_por_pessoa_centavos * pessoas
