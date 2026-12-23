"""Cálculo de totais de pedido — funções puras, sem Qt, tudo em centavos (int)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from src.domain.dinheiro import aplicar_percentual, multiplicar_centavos
from src.domain.erros import RegraDeNegocioError


@dataclass(frozen=True)
class ItemCalc:
    """Item para cálculo. `adicionais` são preços unitários em centavos."""

    qtd: Decimal
    preco_unit: int
    desconto: int = 0
    adicionais: tuple[int, ...] = ()


@dataclass(frozen=True)
class Totais:
    subtotal: int
    desconto: int
    taxa_servico: int
    total: int


def total_item(item: ItemCalc) -> int:
    """(preço unit + adicionais) × qtd − desconto do item. Nunca negativo."""
    unit = item.preco_unit + sum(item.adicionais)
    bruto = multiplicar_centavos(unit, item.qtd)
    return max(0, bruto - item.desconto)


def calcular(
    itens: list[ItemCalc], desconto_total: int = 0, taxa_servico_pct: Decimal | float | str | None = None
) -> Totais:
    """Ordem: subtotal = Σ total_item → − desconto_total → taxa sobre (subtotal − desconto) → total."""
    subtotal = sum(total_item(i) for i in itens)
    if desconto_total < 0:
        raise RegraDeNegocioError("desconto não pode ser negativo")
    if desconto_total > subtotal:
        raise RegraDeNegocioError(f"desconto ({desconto_total}) maior que o subtotal ({subtotal})")
    base = subtotal - desconto_total
    taxa = aplicar_percentual(base, taxa_servico_pct) if taxa_servico_pct else 0
    total = base + taxa
    if total < 0:
        raise RegraDeNegocioError("total não pode ser negativo")
    return Totais(subtotal=subtotal, desconto=desconto_total, taxa_servico=taxa, total=total)


def ratear_desconto(itens: list[ItemCalc], desconto_total: int) -> list[int]:
    """Rateia o desconto proporcionalmente ao valor de cada item, em centavos exatos.

    Método dos maiores restos, em inteiros (sem float/Decimal): cada item recebe o
    piso da sua parte exata e as sobras de centavos vão para os itens de maior
    resto (desempate pelo índice). Garante, para qualquer entrada:
    - a soma dos rateios é EXATAMENTE ``desconto_total`` (a NFC-e leva ``vDesc`` por item);
    - nenhum rateio é negativo;
    - nenhum rateio passa do valor do próprio item.

    Substitui a versão anterior, que jogava o resto no último item e podia deixá-lo negativo.
    """
    if desconto_total == 0:
        return [0] * len(itens)
    valores = [total_item(i) for i in itens]
    subtotal = sum(valores)
    if desconto_total > subtotal:
        raise RegraDeNegocioError("desconto maior que o subtotal")
    if subtotal == 0:
        return [0] * len(itens)
    partes = [desconto_total * v for v in valores]
    base = [p // subtotal for p in partes]
    restos = [p % subtotal for p in partes]
    sobra = desconto_total - sum(base)
    # sobra < quantidade de restos > 0, então cada item escolhido tem base < exato <= valor
    for i in sorted(range(len(itens)), key=lambda k: (-restos[k], k))[:sobra]:
        base[i] += 1
    return base
