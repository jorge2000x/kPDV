"""Implementações do contrato ``MotorFiscal`` (uma por biblioteca fiscal)."""

from __future__ import annotations

from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota


class MotorIndisponivel(MotorFiscal):
    """Motor fiscal quando a ACBrLib não está disponível.

    Fase 1, passo 6: sem a .so, o fechamento fiscal é bloqueado com banner
    "Fiscal indisponível". Nenhuma nota CONT-n é criada e nenhum DANFE
    é impresso. Contingência só existe com o motor carregado e erro de
    rede real.
    """

    def __init__(self, motivo: str = "ACBrLib não encontrada — instale a biblioteca fiscal"):
        self._motivo = motivo

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )

    def emitir_nfe55(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        return self.emitir(payload, contingencia=contingencia)

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int, justificativa: str) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )

    def status_servico(self) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )

    def consultar(self, chave_acesso: str) -> ResultadoFiscal:
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz=f"Fiscal indisponível: {self._motivo}",
            erro_de_rede=False,
        )
