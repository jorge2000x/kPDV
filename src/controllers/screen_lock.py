"""Bloqueio de tela por inatividade. Plano 12."""

from __future__ import annotations

import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QTimer, Property, Slot, Signal
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ScreenLock(QObject):
    telaBloqueada = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._timeout_min = 5  # padrão 5 minutos
        self._ultima_atividade = time.time()
        self._bloqueada = False
        self._timer = QTimer(self)
        self._timer.setInterval(30_000)  # verifica a cada 30s
        self._timer.timeout.connect(self._verificar)
        self._timer.start()

    @Property(int)
    def timeoutMinutos(self) -> int:
        return self._timeout_min

    @timeoutMinutos.setter
    def timeoutMinutos(self, valor: int):
        self._timeout_min = max(1, valor)

    @Property(bool, notify=telaBloqueada)
    def bloqueada(self) -> bool:
        return self._bloqueada

    @Slot()
    def registrarAtividade(self):
        """Chame em qualquer interação do usuário."""
        self._ultima_atividade = time.time()
        if self._bloqueada:
            self._bloqueada = False
            self.telaBloqueada.emit(False)

    @Slot()
    def bloquearAgora(self):
        self._bloqueada = True
        self.telaBloqueada.emit(True)

    def _verificar(self):
        if self._bloqueada:
            return
        inativo = time.time() - self._ultima_atividade
        if inativo >= self._timeout_min * 60:
            self._bloqueada = True
            self.telaBloqueada.emit(True)
