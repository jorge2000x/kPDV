"""Alíquotas de tributos informadas no cadastro de produto (ICMS, PIS, COFINS, IBS, CBS)."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation


def parse_aliquota(texto: str) -> Decimal:
    """Alíquota em percentual ('18', '18,5', '' = 0). Lança ValueError se não for número ou estiver fora de 0..100."""
    limpo = (texto or "").strip().replace(",", ".")
    if not limpo:
        return Decimal(0)
    try:
        valor = Decimal(limpo)
    except InvalidOperation:
        raise ValueError(f"alíquota inválida: {texto!r}") from None
    if not valor.is_finite() or valor < 0 or valor > 100:
        raise ValueError(f"alíquota deve estar entre 0 e 100: {texto!r}")
    return valor


def aliquota_valida(texto: str) -> bool:
    try:
        parse_aliquota(texto)
    except ValueError:
        return False
    return True
