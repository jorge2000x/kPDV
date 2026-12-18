"""CaixaController — turno, sangria, suprimento, fechamento. Plano: docs/plans/06-caixa.md."""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class CaixaController(QObject):
    # TODO(06): abrirTurno, registrarSangria, registrarSuprimento, fecharTurno, resumoTurno
    pass
