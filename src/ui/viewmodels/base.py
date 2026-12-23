"""BaseViewModel — classe base para viewmodels QML (fase M0, S-1).

Fornece sinal busyChanged para indicar operações em andamento.
Os viewmodelsherdam de QObject e expõem properties/slots para o QML.
"""

from __future__ import annotations

from PySide6.QtCore import Property, QObject, Signal, Slot


class BaseViewModel(QObject):
    """Classe base para viewmodels expostos ao QML.

    Uso:
        class MeuViewModel(BaseViewModel):
            @Slot()
            def carregar(self):
                self.set_busy(True)
                try:
                    ...
                finally:
                    self.set_busy(False)
    """

    busyChanged = Signal()
    fieldErrorChanged = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._busy = False
        self._field_errors: dict[str, str] = {}

    @Slot(str, result=str)
    def fieldError(self, name: str) -> str:
        """Erro inline do campo ``name`` (padrão de formulário C-4); "" se ok."""
        return self._field_errors.get(name, "")

    def set_field_error(self, name: str, message: str) -> None:
        if message:
            self._field_errors[name] = message
        else:
            self._field_errors.pop(name, None)
        self.fieldErrorChanged.emit()

    def clear_field_errors(self) -> None:
        if self._field_errors:
            self._field_errors.clear()
            self.fieldErrorChanged.emit()

    @Property(bool, notify=busyChanged)
    def busy(self) -> bool:
        """Indica se há uma operação em andamento."""
        return self._busy

    def set_busy(self, value: bool) -> None:
        """Define o estado de busy e emite o sinal se mudou."""
        if self._busy != value:
            self._busy = value
            self.busyChanged.emit()

    def iniciar_tarefa(self, funcao, ao_concluir=None) -> None:
        """Roda ``funcao()`` em worker de fundo com busy ligado/desligado.

        ``ao_concluir(msg, erro)`` é chamado na thread da UI com o resultado
        (str) ou o texto do erro. A função deve abrir as próprias conexões.
        """
        from PySide6.QtCore import QThreadPool

        from src.services.fiscal_worker import FuncaoWorker

        worker = FuncaoWorker(funcao)

        def _ok(msg=""):
            self.set_busy(False)
            if ao_concluir:
                ao_concluir(msg, None)

        def _erro(msg):
            self.set_busy(False)
            if ao_concluir:
                ao_concluir(None, str(msg))

        worker.signals.resultado.connect(_ok)
        worker.signals.erro.connect(_erro)
        self.set_busy(True)
        QThreadPool.globalInstance().start(worker)

    @Slot()
    def refresh(self):
        """Slot padrão para recarregar dados. Sobrescrever em subclasses."""
