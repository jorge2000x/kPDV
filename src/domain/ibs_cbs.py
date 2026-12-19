"""Reforma Tributária — IBS/CBS (NT 2025.002). Plano 10.

Funções puras para validar presença/formato dos campos IBS/CBS e montar
o grupo do item. NÃO inventa alíquotas — valores vêm do contador/NT;
o sistema só transporta e valida.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal


@dataclass(frozen=True)
class GrupoIbsCbs:
    cst_ibs_cbs: str
    c_class_trib: str
    aliquota_ibs: Decimal
    aliquota_cbs: Decimal
    base_calculo: Decimal  # em reais
    valor_ibs: Decimal     # em reais
    valor_cbs: Decimal     # em reais


def validar_classificacao(item: dict, obrigatorio: bool) -> list[str]:
    """Valida se o item tem classificação IBS/CBS completa.

    Retorna lista de erros (vazia = válido).
    Se obrigatorio=False, campos podem estar ausentes.
    """
    erros: list[str] = []
    cst = item.get("cst_ibs_cbs")
    cclass = item.get("c_class_trib")
    if obrigatorio:
        if not cst:
            erros.append(f"produto '{item.get('nome', '?')}': cst_ibs_cbs obrigatório")
        if not cclass:
            erros.append(f"produto '{item.get('nome', '?')}': c_class_trib obrigatório")
    if cst and not (isinstance(cst, str) and len(cst) == 3 and cst.isdigit()):
        erros.append(f"cst_ibs_cbs inválido: {cst!r} (3 dígitos)")
    if cclass and not (isinstance(cclass, str) and len(cclass) == 6 and cclass.isdigit()):
        erros.append(f"c_class_trib inválido: {cclass!r} (6 dígitos)")
    return erros


def montar_grupo(item: dict) -> GrupoIbsCbs | None:
    """Monta o grupo IBS/CBS do item, ou None se não cadastrado.

    `item` deve ter: cst_ibs_cbs, c_class_trib, aliquota_ibs, aliquota_cbs,
    e valor_base_centavos (base de cálculo em centavos).
    """
    cst = item.get("cst_ibs_cbs")
    c_class_trib = item.get("c_class_trib")
    if not cst or not c_class_trib:
        return None
    base_centavos = item.get("valor_base_centavos", 0)
    base = Decimal(base_centavos) / Decimal(100)
    ali_ibs = Decimal(str(item.get("aliquota_ibs") or 0))
    ali_cbs = Decimal(str(item.get("aliquota_cbs") or 0))
    v_ibs = (base * ali_ibs / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    v_cbs = (base * ali_cbs / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return GrupoIbsCbs(
        cst_ibs_cbs=cst,
        c_class_trib=c_class_trib,
        aliquota_ibs=ali_ibs,
        aliquota_cbs=ali_cbs,
        base_calculo=base,
        valor_ibs=v_ibs,
        valor_cbs=v_cbs,
    )


def validar_lote_itens(itens: list[dict], obrigatorio: bool) -> list[str]:
    """Valida todos os itens de uma nota. Retorna erros konsolidados."""
    erros: list[str] = []
    for item in itens:
        erros.extend(validar_classificacao(item, obrigatorio))
    return erros
