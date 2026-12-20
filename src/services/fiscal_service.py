"""Abstração do motor fiscal (ACBrLibNFe ou PyNFe). Plano: docs/plans/08-motor-fiscal-nfce.md.

Todo o resto do app depende só de ``MotorFiscal``; trocar de motor (ou atualizar o .so do
ACBrLib) não deve tocar UI, models ou controllers.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class StatusNota(StrEnum):
    PENDENTE = "pendente"
    AUTORIZADA = "autorizada"
    CONTINGENCIA = "contingencia"
    REJEITADA = "rejeitada"
    CANCELADA = "cancelada"
    INUTILIZADA = "inutilizada"


@dataclass(frozen=True)
class ResultadoFiscal:
    status: StatusNota
    chave_acesso: str | None = None
    protocolo: str | None = None
    codigo_status_sefaz: str | None = None  # cStat
    motivo_sefaz: str | None = None  # xMotivo
    url_qrcode: str | None = None
    xml: str | None = None  # XML autorizado (ou de contingência)
    erro_de_rede: bool = False  # True => candidato a contingência off-line


class MotorFiscal(Protocol):
    """Contrato que ACBrLib e PyNFe precisam cumprir. Métodos bloqueantes: chame em QRunnable."""

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        """Gera, assina e transmite (ou, em contingência, só gera/assina) a NFC-e."""
        ...

    def emitir_nfe55(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        """Gera, assina e transmite a NF-e modelo 55 (cliente PJ/PF)."""
        ...

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        """Reenvia à SEFAZ uma nota emitida em contingência (tpEmis=9)."""
        ...

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal: ...

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int, justificativa: str) -> ResultadoFiscal: ...

    def status_servico(self) -> ResultadoFiscal:
        """Consulta o status do webservice (usado pelo indicador da tela principal)."""
        ...

    def consultar(self, chave_acesso: str) -> ResultadoFiscal:
        """Consulta o status de uma NFC-e pela chave de acesso (usado na reconciliação)."""
        ...
