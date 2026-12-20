"""Bloqueio de tela por inatividade. Plano 12."""

from __future__ import annotations

import time

from PySide6.QtCore import Property, QEvent, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QmlElement

from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ScreenLock(BaseViewModel):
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
        # Atividade real (teclado/toque/roda) reseta o timer via event filter
        # da aplicação — sem isso, o bloqueio dispararia mesmo em uso ativo.
        # O filtro fica no QGuiApplication, que sobrevive a este objeto. Por isso
        # ``fechar()`` precisa remover o filtro: sem isso, o app chama um wrapper
        # Python já coletado a cada evento (abort do shiboken ao criar QML).
        self._app = QGuiApplication.instance()
        if self._app is not None:
            self._app.installEventFilter(self)

    def fechar(self):
        """Para o timer e remove o filtro de eventos da aplicação. Idempotente."""
        self._timer.stop()
        if self._app is not None:
            self._app.removeEventFilter(self)
            self._app = None

    def eventFilter(self, _obj, evento) -> bool:  # API Qt (nome camelCase)
        if evento.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.KeyPress,
            QEvent.Type.TouchBegin,
            QEvent.Type.Wheel,
        ):
            self.registrarAtividade()
        return False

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
        """Chame em qualquer interação do usuário (só adia o bloqueio).

        NÃO desbloqueia: com a tela bloqueada, qualquer clique/movimento
        voltaria à aplicação sem autenticação. Desbloquear exige credencial
        válida — ver ``desbloquear()``, chamado pelo QML após login ok.
        """
        if self._bloqueada:
            return
        self._ultima_atividade = time.time()

    @Slot()
    def desbloquear(self):
        """Desbloqueia a tela. Chamar SOMENTE após autenticação bem-sucedida."""
        if self._bloqueada:
            self._bloqueada = False
            self._ultima_atividade = time.time()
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
