"""Contagem de cédulas e moedas do fechamento de caixa (valores em centavos)."""

from __future__ import annotations

from collections.abc import Sequence

# Denominações do real em centavos, da maior para a menor (cédulas e moedas).
CEDULAS_MOEDAS_CENTAVOS: tuple[int, ...] = (
    20000,
    10000,
    5000,
    2000,
    1000,
    500,
    200,
    100,
    50,
    25,
    10,
    5,
)


def total_contagem_centavos(quantidades: Sequence[int]) -> int:
    """Soma quantidade × denominação, na mesma ordem de ``CEDULAS_MOEDAS_CENTAVOS``.

    Levanta ``ValueError`` se a quantidade de posições não bater com as
    denominações ou se alguma quantidade for negativa ou não inteira.
    """
    if len(quantidades) != len(CEDULAS_MOEDAS_CENTAVOS):
        raise ValueError(f"Esperadas {len(CEDULAS_MOEDAS_CENTAVOS)} quantidades, recebidas {len(quantidades)}")
    total = 0
    for qtd, valor in zip(quantidades, CEDULAS_MOEDAS_CENTAVOS, strict=True):
        if isinstance(qtd, bool) or not isinstance(qtd, int):
            raise ValueError("Quantidade deve ser inteira")
        if qtd < 0:
            raise ValueError("Quantidade não pode ser negativa")
        total += qtd * valor
    return total
