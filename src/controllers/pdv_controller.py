"""PdvController — fluxo de pedido, mesa e pagamento. Plano: docs/plans/05-pedido-mesa-pagamento.md."""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class PdvController(QObject):
    # TODO(05): abrirMesa, vendaBalcao, adicionarItem, enviarParaCozinha, fecharComanda
    pass
