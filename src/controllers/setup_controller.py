"""SetupController — primeiro acesso: cria o administrador quando não há nenhum usuário.

Regra de negócio fica em ``AssistentePrimeiroUso`` (src/services); este controller só
adapta para o QML e valida a confirmação de senha.
"""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.domain.erros import RegraDeNegocioError
from src.services.assistente import AssistentePrimeiroUso
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class SetupController(BaseViewModel):
    erro = Signal(str)
    adminCriado = Signal()
    precisaAdminChanged = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn

    @Property(bool, notify=precisaAdminChanged)
    def precisaAdmin(self) -> bool:
        """True enquanto não existe nenhum administrador (mostra a tela de primeiro acesso)."""
        if self._conn is None:
            return False
        return not AssistentePrimeiroUso(self._conn).tem_admin()

    @Slot(str, str, str, str)
    def criarAdmin(self, nome: str, login: str, senha: str, confirmacao: str):
        if senha != confirmacao:
            self.erro.emit("As senhas não conferem")
            return
        try:
            AssistentePrimeiroUso(self._conn).criar_admin(nome, login, senha)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return
        self.precisaAdminChanged.emit()
        self.adminCriado.emit()
