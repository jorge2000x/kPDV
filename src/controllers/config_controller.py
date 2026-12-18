"""ConfigController — A1 (.pfx), CSC, impressoras, série NFC-e. Plano: docs/plans/12-configuracao-seguranca.md."""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ConfigController(QObject):
    # TODO(12): carregar/salvar emitente, importar certificado, testar impressora, testar SEFAZ
    pass
