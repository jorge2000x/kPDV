"""Regras puras de contingência, cancelamento e inutilização de NFC-e. Plano 09."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from src.domain.erros import RegraDeNegocioError, ValidationError


# ---------- Validação de justificativa ----------

def validar_justificativa(texto: str, min_len: int = 15, max_len: int = 255) -> str:
    """Justificativa de cancelamento/inutilização: 15–255 caracteres."""
    t = (texto or "").strip()
    if len(t) < min_len:
        raise ValidationError(f"justificativa deve ter pelo menos {min_len} caracteres")
    if len(t) > max_len:
        raise ValidationError(f"justificativa deve ter no máximo {max_len} caracteres")
    return t


# ---------- Cancelamento ----------

@dataclass(frozen=True)
class NotaCancelamentoInfo:
    status: str
    autorizada_em: datetime | None  # data/hora de autorização (da SEFAZ, não emitida_em)
    papel: str


def pode_cancelar(nota: NotaCancelamentoInfo, agora: datetime,
                  janela_min: int = 30) -> tuple[bool, str]:
    """Verifica se a NFC-e pode ser cancelada.

    Retorna (pode, motivo). Regras:
    - status deve ser 'autorizada'
    - dentro da janela de cancelamento (padrão 30 min da autorização SEFAZ)
    - papel admin/caixa
    """
    if nota.status != "autorizada":
        return False, f"nota está '{nota.status}', apenas notas autorizadas podem ser canceladas"
    if nota.papel not in ("admin", "caixa"):
        return False, "apenas admin ou caixa podem cancelar notas"
    if nota.autorizada_em is None:
        return False, "data de autorização não registrada"
    limite = nota.autorizada_em + timedelta(minutes=janela_min)
    if agora > limite:
        return False, (
            f"fora da janela de cancelamento ({janela_min} min). "
            f"Autorizada em {nota.autorizada_em}, limite {limite}. "
            "Orientado contatar o contador/SEFAZ."
        )
    return True, "ok"


# ---------- Detecção de buracos de numeração ----------

def detectar_buracos(numeros_usados: list[int], serie: int, ambiente: int) -> list[tuple[int, int]]:
    """Detecta faixas de números ausentes entre o menor e o maior usado.

    Retorna lista de (inicial, final) de buracos.
    Ex.: usados = [1, 2, 5, 6] → buracos = [(3, 4)]
    """
    if not numeros_usados:
        return []
    ordenados = sorted(set(numeros_usados))
    buracos: list[tuple[int, int]] = []
    for i in range(len(ordenados) - 1):
        atual, proximo = ordenados[i], ordenados[i + 1]
        if proximo - atual > 1:
            buracos.append((atual + 1, proximo - 1))
    return buracos


# ---------- Contingência ----------

def entrada_contingencia(justificativa: str | None = None) -> dict:
    """Dados para gerar XML em contingência (tpEmis=9)."""
    just = justificativa or "Falha de comunicação com a SEFAZ"
    just = validar_justificativa(just, min_len=15, max_len=256)
    return {
        "tpEmis": 9,
        "dhCont": datetime.now().isoformat(),
        "xJust": just,
    }


def prazo_contingencia_vencendo(emitida_em: datetime, agora: datetime,
                                 prazo_horas: int = 24, alerta_horas: int = 4) -> str | None:
    """Retorna nível de alerta para nota em contingência:
    None = ok, 'alerta' = menos de alerta_horas, 'vencido' = prazo expirado."""
    limite = emitida_em + timedelta(hours=prazo_horas)
    if agora >= limite:
        return "vencido"
    if limite - agora <= timedelta(hours=alerta_horas):
        return "alerta"
    return None
