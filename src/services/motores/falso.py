"""Motor fiscal simulado para testes (fase 3, passo 7).

MotorFalso devolve autorizada, rejeitada ou erro de rede sob controle
do teste, exercitando emissão, contingência, reconciliação e cancelamento
sem tocar na SEFAZ.
"""

from __future__ import annotations

from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota


class MotorFalso(MotorFiscal):
    """Motor fiscal simulado com controle total pelo teste.

    Uso:
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"  # ou "rejeitada", "erro_rede"
        resultado = motor.emitir(payload)
    """

    def __init__(self):
        self.proximo_resultado: str = "autorizada"
        self.chamadas: list[str] = []
        self._contador_numero = 1

    def _registrar(self, metodo: str):
        self.chamadas.append(metodo)

    def _proxima_chave(self) -> str:
        """Gera chave de acesso única (44 dígitos)."""
        self._contador_numero += 1
        return str(self._contador_numero).zfill(44)

    def emitir_nfe55(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        self._registrar("emitir_nfe55")
        return self.emitir(payload, contingencia=contingencia)

    def emitir(self, payload: dict, *, contingencia: bool = False) -> ResultadoFiscal:
        self._registrar("emitir")
        if self.proximo_resultado == "autorizada":
            return ResultadoFiscal(
                status=StatusNota.AUTORIZADA,
                chave_acesso=self._proxima_chave(),
                protocolo=f"141{self._contador_numero:012d}",
                codigo_status_sefaz="100",
                motivo_sefaz="Autorizado o uso da NF-e",
                xml="<NFe>...</NFe>",
                url_qrcode="https://sefaz.pb.gov.br/consultar",
            )
        if self.proximo_resultado == "rejeitada":
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz="999",
                motivo_sefaz="Rejeição simulada",
            )
        if self.proximo_resultado == "erro_rede":
            return ResultadoFiscal(
                status=StatusNota.CONTINGENCIA,
                motivo_sefaz="Falha de comunicação simulada",
                erro_de_rede=True,
                xml="<NFe>...</NFe>",
            )
        if self.proximo_resultado == "contingencia":
            return ResultadoFiscal(
                status=StatusNota.CONTINGENCIA,
                chave_acesso=f"CONT-{self._contador_numero}",
                motivo_sefaz="Contingência simulada",
                erro_de_rede=True,
                xml="<NFe>...</NFe>",
            )
        return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz="Resultado desconhecido")

    def transmitir_contingencia(self, xml: str) -> ResultadoFiscal:
        self._registrar("transmitir_contingencia")
        if self.proximo_resultado == "autorizada":
            return ResultadoFiscal(
                status=StatusNota.AUTORIZADA,
                chave_acesso=self._proxima_chave(),
                protocolo="141000000000001",
                codigo_status_sefaz="100",
                motivo_sefaz="Autorizado o uso da NF-e",
                xml=xml,
            )
        if self.proximo_resultado == "duplicada":
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                codigo_status_sefaz="204",
                motivo_sefaz="Duplicidade simulada",
            )
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz="Falha no reenvio simulada",
            erro_de_rede=True,
        )

    def cancelar(self, chave_acesso: str, protocolo: str, justificativa: str) -> ResultadoFiscal:
        self._registrar("cancelar")
        if self.proximo_resultado == "autorizada":
            return ResultadoFiscal(
                status=StatusNota.CANCELADA,
                codigo_status_sefaz="135",
                motivo_sefaz="Cancelamento autorizado",
            )
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz="Falha no cancelamento simulada",
        )

    def inutilizar(self, serie: int, numero_inicial: int, numero_final: int, justificativa: str) -> ResultadoFiscal:
        self._registrar("inutilizar")
        if self.proximo_resultado == "autorizada":
            return ResultadoFiscal(
                status=StatusNota.INUTILIZADA,
                codigo_status_sefaz="102",
                motivo_sefaz="Inutilização autorizada",
            )
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz="Falha na inutilização simulada",
        )

    def status_servico(self) -> ResultadoFiscal:
        self._registrar("status_servico")
        if self.proximo_resultado == "erro_rede":
            return ResultadoFiscal(
                status=StatusNota.REJEITADA,
                motivo_sefaz="SEFAZ offline simulada",
                erro_de_rede=True,
            )
        return ResultadoFiscal(
            status=StatusNota.AUTORIZADA,
            codigo_status_sefaz="107",
            motivo_sefaz="Serviço em operação",
        )

    def consultar(self, chave_acesso: str) -> ResultadoFiscal:
        self._registrar("consultar")
        if self.proximo_resultado == "autorizada":
            return ResultadoFiscal(
                status=StatusNota.AUTORIZADA,
                chave_acesso=chave_acesso,
                protocolo="141000000000001",
                codigo_status_sefaz="100",
                motivo_sefaz="Autorizado o uso da NF-e",
            )
        return ResultadoFiscal(
            status=StatusNota.REJEITADA,
            motivo_sefaz="Nota não encontrada simulada",
        )
