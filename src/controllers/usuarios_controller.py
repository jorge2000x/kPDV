"""UsuariosController — gestão de usuários. Plano 12."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import usuarios as usuarios_repo
from src.domain.erros import RegraDeNegocioError

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class UsuariosController(QObject):
    usuariosAlterados = Signal()
    erro = Signal(str)
    sucesso = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    def _verificar_admin(self):
        """Verifica se há pelo menos um admin ativo (não pode remover o último)."""
        admins = [u for u in usuarios_repo.listar(self._conn) if u.papel == "admin" and u.ativo]
        if len(admins) <= 1:
            raise RegraDeNegocioError("Não é possível desativar o último usuário admin ativo")

    @Slot(result="QVariant")
    def listarUsuarios(self):
        if self._conn is None:
            return []
        users = usuarios_repo.listar(self._conn, incluir_inativos=True)
        return [
            {"usuarioId": u.id, "nome": u.nome, "login": u.login,
             "papel": u.papel, "ativo": u.ativo}
            for u in users
        ]

    @Slot(str, str, str, str)
    def criarUsuario(self, nome: str, login: str, senha: str, papel: str):
        if self._conn is None:
            return
        try:
            usuarios_repo.criar(self._conn, nome, login, senha, papel)
            self.sucesso.emit(f"Usuário '{nome}' criado")
            self.usuariosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def alternarAtivo(self, usuario_id: int):
        if self._conn is None:
            return
        try:
            user = usuarios_repo.obter_por_id(self._conn, usuario_id)
            if user.ativo and user.papel == "admin":
                self._verificar_admin()
            usuarios_repo.desativar(self._conn, usuario_id) if user.ativo else None
            if not user.ativo:
                # Reativa
                self._conn.execute("UPDATE usuarios SET ativo = 1 WHERE id = ?", (usuario_id,))
            self.sucesso.emit("Status do usuário alterado")
            self.usuariosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str)
    def redefinirSenha(self, usuario_id: int, nova_senha: str):
        if self._conn is None:
            return
        try:
            if len(nova_senha) < 4:
                raise RegraDeNegocioError("senha deve ter pelo menos 4 caracteres")
            usuarios_repo.alterar_senha(self._conn, usuario_id, nova_senha)
            self.sucesso.emit("Senha redefinida")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
