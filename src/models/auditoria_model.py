"""AuditoriaModel — lista reativa de registros de auditoria. Plano 12."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, Qt, Signal, Slot
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


class AuditoriaRoles:
    Id = Qt.ItemDataRole.UserRole + 1
    UsuarioId = Qt.ItemDataRole.UserRole + 2
    UsuarioNome = Qt.ItemDataRole.UserRole + 3
    Acao = Qt.ItemDataRole.UserRole + 4
    Detalhe = Qt.ItemDataRole.UserRole + 5
    CriadoEm = Qt.ItemDataRole.UserRole + 6


@QmlElement
class AuditoriaModel(QAbstractListModel):
    countChanged = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._registros: list[dict] = []
        self._busca: str = ""

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._registros)

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008
        if parent.isValid():
            return 0
        return len(self._registros)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._registros):
            return None
        r = self._registros[index.row()]
        if role == AuditoriaRoles.Id:
            return r["id"]
        if role == AuditoriaRoles.UsuarioId:
            return r["usuario_id"]
        if role == AuditoriaRoles.UsuarioNome:
            return r.get("usuario_nome", "")
        if role == AuditoriaRoles.Acao:
            return r["acao"]
        if role == AuditoriaRoles.Detalhe:
            return r["detalhe"] or ""
        if role == AuditoriaRoles.CriadoEm:
            return r["criado_em"]
        if role == Qt.ItemDataRole.DisplayRole:
            return r["acao"]
        return None

    def roleNames(self) -> dict:
        return {
            AuditoriaRoles.Id: b"id",
            AuditoriaRoles.UsuarioId: b"usuarioId",
            AuditoriaRoles.UsuarioNome: b"usuarioNome",
            AuditoriaRoles.Acao: b"acao",
            AuditoriaRoles.Detalhe: b"detalhe",
            AuditoriaRoles.CriadoEm: b"criadoEm",
        }

    @Slot(str)
    def buscar(self, texto: str):
        self._busca = texto
        self._recarregar()

    @Slot()
    def refresh(self):
        self._recarregar()

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._recarregar()

    def _recarregar(self):
        if self._conn is None:
            return
        self.beginResetModel()
        # Query com JOIN para obter nome do usuário
        rows = self._conn.execute(
            """SELECT a.id, a.usuario_id, a.acao, a.detalhe, a.criado_em,
                      u.nome AS usuario_nome
               FROM auditoria a
               LEFT JOIN usuarios u ON u.id = a.usuario_id
               ORDER BY a.id DESC LIMIT 200"""
        ).fetchall()
        self._registros = [dict(r) for r in rows]
        if self._busca:
            termo = self._busca.lower()
            self._registros = [
                r
                for r in self._registros
                if termo in r["acao"].lower()
                or termo in (r["detalhe"] or "").lower()
                or termo in (r.get("usuario_nome") or "").lower()
            ]
        self.endResetModel()
        self.countChanged.emit()
