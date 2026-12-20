"""MesasModel — grid de mesas/comandas com total e tempo aberto. Plano 04."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtQml import QmlElement

from src.db.repos import mesas as mesas_repo
from src.db.repos import mesas_detalhes
from src.domain.dinheiro import formatar_brl

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


class MesasRoles:
    MesaId = Qt.ItemDataRole.UserRole + 1
    Numero = Qt.ItemDataRole.UserRole + 2
    Identificacao = Qt.ItemDataRole.UserRole + 3
    Status = Qt.ItemDataRole.UserRole + 4
    TotalCentavos = Qt.ItemDataRole.UserRole + 5
    TotalTexto = Qt.ItemDataRole.UserRole + 6
    AbertaDesde = Qt.ItemDataRole.UserRole + 7
    Itens = Qt.ItemDataRole.UserRole + 8
    Comandas = Qt.ItemDataRole.UserRole + 9
    X = Qt.ItemDataRole.UserRole + 10
    Y = Qt.ItemDataRole.UserRole + 11
    W = Qt.ItemDataRole.UserRole + 12
    H = Qt.ItemDataRole.UserRole + 13
    Area = Qt.ItemDataRole.UserRole + 14


@QmlElement
class MesasModel(QAbstractListModel):
    countChanged = Signal()
    erroOcorrido = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._mesas: list[mesas_detalhes.MesaInfo] = []
        self._timer = QTimer(self)
        self._timer.setInterval(30_000)
        self._timer.timeout.connect(self._atualizar_tempo)
        self._timer.start()

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._mesas)

    # ---------- Qt model interface ----------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008 — padrão Qt
        if parent.isValid():
            return 0
        return len(self._mesas)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._mesas):
            return None
        m = self._mesas[index.row()]
        if role == MesasRoles.MesaId:
            return m.mesa_id
        if role == MesasRoles.Numero:
            return m.numero
        if role == MesasRoles.Identificacao:
            return m.identificacao
        if role == MesasRoles.Status:
            return m.status
        if role == MesasRoles.TotalCentavos:
            return m.total_centavos
        if role == MesasRoles.TotalTexto:
            return formatar_brl(m.total_centavos) if m.total_centavos else ""
        if role == MesasRoles.AbertaDesde:
            return m.aberta_desde or ""
        if role == MesasRoles.Itens:
            return m.itens_count
        if role == MesasRoles.Comandas:
            return m.comandas_count
        if role == MesasRoles.X:
            return m.x
        if role == MesasRoles.Y:
            return m.y
        if role == MesasRoles.W:
            return m.w
        if role == MesasRoles.H:
            return m.h
        if role == MesasRoles.Area:
            return m.area
        if role == Qt.ItemDataRole.DisplayRole:
            return f"Mesa {m.numero}"
        return None

    def roleNames(self) -> dict:
        return {
            MesasRoles.MesaId: b"mesaId",
            MesasRoles.Numero: b"numero",
            MesasRoles.Identificacao: b"identificacao",
            MesasRoles.Status: b"status",
            MesasRoles.TotalCentavos: b"totalCentavos",
            MesasRoles.TotalTexto: b"totalTexto",
            MesasRoles.AbertaDesde: b"abertaDesde",
            MesasRoles.Itens: b"itens",
            MesasRoles.Comandas: b"comandas",
            MesasRoles.X: b"x",
            MesasRoles.Y: b"y",
            MesasRoles.W: b"w",
            MesasRoles.H: b"h",
            MesasRoles.Area: b"area",
        }

    # ---------- Slots QML ----------

    @Slot()
    def refresh(self):
        self._recarregar()

    @Slot(int, str)
    def criarMesa(self, numero: int, identificacao: str):
        """Cadastra mesa nova (Configurações › Mesas)."""
        if self._conn is None:
            return
        try:
            mesas_repo.criar_mesa(self._conn, numero, identificacao)
            self._recarregar()
        except Exception as e:  # model expõe erro via sinal
            self.erroOcorrido.emit(str(e))

    @Slot(int)
    def excluirMesa(self, mesa_id: int):
        """Exclui mesa sem pedido aberto."""
        if self._conn is None:
            return
        try:
            mesas_repo.excluir_mesa(self._conn, mesa_id)
            self._recarregar()
        except Exception as e:  # model expõe erro via sinal
            self.erroOcorrido.emit(str(e))

    @Slot(int, float, float, float, float, str)
    def salvarLayout(self, mesa_id: int, x: float, y: float, w: float, h: float, area: str):
        """Persiste posição/tamanho/setor da mesa (mapa editável, V-3)."""
        if self._conn is None:
            return
        try:
            mesas_repo.atualizar_layout(self._conn, mesa_id, x, y, w, h, area or None)
            self._recarregar()
        except Exception as e:
            self.erroOcorrido.emit(str(e))

    # ---------- Interno ----------

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._recarregar()

    def _recarregar(self):
        if self._conn is None:
            return
        self.beginResetModel()
        self._mesas = mesas_detalhes.listar_com_pedidos(self._conn)
        self.endResetModel()
        self.countChanged.emit()

    def _atualizar_tempo(self):
        if not self._mesas:
            return
        for i, m in enumerate(self._mesas):
            if m.aberta_desde:
                idx = self.index(i, 0)
                self.dataChanged.emit(idx, idx, [MesasRoles.AbertaDesde])
