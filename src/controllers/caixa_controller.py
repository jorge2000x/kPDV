"""CaixaController — turno, sangria, suprimento, fechamento. Plano 06/11."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QObject, Property, Slot, Signal
from PySide6.QtQml import QmlElement

from src.db.repos import caixa as caixa_repo
from src.domain.dinheiro import formatar_brl
from src.domain.erros import RegraDeNegocioError

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class CaixaController(QObject):
    turnoAlterado = Signal()
    erro = Signal(str)
    resumoAlterado = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._turno_atual_id: int | None = None
        self._resumo: dict = {}

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._carregar_turno_atual()

    def _carregar_turno_atual(self):
        if self._conn is None:
            return
        turno = caixa_repo.turno_aberto(self._conn)
        self._turno_atual_id = turno.id if turno else None
        if turno:
            self._atualizar_resumo(turno.id)
        self.turnoAlterado.emit()

    def _atualizar_resumo(self, turno_id: int):
        if self._conn is None:
            return
        resumo = caixa_repo.resumir_turno(self._conn, turno_id)
        self._resumo = {
            "valor_inicial": resumo.valor_inicial,
            "vendas_dinheiro": resumo.vendas_dinheiro_liquido,
            "vendas_cartao": resumo.vendas_cartao,
            "vendas_pix": resumo.vendas_pix,
            "suprimentos": resumo.suprimentos,
            "sangrias": resumo.sangrias,
            "dinheiro_esperado": resumo.dinheiro_esperado,
        }
        self.resumoAlterado.emit()

    # ---------- Slots ----------

    @Slot(int)
    def abrirTurno(self, usuario_id: int, valor_inicial: int = 0):
        if self._conn is None:
            return
        try:
            tid = caixa_repo.abrir_turno(self._conn, usuario_id, valor_inicial)
            self._turno_atual_id = tid
            self._atualizar_resumo(tid)
            self.turnoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def registrarSangria(self, turno_id: int, valor: int, motivo: str):
        if self._conn is None:
            return
        try:
            caixa_repo.registrar_movimento(self._conn, turno_id, "sangria", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def registrarSuprimento(self, turno_id: int, valor: int, motivo: str):
        if self._conn is None:
            return
        try:
            caixa_repo.registrar_movimento(self._conn, turno_id, "suprimento", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, int, str)
    def fecharTurno(self, turno_id: int, usuario_id: int, valor_contado: int, observacao: str = ""):
        if self._conn is None:
            return
        try:
            resultado = caixa_repo.fechar_turno(
                self._conn, turno_id, usuario_id, valor_contado, observacao or None
            )
            self._turno_atual_id = None
            self._resumo = {}
            self.turnoAlterado.emit()
            self.resumoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def refreshResumo(self, turno_id: int):
        self._atualizar_resumo(turno_id)

    # ---------- Properties ----------

    @Property(int, notify=turnoAlterado)
    def turnoAberto(self) -> bool:
        return self._turno_atual_id is not None

    @Property(int, notify=turnoAlterado)
    def turnoAtualId(self) -> int | None:
        return self._turno_atual_id

    @Property(int, notify=resumoAlterado)
    def dinheiroEsperado(self) -> int:
        return self._resumo.get("dinheiro_esperado", 0)

    @Property(str, notify=resumoAlterado)
    def dinheiroEsperadoTexto(self) -> str:
        return formatar_brl(self._resumo.get("dinheiro_esperado", 0))

    @Property(int, notify=resumoAlterado)
    def vendasDinheiro(self) -> int:
        return self._resumo.get("vendas_dinheiro", 0)

    @Property(str, notify=resumoAlterado)
    def vendasDinheiroTexto(self) -> str:
        return formatar_brl(self._resumo.get("vendas_dinheiro", 0))

    @Property(int, notify=resumoAlterado)
    def vendasCartao(self) -> int:
        return self._resumo.get("vendas_cartao", 0)

    @Property(str, notify=resumoAlterado)
    def vendasCartaoTexto(self) -> str:
        return formatar_brl(self._resumo.get("vendas_cartao", 0))

    @Property(int, notify=resumoAlterado)
    def vendasPix(self) -> int:
        return self._resumo.get("vendas_pix", 0)

    @Property(str, notify=resumoAlterado)
    def vendasPixTexto(self) -> str:
        return formatar_brl(self._resumo.get("vendas_pix", 0))
