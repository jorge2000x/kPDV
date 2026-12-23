"""Quantidades e fatores de estoque digitados pelo operador (número finito, sem NaN/inf).

Usa Decimal (o domínio não usa float). A conversão para float fica na fronteira do controller.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from src.domain.erros import ValidationError


def _para_decimal(valor, campo: str) -> Decimal:
    texto = valor.replace(",", ".").strip() if isinstance(valor, str) else valor
    if texto in ("", None):
        return Decimal(0)
    try:
        numero = Decimal(str(texto))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError(f"{campo}: valor numérico inválido") from None
    if not numero.is_finite():
        raise ValidationError(f"{campo}: valor numérico inválido")
    return numero


def quantidade_nao_negativa(valor, campo: str) -> Decimal:
    """Quantidade (ex.: estoque, ficha técnica): número finito >= 0. Vazio = 0."""
    numero = _para_decimal(valor, campo)
    if numero < 0:
        raise ValidationError(f"{campo} não pode ser negativo")
    return numero


def fator_conversao(valor, campo: str = "Fator de conversão") -> Decimal:
    """Fator entre unidade do fornecedor e do insumo: número finito > 0."""
    numero = _para_decimal(valor, campo)
    if numero <= 0:
        raise ValidationError(f"{campo} deve ser maior que zero")
    return numero
