"""AuthController — autenticação, usuário atual e verificação de permissões. Plano 12."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import usuarios as usuarios_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@dataclass
class UsuarioInfo:
    id: int
    nome: str
    login: str
    papel: str


@QmlElement
class AuthController(BaseViewModel):
    usuarioAlterado = Signal()
    erro = Signal(str)
    sucesso = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._usuario_atual: UsuarioInfo | None = None
        self._tentativas: dict[str, seg.TentativasLogin] = {}

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    # ---------- Slots ----------

    @Slot(str, str)
    def login(self, login: str, senha: str):
        if self._conn is None:
            return
        agora = datetime.now()
        tent = self._tentativas.get(login, seg.TentativasLogin())
        if tent.esta_bloqueado(agora):
            self.erro.emit("Muitas tentativas. Tente novamente mais tarde.")
            return
        user = usuarios_repo.autenticar(self._conn, login, senha)
        if user is None:
            tent.registrar_falha(agora)
            self._tentativas[login] = tent
            self.erro.emit("Login ou senha inválidos")
            return
        tent.registrar_sucesso()
        self._tentativas[login] = tent
        self._usuario_atual = UsuarioInfo(
            id=user.id, nome=user.nome, login=user.login, papel=user.papel
        )
        self.usuarioAlterado.emit()
        self.sucesso.emit(f"Bem-vindo, {user.nome}")

    @Slot(str)
    def loginPin(self, pin: str):
        """Login rápido por PIN com bloqueio de força bruta."""
        if self._conn is None:
            return
        agora = datetime.now()
        chave = "__pin__"
        tent = self._tentativas.get(chave, seg.TentativasLogin())
        if tent.esta_bloqueado(agora):
            self.erro.emit("Muitas tentativas de PIN. Aguarde antes de tentar novamente.")
            return
        if not pin or not pin.isdigit() or not (4 <= len(pin) <= 6):
            self.erro.emit("PIN deve ter 4–6 dígitos")
            return
        # PIN pessoal por usuário; fallback legado: usuário compartilhado "pin".
        user = usuarios_repo.autenticar_pin(self._conn, pin) or usuarios_repo.autenticar(
            self._conn, "pin", pin
        )
        if user is None:
            tent.registrar_falha(agora)
            self._tentativas[chave] = tent
            self.erro.emit("PIN inválido")
            return
        tent.registrar_sucesso()
        self._tentativas[chave] = tent
        self._usuario_atual = UsuarioInfo(
            id=user.id, nome=user.nome, login=user.login, papel=user.papel
        )
        self.usuarioAlterado.emit()
        self.sucesso.emit(f"Bem-vindo, {user.nome}")

    @Slot()
    def logout(self):
        self._usuario_atual = None
        self.usuarioAlterado.emit()

    @Slot(str, result=bool)
    def exigir(self, acao: str) -> bool:
        """Verifica permissão do usuário atual para a ação."""
        if self._usuario_atual is None:
            self.erro.emit("Usuário não autenticado")
            return False
        try:
            seg.exigir_papel(acao, self._usuario_atual.papel, self._conn)
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    # ---------- Properties ----------

    @Property("QVariantMap", notify=usuarioAlterado)
    def usuarioAtual(self) -> dict | None:
        if self._usuario_atual is None:
            return None
        return {
            "id": self._usuario_atual.id,
            "nome": self._usuario_atual.nome,
            "login": self._usuario_atual.login,
            "papel": self._usuario_atual.papel,
        }

    @Property(str, notify=usuarioAlterado)
    def papelAtual(self) -> str:
        return self._usuario_atual.papel if self._usuario_atual else ""

    @Property(bool, notify=usuarioAlterado)
    def autenticado(self) -> bool:
        return self._usuario_atual is not None
