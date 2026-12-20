"""UsuariosController — gestão de usuários. Plano 12."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import auditoria as auditoria_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, ValidationError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class UsuariosController(BaseViewModel):
    usuariosAlterados = Signal()
    erro = Signal(str)
    sucesso = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def _exigir_admin(self, acao: str):
        if self._papel_atual != "admin":
            raise RegraDeNegocioError(f"apenas admin pode {acao}")
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    def _verificar_ultimo_admin(self):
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
            {"usuarioId": u.id, "nome": u.nome, "login": u.login, "papel": u.papel, "ativo": u.ativo} for u in users
        ]

    @Slot(str, str, str, str, str)
    def criarUsuario(self, nome: str, login: str, senha: str, papel: str, pin: str = ""):
        if self._conn is None:
            return
        try:
            self._exigir_admin("criar usuários")
            if len(senha) < 8:
                raise RegraDeNegocioError("senha deve ter pelo menos 8 caracteres")
            # Valida o PIN antes de gravar: antes o usuário era criado e o PIN recusado
            # depois, deixando um usuário sem PIN que a nova tentativa não conseguia recriar.
            if pin:
                seg.hash_pin(pin)
                if not usuarios_repo.pin_disponivel(self._conn, pin):
                    raise RegraDeNegocioError("PIN já está em uso por outro usuário")
            novo_id = usuarios_repo.criar(self._conn, nome, login, senha, papel)
            if pin:
                usuarios_repo.definir_pin(self._conn, novo_id, pin)
            self.sucesso.emit(f"Usuário '{nome}' criado")
            self.usuariosAlterados.emit()
        except (RegraDeNegocioError, ValidationError, ResourceNotFoundError) as e:
            self.erro.emit(str(e))

    @Slot(int, str, str)
    def editarUsuario(self, usuario_id: int, nome: str, papel: str):
        if self._conn is None:
            return
        try:
            self._exigir_admin("editar usuários")
            user = usuarios_repo.obter_por_id(self._conn, usuario_id)
            if user.papel == "admin" and papel != "admin":
                self._verificar_ultimo_admin()
            usuarios_repo.atualizar(self._conn, usuario_id, nome, papel)
            self.sucesso.emit("Usuário atualizado")
            self.usuariosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError) as e:
            self.erro.emit(str(e))

    @Slot(int)
    def alternarAtivo(self, usuario_id: int):
        if self._conn is None:
            return
        try:
            self._exigir_admin("desativar/reativar usuários")
            user = usuarios_repo.obter_por_id(self._conn, usuario_id)
            if user.ativo and user.papel == "admin":
                self._verificar_ultimo_admin()
            if user.ativo:
                usuarios_repo.desativar(self._conn, usuario_id)
            else:
                usuarios_repo.reativar(self._conn, usuario_id)
            self.sucesso.emit("Status do usuário alterado")
            self.usuariosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError) as e:
            self.erro.emit(str(e))

    @Slot(int, str)
    def definirPin(self, usuario_id: int, pin: str):
        """Define o PIN rápido pessoal do usuário (login por PIN no AuthController)."""
        if self._conn is None:
            return
        try:
            self._exigir_admin("definir PIN de usuários")
            usuarios_repo.definir_pin(self._conn, usuario_id, pin)
            self.sucesso.emit("PIN definido")
        except (RegraDeNegocioError, ResourceNotFoundError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(int, str)
    def redefinirSenha(self, usuario_id: int, nova_senha: str):
        if self._conn is None:
            return
        try:
            self._exigir_admin("redefinir senhas")
            if len(nova_senha) < 8:
                raise RegraDeNegocioError("senha deve ter pelo menos 8 caracteres")
            usuarios_repo.alterar_senha(self._conn, usuario_id, nova_senha)
            self.sucesso.emit("Senha redefinida")
        except (RegraDeNegocioError, ResourceNotFoundError) as e:
            self.erro.emit(str(e))
