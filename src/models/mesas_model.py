"""MesasModel — grid de mesas/comandas com total e tempo aberto. Plano 04."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt, QTimer, Property, Slot
from PySide6.QtQml import QmlElement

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


@dataclass
class MesaInfo:
    mesa_id: int
    numero: int
    identificacao: str
    status: str
    total_centavos: int = 0
    aberta_desde: str | None = None
    itens_count: int = 0


@QmlElement
class MesasModel(QAbstractListModel):
    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._mesas: list[MesaInfo] = []
        # Atualização periódica leve (30 s) só para o tempo decorrido
        self._timer = QTimer(self)
        self._timer.setInterval(30_000)
        self._timer.timeout.connect(self._atualizar_tempo)
        self._timer.start()

    # ---------- Qt model interface ----------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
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
        }

    # ---------- Slots QML ----------

    @Slot()
    def refresh(self):
        self._recarregar()

    # ---------- Interno ----------

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._recarregar()

    def _recarregar(self):
        if self._conn is None:
            return
        # Query agregada: mesas LEFT JOIN pedido aberto + soma de itens
        rows = self._conn.execute(
            """SELECT m.id, m.numero, m.identificacao, m.status,
                      p.id AS pedido_id, p.criado_em, p.total_centavos,
                      (SELECT COUNT(*) FROM itens_pedido i
                       WHERE i.pedido_id = p.id AND i.cancelado_em IS NULL) AS itens_count
               FROM mesas m
               LEFT JOIN pedidos p ON p.mesa_id = m.id AND p.status = 'aberto'
               ORDER BY m.numero"""
        ).fetchall()
        self.beginResetModel()
        self._mesas = [
            MesaInfo(
                mesa_id=r["id"], numero=r["numero"], identificacao=r["identificacao"],
                status=r["status"], total_centavos=r["total_centavos"] or 0,
                aberta_desde=r["criado_em"], itens_count=r["itens_count"] or 0,
            )
            for r in rows
        ]
        self.endResetModel()

    def _atualizar_tempo(self):
        # Só emite dataChanged para a role AbertaDesde (tempo decorrido)
        if not self._mesas:
            return
        for i, m in enumerate(self._mesas):
            if m.aberta_desde:
                idx = self.index(i, 0)
                self.dataChanged.emit(idx, idx, [MesasRoles.AbertaDesde])
