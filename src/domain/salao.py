"""Regras de domínio para salão e cozinha — Fase 1.

Funções puras para divisão de conta, validação de transferência e cálculo de itens.
"""

from __future__ import annotations

from decimal import Decimal

from src.domain.erros import ValidationError
from src.domain.totais import ItemCalc


def calcular_divisao_igual(total_centavos: int, pessoas: int) -> list[int]:
    """Divide o total igualmente entre N pessoas com aritmética inteira.

    Retorna lista de valores em centavos. A soma é sempre igual ao total.
    Ex.: 10000 / 3 = [3334, 3333, 3333]
    """
    if pessoas < 2:
        raise ValidationError("Número de pessoas deve ser >= 2")
    if total_centavos <= 0:
        raise ValidationError("Total deve ser maior que zero")
    base, resto = divmod(total_centavos, pessoas)
    return [base + (1 if i < resto else 0) for i in range(pessoas)]


def calcular_divisao_por_itens(
    itens: list[ItemCalc],
    ids_selecionados: set[int],
    desconto_pct: float = 0.0,
    taxa_servico_pct: float = 0.0,
) -> int:
    """Calcula o total dos itens selecionados com desconto e taxa proporcional.

    `ids_selecionados`: índices dos itens a incluir (0-based).
    Retorna o total em centavos.
    """
    if not ids_selecionados:
        raise ValidationError("Nenhum item selecionado")
    subtotal = 0
    for idx, item in enumerate(itens):
        if idx not in ids_selecionados:
            continue
        item_total = int(item.qtd * item.preco_unit)
        item_total -= item.desconto
        item_total += sum(item.adicionais)
        subtotal += item_total
    if subtotal <= 0:
        raise ValidationError("Total dos itens selecionados é zero ou negativo")
    # Aplica desconto proporcional
    if desconto_pct > 0:
        subtotal -= int(subtotal * desconto_pct / 100)
    # Aplica taxa de serviço proporcional
    if taxa_servico_pct > 0:
        subtotal += int(subtotal * taxa_servico_pct / 100)
    return subtotal


def validar_transferencia(status_origem: str, status_destino_mesa: str | None) -> None:
    """Valida se uma transferência de mesa é permitida.

    - Origem deve estar 'aberto'
    - Se destino está 'livre', é transferência simples
    - Se destino está 'ocupada', deve ser junção (validado separately)
    """
    if status_origem != "aberto":
        raise ValidationError(f"Pedido de origem está '{status_origem}', apenas pedidos abertos podem ser transferidos")
    if status_destino_mesa == "fechamento":
        raise ValidationError("Mesa de destino está em fechamento")


def calcular_valor_por_pessoa(total_centavos: int, pessoas: int) -> int:
    """Calcula o valor por pessoa para pré-conta."""
    if pessoas <= 0:
        raise ValidationError("Número de pessoas deve ser > 0")
    return total_centavos // pessoas
