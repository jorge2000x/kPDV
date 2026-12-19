"""CaixaController — turno, sangria, suprimento, fechamento. Plano 06/11."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Property, QObject, Signal, Slot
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
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def set_supervisor_auth(self, supervisor_auth):
        self._supervisor_auth = supervisor_auth

    def _exigir_supervisor(self, acao: str):
        """Exige authorization de supervisor para ações sensíveis."""
        if getattr(self, "_supervisor_auth", None) is not None and not self._supervisor_auth.esta_autorizado():
            raise RegraDeNegocioError(
                f"{acao} requer authorization de supervisor. "
                "Peça a um admin para autorizar."
            )

    def _verificar(self, acao: str):
        from src.db.repos import auditoria as auditoria_repo
        from src.domain import seguranca as seg
        seg.exigir_papel(acao, self._papel_atual)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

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
    def abrirTurno(self, valor_inicial: int = 0):
        if self._conn is None:
            return
        if self._usuario_atual_id is None:
            self.erro.emit("Usuário não autenticado")
            return
        try:
            self._verificar("abrir_caixa")
            tid = caixa_repo.abrir_turno(self._conn, self._usuario_atual_id, valor_inicial)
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
            self._verificar("sangria")
            self._exigir_supervisor("Sangria")
            caixa_repo.registrar_movimento(self._conn, turno_id, "sangria", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def registrarSuprimento(self, turno_id: int, valor: int, motivo: str):
        if self._conn is None:
            return
        try:
            self._verificar("sangria")  # suprimento usa mesma permissão
            caixa_repo.registrar_movimento(self._conn, turno_id, "suprimento", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def fecharTurno(self, turno_id: int, valor_contado: int, observacao: str = ""):
        if self._conn is None:
            return
        if self._usuario_atual_id is None:
            self.erro.emit("Usuário não autenticado")
            return
        try:
            self._verificar("fechar_caixa")
            caixa_repo.fechar_turno(
                self._conn, turno_id, self._usuario_atual_id, valor_contado, observacao or None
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
