"""Autorização de supervisor — PIN/senha de admin para ações sensíveis. Plano 12."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import usuarios as usuarios_repo
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class SupervisorAuth(BaseViewModel):
    """Valida PIN/senha de supervisor (admin) para ações sensíveis.

    Actions que exigem supervisor:
    - cancelar_item_enviado
    - desconto_grande
    - sangria
    - cancelar_nfce
    - trocar_ambiente
    """

    autorizado = Signal(bool)
    erro = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._autorizado_ate: datetime | None = None
        self._tentativas = 0
        self._bloqueado_ate: datetime | None = None

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    @Slot(str, str, result=bool)
    def autorizar(self, login: str, senha: str) -> bool:
        """Valida credenciais de admin. Retorna True se autorizado."""
        if self._conn is None:
            self.erro.emit("Conexão não disponível")
            return False
        agora = datetime.now()
        if self._bloqueado_ate is not None:
            if agora < self._bloqueado_ate:
                self.erro.emit("Muitas tentativas. Aguarde e tente novamente.")
                return False
            # Bloqueio temporário expirou: zera o contador (não é lockout eterno).
            self._tentativas = 0
            self._bloqueado_ate = None
        user = usuarios_repo.autenticar(self._conn, login, senha)
        if user is None or user.papel != "admin":
            self._tentativas += 1
            if self._tentativas >= 5:
                from datetime import timedelta
                self._bloqueado_ate = agora + timedelta(minutes=5)
            self.erro.emit("Credenciais de supervisor inválidas")
            self.autorizado.emit(False)
            return False
        self._tentativas = 0
        self._bloqueado_ate = None
        self._autorizado_ate = datetime.now()
        self.autorizado.emit(True)
        return True

    @Slot(result=bool)
    def esta_autorizado(self) -> bool:
        """Verifica se há autorização ativa (válida por 5 minutos)."""
        if self._autorizado_ate is None:
            return False
        elapsed = (datetime.now() - self._autorizado_ate).total_seconds()
        if elapsed > 300:  # 5 minutos
            self._autorizado_ate = None
            return False
        return True

    @Slot(result=bool)
    def consumir(self) -> bool:
        """Consome a autorização (uso único). Revoga imediatamente após uso."""
        if not self.esta_autorizado():
            return False
        self.revogar()
        return True

    @Slot()
    def revogar(self):
        self._autorizado_ate = None
        self.autorizado.emit(False)

    @Property(bool, notify=autorizado)
    def autorizadoAtivo(self) -> bool:
        return self.esta_autorizado()
