"""ClientController — CRUD de clientes PJ/PF para NF-e modelo 55."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import auditoria as auditoria_repo
from src.db.repos import clientes_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError, ValidationError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ClientController(BaseViewModel):
    erro = Signal(str)
    sucesso = Signal(str)
    clientesAlterados = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._conn: sqlite3.Connection | None = None
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"

    def set_conexao(self, conn: sqlite3.Connection | None) -> None:
        self._conn = conn

    def set_usuario(self, usuario_id: int, papel: str) -> None:
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def _exigir(self, permissao: str) -> None:
        """Exige papel para a ação (antes era no-op: qualquer usuário criava/removia)."""
        if self._conn is None:
            raise RegraDeNegocioError("Conexão não estabelecida")
        seg.exigir_papel(permissao, self._papel_atual, self._conn)
        if self._usuario_atual_id:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, permissao)

    @Slot(str, str, str, str, int, str, str, str, str, str, str, str, str, str, str, str)
    def criarCliente(
        self,
        tipo: str,
        cpf_cnpj: str,
        nome: str,
        nome_fantasia: str,
        indicador_ie: int,
        inscricao_estadual: str,
        telefone: str,
        email: str,
        cep: str,
        logradouro: str,
        numero: str,
        complemento: str,
        bairro: str,
        municipio: str,
        codigo_ibge: str,
        uf: str,
    ):
        if self._conn is None:
            return
        try:
            self._exigir("gerenciar_clientes")
            cliente = clientes_repo.criar(
                self._conn,
                tipo=tipo,
                cpf_cnpj=cpf_cnpj,
                nome_razao_social=nome,
                nome_fantasia=nome_fantasia or None,
                indicador_ie=indicador_ie,
                inscricao_estadual=inscricao_estadual or None,
                telefone=telefone or None,
                email=email or None,
                cep=cep or None,
                logradouro=logradouro or None,
                numero=numero or None,
                complemento=complemento or None,
                bairro=bairro or None,
                municipio=municipio or None,
                codigo_municipio_ibge=codigo_ibge or None,
                uf=uf or "PB",
            )
            self.clientesAlterados.emit()
            self.sucesso.emit(f"Cliente '{cliente.nome_razao_social}' cadastrado")
        except (ValidationError, RegraDeNegocioError) as e:
            self.erro.emit(str(e))

    @Slot(str, result="QVariant")
    def buscarCliente(self, cpf_cnpj: str):
        if self._conn is None:
            return None
        try:
            cliente = clientes_repo.buscar_por_documento(self._conn, cpf_cnpj)
            if cliente is None:
                return None
            return {
                "id": cliente.id,
                "tipo": cliente.tipo,
                "cpf_cnpj": cliente.cpf_cnpj,
                "nome": cliente.nome_razao_social,
                "nome_fantasia": cliente.nome_fantasia,
                "indicador_ie": cliente.indicador_ie,
                "inscricao_estadual": cliente.inscricao_estadual,
                "telefone": cliente.telefone,
                "email": cliente.email,
                "cep": cliente.cep,
                "logradouro": cliente.logradouro,
                "numero": cliente.numero,
                "complemento": cliente.complemento,
                "bairro": cliente.bairro,
                "municipio": cliente.municipio,
                "codigo_ibge": cliente.codigo_municipio_ibge,
                "uf": cliente.uf,
            }
        except ValidationError as e:
            self.erro.emit(str(e))
            return None

    @Slot(str, result="QVariant")
    def buscarClientesPorNome(self, termo: str):
        if self._conn is None:
            return []
        clientes = clientes_repo.buscar_por_nome(self._conn, termo)
        return [{"id": c.id, "nome": c.nome_razao_social, "cpf_cnpj": c.cpf_cnpj, "tipo": c.tipo} for c in clientes]

    @Slot(result="QVariant")
    def listarClientes(self):
        if self._conn is None:
            return []
        clientes = clientes_repo.listar(self._conn)
        return [{"id": c.id, "nome": c.nome_razao_social, "cpf_cnpj": c.cpf_cnpj, "tipo": c.tipo} for c in clientes]

    @Slot(int)
    def removerCliente(self, cliente_id: int):
        if self._conn is None:
            return
        try:
            self._exigir("gerenciar_clientes")
            clientes_repo.remover(self._conn, cliente_id)
            self.clientesAlterados.emit()
            self.sucesso.emit("Cliente removido")
        except Exception as e:
            self.erro.emit(f"Falha ao remover cliente: {e}")
