"""Aritmética monetária em centavos (``int``), com arredondamento comercial (meio para cima)."""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_UM = Decimal(1)


def _para_decimal(valor: Decimal | float | str) -> Decimal:
    # str(float) evita artefatos binários: Decimal(0.1) != Decimal("0.1")
    return valor if isinstance(valor, Decimal) else Decimal(str(valor))


def _arredondar(valor: Decimal) -> int:
    return int(valor.quantize(_UM, rounding=ROUND_HALF_UP))


def multiplicar_centavos(preco_centavos: int, quantidade: Decimal | float | str) -> int:
    """Total de um item: ``preço × quantidade`` arredondado ao centavo (ex.: 0,350 kg)."""
    return _arredondar(Decimal(preco_centavos) * _para_decimal(quantidade))


def aplicar_percentual(valor_centavos: int, percentual: Decimal | float | str) -> int:
    """``valor × percentual%`` arredondado ao centavo (ex.: taxa de serviço de 10%)."""
    return _arredondar(Decimal(valor_centavos) * _para_decimal(percentual) / Decimal(100))


def parse_brl(texto: str) -> int:
    """Converte entrada do usuário ('19,90', '1.234,56', 'R$ 5') em centavos.

    Com vírgula, o ponto é separador de milhar (formato BR). Sem vírgula,
    grupos de milhar exatos ('1.234') também são milhar; qualquer outro
    ponto é separador decimal ('19.90' -> R$ 19,90, não R$ 1.990,00).
    """
    limpo = texto.replace("R$", "").replace(" ", "").strip()
    if not limpo:
        raise ValueError("valor vazio")
    sinal = "-" if limpo.startswith("-") else ""
    corpo = limpo.lstrip("+-")
    if "," in corpo:
        limpo = sinal + corpo.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", corpo):
        limpo = sinal + corpo.replace(".", "")
    else:
        limpo = sinal + corpo
    try:
        return _arredondar(Decimal(limpo) * 100)
    except InvalidOperation as exc:
        raise ValueError(f"valor inválido: {texto!r}") from exc


def formatar_brl(centavos: int) -> str:
    """1990 -> 'R$ 19,90'; 123456 -> 'R$ 1.234,56'."""
    sinal = "-" if centavos < 0 else ""
    reais, cent = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{cent:02d}"


def parse_taxa_entrega(texto: str) -> int:
    """Taxa de entrega digitada em centavos. Vazio = sem taxa; negativa ou inválida lança ValueError."""
    if not (texto or "").strip():
        return 0
    valor = parse_brl(texto)
    if valor < 0:
        raise ValueError("Taxa de entrega não pode ser negativa.")
    return valor
