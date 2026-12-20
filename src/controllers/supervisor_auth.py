"""Autorização de supervisor — PIN/senha de admin para ações sensíveis. Plano 12."""

from __future__ import annotations

import logging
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

    def _checar_bloqueio(self, agora: datetime) -> bool:
        """True se bloqueado agora; expiração do bloqueio zera o contador."""
        if self._bloqueado_ate is None:
            return False
        if agora < self._bloqueado_ate:
            return True
        self._tentativas = 0
        self._bloqueado_ate = None
        return False

    def _registrar_falha(self, agora: datetime) -> None:
        self._tentativas += 1
        if self._tentativas >= 5:
            from datetime import timedelta

            self._bloqueado_ate = agora + timedelta(minutes=5)

    def _concluir_sucesso(self, user) -> bool:
        self._tentativas = 0
        self._bloqueado_ate = None
        self._autorizado_ate = datetime.now()
        self._autorizado_id = user.id
        self._autorizado_login = user.login
        # Override registrado no audit_log junto do supervisor que autorizou.
        try:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(self._conn, user.id, "supervisor_override", f"login={user.login}")
        except Exception:
            logging.getLogger("kpdv").debug("falha ignorada (best-effort)")
        self.autorizado.emit(True)
        return True

    def _tentar(self, buscar_usuario) -> bool:
        """Fluxo comum de login/senha e PIN do supervisor."""
        if self._conn is None:
            self.erro.emit("Conexão não disponível")
            return False
        agora = datetime.now()
        if self._checar_bloqueio(agora):
            self.erro.emit("Muitas tentativas. Aguarde e tente novamente.")
            return False
        user = buscar_usuario()
        if user is None or user.papel != "admin":
            self._registrar_falha(agora)
            self.erro.emit("Credenciais de supervisor inválidas")
            self.autorizado.emit(False)
            return False
        return self._concluir_sucesso(user)

    @Slot(str, str, result=bool)
    def autorizar(self, login: str, senha: str) -> bool:
        """Valida credenciais de admin. Retorna True se autorizado."""
        return self._tentar(lambda: usuarios_repo.autenticar(self._conn, login, senha))

    @Slot(str, result=bool)
    def autorizarPin(self, pin: str) -> bool:
        """Override pelo PIN pessoal do supervisor (PinPad em modo override)."""
        return self._tentar(lambda: usuarios_repo.autenticar_pin(self._conn, pin))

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

    @Slot(str, result=bool)
    def consumir(self, acao: str = "") -> bool:
        """Consome a autorização (uso único) auditando a ação autorizada."""
        if not self.esta_autorizado():
            return False
        try:
            from src.db.repos import auditoria as auditoria_repo

            auditoria_repo.registrar(
                self._conn,
                getattr(self, "_autorizado_id", None),
                "supervisor_override_uso",
                f"login={getattr(self, '_autorizado_login', '')} acao={acao}",
            )
        except Exception:
            logging.getLogger("kpdv").debug("falha ignorada (best-effort)")
        self.revogar()
        return True

    @Slot()
    def revogar(self):
        self._autorizado_ate = None
        self._autorizado_id = None
        self._autorizado_login = ""
        self.autorizado.emit(False)

    @Property(bool, notify=autorizado)
    def autorizadoAtivo(self) -> bool:
        return self.esta_autorizado()
