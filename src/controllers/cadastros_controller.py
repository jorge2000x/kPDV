"""CadastrosController — gestão de produtos, categorias e adicionais. Plano 03/11."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.database import transaction
from src.db.repos import auditoria as auditoria_repo
from src.db.repos import produtos as produtos_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class CadastrosController(BaseViewModel):
    cadastrosAlterados = Signal()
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

    def _verificar(self, acao: str):
        """Verifica permissão do usuário atual."""
        seg.exigir_papel(acao, self._papel_atual)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    # ---------- Categorias ----------

    @Slot(result="QVariant")
    def listarCategorias(self):
        if self._conn is None:
            return []
        cats = produtos_repo.listar_categorias(self._conn)
        return [{"id": c.id, "nome": c.nome, "setor": c.setor_impressao, "ordem": c.ordem} for c in cats]

    @Slot(str, str, int)
    def criarCategoria(self, nome: str, setor: str, ordem: int = 0):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.criar_categoria(self._conn, nome, ordem, setor)
            self.sucesso.emit(f"Categoria '{nome}' criada")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def excluirCategoria(self, categoria_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.excluir_categoria(self._conn, categoria_id)
            self.sucesso.emit("Categoria excluída")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    # ---------- Produtos ----------

    def _validar_fiscal(self, ncm: str, cfop: str, csosn: str, preco_centavos: int):
        if not ncm or not ncm.isdigit() or len(ncm) != 8:
            raise RegraDeNegocioError("NCM deve ter exatamente 8 dígitos numéricos")
        if not cfop or not cfop.isdigit() or len(cfop) != 4:
            raise RegraDeNegocioError("CFOP deve ter exatamente 4 dígitos numéricos")
        if not csosn or not csosn.isdigit() or len(csosn) not in (2, 3):
            raise RegraDeNegocioError("CSOSN/CST deve ter 2 ou 3 dígitos")
        if preco_centavos <= 0:
            raise RegraDeNegocioError("Preço deve ser maior que zero")

    @Slot(int, str, int, str, str, str, str, str, str, str, float, float, float, str, str, float, float)
    def criarProduto(self, categoria_id: int, nome: str, preco_centavos: int,
                      ncm: str, csosn: str, cfop: str, codigo_interno: str,
                      codigo_barras: str, unidade: str, cest: str,
                      aliquota_icms: float, aliquota_pis: float, aliquota_cofins: float,
                      cst_ibs_cbs: str, c_class_trib: str,
                      aliquota_ibs: float, aliquota_cbs: float):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            self._validar_fiscal(ncm, cfop, csosn, preco_centavos)
            produtos_repo.criar_produto(
                self._conn, categoria_id, nome, preco_centavos, ncm, csosn,
                codigo_interno=codigo_interno or None,
                codigo_barras=codigo_barras or None,
                unidade=unidade, cfop=cfop, cest=cest or None,
                aliquota_icms=aliquota_icms, aliquota_pis=aliquota_pis,
                aliquota_cofins=aliquota_cofins,
                cst_ibs_cbs=cst_ibs_cbs or None,
                c_class_trib=c_class_trib or None,
                aliquota_ibs=aliquota_ibs, aliquota_cbs=aliquota_cbs,
            )
            self.sucesso.emit(f"Produto '{nome}' criado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str, int, str, str, str, str, str, str, str, float, float, float, str, str, float, float)
    def atualizarProduto(self, produto_id: int, nome: str, preco_centavos: int,
                          ncm: str, csosn: str, cfop: str, codigo_interno: str,
                          codigo_barras: str, unidade: str, cest: str,
                          aliquota_icms: float, aliquota_pis: float, aliquota_cofins: float,
                          cst_ibs_cbs: str, c_class_trib: str,
                          aliquota_ibs: float, aliquota_cbs: float):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            self._validar_fiscal(ncm, cfop, csosn, preco_centavos)
            # Dois UPDATEs na mesma transação: ou atualiza tudo, ou nada.
            with transaction(self._conn):
                produtos_repo.atualizar_produto(
                    self._conn, produto_id, nome, preco_centavos, ncm, csosn, cfop,
                    codigo_interno=codigo_interno or None,
                    codigo_barras=codigo_barras or None,
                    unidade=unidade, cest=cest or None,
                    aliquota_icms=aliquota_icms, aliquota_pis=aliquota_pis,
                    aliquota_cofins=aliquota_cofins,
                )
                # Campos IBS/CBS (UPDATE adicional, agora na mesma transação)
                self._conn.execute(
                    """UPDATE produtos SET cst_ibs_cbs = ?, c_class_trib = ?,
                       aliquota_ibs = ?, aliquota_cbs = ? WHERE id = ?""",
                    (cst_ibs_cbs or None, c_class_trib or None,
                     aliquota_ibs, aliquota_cbs, produto_id),
                )
            self.sucesso.emit(f"Produto '{nome}' atualizado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def desativarProduto(self, produto_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.desativar_produto(self._conn, produto_id)
            self.sucesso.emit("Produto desativado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def reativarProduto(self, produto_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            self._conn.execute(
                "UPDATE produtos SET ativo = 1 WHERE id = ?", (produto_id,)
            )
            self.sucesso.emit("Produto reativado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    # ---------- Adicionais ----------

    @Slot(result="QVariant")
    def listarAdicionais(self):
        if self._conn is None:
            return []
        advs = produtos_repo.listar_adicionais(self._conn)
        return [{"id": a.id, "nome": a.nome, "preco": a.preco_centavos,
                 "categoriaId": a.categoria_id or 0} for a in advs]

    @Slot(str, int, int)
    def criarAdicional(self, nome: str, preco_centavos: int, categoria_id: int = 0):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.criar_adicional(
                self._conn, nome, preco_centavos,
                categoria_id=categoria_id or None,
            )
            self.sucesso.emit(f"Adicional '{nome}' criado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def desativarAdicional(self, adicional_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.desativar_adicional(self._conn, adicional_id)
            self.sucesso.emit("Adicional desativado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str, str, int, int)
    def atualizarCategoria(self, categoria_id: int, nome: str, setor: str, ordem: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.atualizar_categoria(
                self._conn, categoria_id, nome, setor, ordem
            )
            self.sucesso.emit("Categoria atualizada")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str, int, int)
    def atualizarAdicional(self, adicional_id: int, nome: str, preco_centavos: int, categoria_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.atualizar_adicional(
                self._conn, adicional_id, nome, preco_centavos,
                categoria_id=categoria_id or None,
            )
            self.sucesso.emit("Adicional atualizado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
