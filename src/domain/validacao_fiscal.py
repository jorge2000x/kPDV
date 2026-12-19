"""Validações fiscais puras (NCM, CFOP, CSOSN/CST, GTIN)."""

from __future__ import annotations

import re

from src.domain.erros import ValidationError


def validar_ncm(valor: str) -> str:
    """NCM deve ter 8 dígitos numéricos."""
    digits = re.sub(r"\D", "", valor or "")
    if len(digits) != 8:
        raise ValidationError(f"NCM inválido: {valor!r} (esperados 8 dígitos)")
    return digits


def validar_cfop(valor: str, uf_origem: str = "PB", uf_destino: str = "PB") -> str:
    """CFOP deve ter 4 dígitos. Para NFC-e interna, deve iniciar com 5."""
    digits = re.sub(r"\D", "", valor or "")
    if len(digits) != 4:
        raise ValidationError(f"CFOP inválido: {valor!r} (esperados 4 dígitos)")
    if uf_origem == uf_destino and not digits.startswith("5"):
        raise ValidationError(
            f"CFOP {digits} inválido para venda interna (deve iniciar com 5)"
        )
    return digits


def validar_csosn_cst(valor: str, crt: int) -> str:
    """CRT 1/2 (Simples) → CSOSN de 3 dígitos; CRT 3 (Normal) → CST de 2 dígitos."""
    digits = re.sub(r"\D", "", valor or "")
    if crt in (1, 2):
        if len(digits) != 3:
            raise ValidationError(
                f"CSOSN inválido para CRT {crt}: {valor!r} (esperados 3 dígitos, ex.: 102)"
            )
    elif crt == 3:
        if len(digits) != 2:
            raise ValidationError(
                f"CST inválido para CRT 3: {valor!r} (esperados 2 dígitos, ex.: 00)"
            )
    else:
        raise ValidationError(f"CRT inválido: {crt}")
    return digits


def sugerir_tributacao(crt: int) -> str:
    """CSOSN/CST sugerido pelo regime do emitente (F-1).

    Simples Nacional (CRT 1/2) com tributação pelo ICMS: ``102``.
    Lucro presumido/real (CRT 3): CST ``00`` (tributado integralmente).
    """
    if crt in (1, 2):
        return "102"
    if crt == 3:
        return "00"
    raise ValidationError(f"CRT inválido: {crt}")


def validar_gtin(valor: str) -> str:
    """GTIN: 'SEM GTIN' ou 8/12/13/14 dígitos com dígito verificador (módulo 10)."""
    v = (valor or "").strip().upper()
    if v in ("SEM GTIN", "SEMGTIN", ""):
        return "SEM GTIN"
    digits = re.sub(r"\D", "", v)
    if len(digits) not in (8, 12, 13, 14):
        raise ValidationError(f"GTIN inválido: {valor!r} (8, 12, 13 ou 14 dígitos)")
    if not _dv_mod10_ok(digits):
        raise ValidationError(f"GTIN {digits} com dígito verificador inválido")
    return digits


def _dv_mod10_ok(digits: str) -> bool:
    """Valida dígito verificador módulo 10 (padrão GTIN/EAN/UPC)."""
    nums = [int(d) for d in digits]
    dv = nums[-1]
    body = nums[:-1]
    # Multiplicadores: da direita para a esquerda, 3,1,3,1,...
    total = sum(n * (3 if i % 2 == 0 else 1) for i, n in enumerate(reversed(body)))
    calc_dv = (10 - (total % 10)) % 10
    return calc_dv == dv


def validar_cest(valor: str | None) -> str | None:
    """CEST: 7 dígitos (com ou sem hífen) ou None."""
    if valor is None or not valor.strip():
        return None
    digits = re.sub(r"\D", "", valor)
    if len(digits) != 7:
        raise ValidationError(f"CEST inválido: {valor!r} (esperados 7 dígitos)")
    return digits
