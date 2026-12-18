"""CarrinhoModel — itens da venda atual. Plano: docs/plans/04-models-qml.md.

Os cálculos (subtotal, desconto, taxa de serviço, total) vêm de ``src/domain``;
o model só os expõe ao QML e emite os sinais de mudança.
"""

from __future__ import annotations

from PySide6.QtCore import QAbstractListModel, QModelIndex, Qt
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class CarrinhoModel(QAbstractListModel):
    # TODO(04): add/remove/update de itens, adicionais, observação, totais como Property
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        return None
