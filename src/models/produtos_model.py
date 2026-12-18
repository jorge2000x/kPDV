"""ProdutosModel — lista com busca e filtro por categoria. Plano: docs/plans/04-models-qml.md."""

from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ProdutosModel(QAbstractListModel):
    # TODO(04): roles + propriedades `busca` e `categoriaId` (consulta SQL, não filtro em memória)
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        return None
