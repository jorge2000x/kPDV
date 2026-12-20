"""Regras do desconto na venda (valores em centavos; percentual em Decimal)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from src.domain.dinheiro import aplicar_percentual, parse_brl

LIMITE_PERCENTUAL = Decimal(100)


def resolver_desconto(subtotal_centavos: int, modo: str, texto: str) -> tuple[int, Decimal]:
    """Converte a entrada do operador em ``(centavos, percentual)``.

    ``modo`` é ``"valor"`` (texto em R$) ou ``"percentual"`` (texto em %).
    Levanta ``ValueError`` com mensagem para o usuário quando a entrada é inválida.
    """
    if subtotal_centavos <= 0:
        raise ValueError("Não há subtotal para aplicar desconto")
    if modo == "valor":
        centavos = parse_brl(texto)
        if centavos <= 0:
            raise ValueError("Informe um desconto maior que zero")
        if centavos > subtotal_centavos:
            raise ValueError("Desconto maior que o subtotal")
        percentual = Decimal(centavos) * 100 / Decimal(subtotal_centavos)
        return centavos, percentual
    if modo == "percentual":
        try:
            percentual = Decimal(texto.strip().replace(",", "."))
        except InvalidOperation as exc:
            raise ValueError("Percentual inválido") from exc
        if percentual <= 0 or percentual > LIMITE_PERCENTUAL:
            raise ValueError("Percentual deve estar entre 0 e 100")
        return aplicar_percentual(subtotal_centavos, percentual), percentual
    raise ValueError("Modo de desconto desconhecido")


def exige_autorizacao(percentual: Decimal, limite_percentual: int) -> bool:
    """True quando o desconto passa do limite que pede supervisor."""
    return percentual > Decimal(limite_percentual)
