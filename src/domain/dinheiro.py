"""Aritmética monetária em centavos (``int``), com arredondamento comercial (meio para cima)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

_UM = Decimal(1)


def _para_decimal(valor: Decimal | int | float | str) -> Decimal:
    # str(float) evita artefatos binários: Decimal(0.1) != Decimal("0.1")
    return valor if isinstance(valor, Decimal) else Decimal(str(valor))


def _arredondar(valor: Decimal) -> int:
    return int(valor.quantize(_UM, rounding=ROUND_HALF_UP))


def multiplicar_centavos(preco_centavos: int, quantidade: Decimal | int | float | str) -> int:
    """Total de um item: ``preço × quantidade`` arredondado ao centavo (ex.: 0,350 kg)."""
    return _arredondar(Decimal(preco_centavos) * _para_decimal(quantidade))


def aplicar_percentual(valor_centavos: int, percentual: Decimal | int | float | str) -> int:
    """``valor × percentual%`` arredondado ao centavo (ex.: taxa de serviço de 10%)."""
    return _arredondar(Decimal(valor_centavos) * _para_decimal(percentual) / Decimal(100))


def parse_brl(texto: str) -> int:
    """Converte entrada do usuário ('19,90', '1.234,56', 'R$ 5') em centavos."""
    limpo = texto.replace("R$", "").replace(" ", "").strip()
    if not limpo:
        raise ValueError("valor vazio")
    limpo = limpo.replace(".", "").replace(",", ".")
    try:
        return _arredondar(Decimal(limpo) * 100)
    except InvalidOperation as exc:
        raise ValueError(f"valor inválido: {texto!r}") from exc


def formatar_brl(centavos: int) -> str:
    """1990 -> 'R$ 19,90'; 123456 -> 'R$ 1.234,56'."""
    sinal = "-" if centavos < 0 else ""
    reais, cent = divmod(abs(centavos), 100)
    return f"{sinal}R$ {reais:,}".replace(",", ".") + f",{cent:02d}"
