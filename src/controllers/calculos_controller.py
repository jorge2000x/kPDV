"""CalculosController — cálculos de tela para a QML (dinheiro, desconto, troco, CPF).

A QML só pede os números e mostra o resultado; as regras ficam em ``src/domain``.
"""

from __future__ import annotations

import json
import sqlite3

from PySide6.QtCore import Slot
from PySide6.QtQml import QmlElement

from src.db.repos import parametros as parametros_repo
from src.domain import aliquota as aliquota_dominio
from src.domain import desconto as desconto_dominio
from src.domain import seguranca as seg
from src.domain.dinheiro import formatar_brl, parse_brl
from src.domain.pagamento import calcular_troco
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1

LIMITE_CPF_PADRAO_CENTAVOS = 50000  # R$ 500,00
LIMITE_DESCONTO_PADRAO_PCT = 10


@QmlElement
class CalculosController(BaseViewModel):
    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn

    @Slot(str, result=bool)
    def aliquotaValida(self, texto: str) -> bool:
        """Alíquota digitada (percentual 0..100; vazio = 0) é aceita?"""
        return aliquota_dominio.aliquota_valida(texto)

    @Slot(str, result=int)
    def parseDinheiro(self, texto: str) -> int:
        """Texto digitado (ex.: '1.234,56') em centavos; 0 se inválido."""
        try:
            return parse_brl(texto)
        except ValueError:
            return 0

    @Slot(int, result=str)
    def formatarBRL(self, centavos: int) -> str:
        return formatar_brl(int(centavos or 0))

    @Slot(int, str, str, result="QVariantMap")
    def validarDesconto(self, subtotal_centavos: int, modo: str, texto: str) -> dict:
        """Resultado da entrada de desconto, pronto para a prévia e o botão OK."""
        limite = self._limite_desconto_pct()
        try:
            centavos, pct = desconto_dominio.resolver_desconto(int(subtotal_centavos), modo, texto)
        except ValueError as exc:
            return {
                "ok": False,
                "erro": str(exc),
                "centavos": 0,
                "percentual": 0.0,
                "novoTotal": int(subtotal_centavos),
                "exigeSupervisor": False,
            }
        return {
            "ok": True,
            "erro": "",
            "centavos": centavos,
            "percentual": float(pct),
            "novoTotal": int(subtotal_centavos) - centavos,
            "exigeSupervisor": desconto_dominio.exige_autorizacao(pct, limite),
        }

    @Slot(result=int)
    def limiteDescontoGrandePercentual(self) -> int:
        return self._limite_desconto_pct()

    @Slot(result=int)
    def limiteCpfCentavos(self) -> int:
        if self._conn is None:
            return LIMITE_CPF_PADRAO_CENTAVOS
        return parametros_repo.obter_int(self._conn, "limite_cpf_obrigatorio_centavos", LIMITE_CPF_PADRAO_CENTAVOS)

    @Slot(str, result=bool)
    def documentoValido(self, texto: str) -> bool:
        """True se for um CPF ou CNPJ com dígitos verificadores corretos."""
        digitos = "".join(c for c in texto if c.isdigit())
        if len(digitos) == 11:
            return seg.validar_cpf(digitos)
        if len(digitos) == 14:
            return seg.validar_cnpj(digitos)
        return False

    @Slot(int, str, result=int)
    def calcularTroco(self, total_centavos: int, pagamentos_json: str) -> int:
        """Troco da venda; ``pagamentos_json`` é uma lista de ``{forma, valor}`` em centavos."""
        try:
            itens = json.loads(pagamentos_json or "[]")
            pagamentos = [(str(p["forma"]), int(p["valor"])) for p in itens]
        except (ValueError, TypeError, KeyError):
            return 0
        multiplo = 0
        if self._conn is not None:
            multiplo = parametros_repo.obter_int(self._conn, "troco_redondo_centavos", 0)
        return calcular_troco(int(total_centavos), pagamentos, multiplo)

    def _limite_desconto_pct(self) -> int:
        if self._conn is None:
            return LIMITE_DESCONTO_PADRAO_PCT
        return parametros_repo.obter_int(self._conn, "desconto_grande_percentual", LIMITE_DESCONTO_PADRAO_PCT)
