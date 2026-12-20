"""CadastrosController — gestão de produtos, categorias e adicionais. Plano 03/11."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.database import transaction
from src.db.repos import auditoria as auditoria_repo
from src.db.repos import produtos as produtos_repo
from src.domain import seguranca as seg
from src.domain.dinheiro import parse_brl
from src.domain.erros import (
    DuplicateError,
    RegraDeNegocioError,
    ResourceNotFoundError,
    ValidationError,
)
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
        seg.exigir_papel(acao, self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    # ---------- Categorias ----------

    @Slot(result="QVariant")
    def listarCategorias(self):
        if self._conn is None:
            return []
        cats = produtos_repo.listar_categorias(self._conn)
        return [{"id": c.id, "nome": c.nome, "setor": c.setor_impressao, "ordem": c.ordem} for c in cats]

    @Slot(str, result=int)
    def parseDinheiro(self, texto: str) -> int:
        """Texto digitado (ex.: '1.234,56') em centavos; 0 se vazio ou inválido.

        O QML não converte dinheiro: a regra de parse é ``dinheiro.parse_brl``.
        """
        try:
            return parse_brl(texto or "")
        except ValueError:
            return 0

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
        # Erros inline por campo (BaseViewModel.fieldError) + mensagem geral.
        self.clear_field_errors()
        if not ncm or not ncm.isdigit() or len(ncm) != 8:
            self.set_field_error("ncm", "NCM deve ter exatamente 8 dígitos numéricos")
            raise RegraDeNegocioError("NCM deve ter exatamente 8 dígitos numéricos")
        if not cfop or not cfop.isdigit() or len(cfop) != 4:
            self.set_field_error("cfop", "CFOP deve ter exatamente 4 dígitos numéricos")
            raise RegraDeNegocioError("CFOP deve ter exatamente 4 dígitos numéricos")
        if not csosn or not csosn.isdigit() or len(csosn) not in (2, 3):
            self.set_field_error("csosn", "CSOSN/CST deve ter 2 ou 3 dígitos")
            raise RegraDeNegocioError("CSOSN/CST deve ter 2 ou 3 dígitos")
        # Regime do emitente: Simples -> CSOSN (3), Normal -> CST (2)
        try:
            from src.db.repos import config_emitente as config_repo
            from src.domain.validacao_fiscal import sugerir_tributacao, validar_csosn_cst

            crt = config_repo.obter(self._conn).crt if self._conn is not None else 1
            validar_csosn_cst(csosn, crt)
        except Exception as e:
            from src.domain.erros import ValidationError as _VE

            if isinstance(e, _VE):
                sug = sugerir_tributacao(crt) if self._conn is not None else "102"
                self.set_field_error("csosn", f"{e} (sugerido p/ o regime: {sug})")
                raise RegraDeNegocioError(str(e)) from e
            raise
        if preco_centavos <= 0:
            self.set_field_error("preco", "Preço deve ser maior que zero")
            raise RegraDeNegocioError("Preço deve ser maior que zero")

    @Slot(
        int,
        str,
        int,
        str,
        str,
        str,
        str,
        str,
        str,
        str,
        float,
        float,
        float,
        str,
        str,
        float,
        float,
        str,
        str,
        result=int,
    )
    def criarProduto(
        self,
        categoria_id: int,
        nome: str,
        preco_centavos: int,
        ncm: str,
        csosn: str,
        cfop: str,
        codigo_interno: str,
        codigo_barras: str,
        unidade: str,
        cest: str,
        aliquota_icms: float,
        aliquota_pis: float,
        aliquota_cofins: float,
        cst_ibs_cbs: str,
        c_class_trib: str,
        aliquota_ibs: float,
        aliquota_cbs: float,
        grade_json: str = "",
        estacao: str = "",
    ) -> int:
        """Cria produto; retorna o id novo (0 em falha) p/ a UI gravar a foto."""
        if self._conn is None:
            return 0
        try:
            self._verificar("gerenciar_cadastros")
            self._validar_fiscal(ncm, cfop, csosn, preco_centavos)
            novo_id = produtos_repo.criar_produto(
                self._conn,
                categoria_id,
                nome,
                preco_centavos,
                ncm,
                csosn,
                codigo_interno=codigo_interno or None,
                codigo_barras=codigo_barras or None,
                unidade=unidade,
                cfop=cfop,
                cest=cest or None,
                aliquota_icms=aliquota_icms,
                aliquota_pis=aliquota_pis,
                aliquota_cofins=aliquota_cofins,
                cst_ibs_cbs=cst_ibs_cbs or None,
                c_class_trib=c_class_trib or None,
                aliquota_ibs=aliquota_ibs,
                aliquota_cbs=aliquota_cbs,
                estacao=estacao or None,
            )
            if grade_json and grade_json.strip():
                produtos_repo.definir_grade_preco(self._conn, novo_id, grade_json)
            self.sucesso.emit(f"Produto '{nome}' criado")
            self.cadastrosAlterados.emit()
            return novo_id
        except (RegraDeNegocioError, DuplicateError, ValidationError) as e:
            self.erro.emit(str(e))
            return 0

    @Slot(int, str, int, str, str, str, str, str, str, str, float, float, float, str, str, float, float, str, str)
    def atualizarProduto(
        self,
        produto_id: int,
        nome: str,
        preco_centavos: int,
        ncm: str,
        csosn: str,
        cfop: str,
        codigo_interno: str,
        codigo_barras: str,
        unidade: str,
        cest: str,
        aliquota_icms: float,
        aliquota_pis: float,
        aliquota_cofins: float,
        cst_ibs_cbs: str,
        c_class_trib: str,
        aliquota_ibs: float,
        aliquota_cbs: float,
        grade_json: str = "",
        estacao: str = "",
    ):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            self._validar_fiscal(ncm, cfop, csosn, preco_centavos)
            # Dois UPDATEs na mesma transação: ou atualiza tudo, ou nada.
            with transaction(self._conn):
                produtos_repo.atualizar_produto(
                    self._conn,
                    produto_id,
                    nome,
                    preco_centavos,
                    ncm,
                    csosn,
                    cfop,
                    codigo_interno=codigo_interno or None,
                    codigo_barras=codigo_barras or None,
                    unidade=unidade,
                    cest=cest or None,
                    aliquota_icms=aliquota_icms,
                    aliquota_pis=aliquota_pis,
                    aliquota_cofins=aliquota_cofins,
                    estacao=estacao,  # "" limpa a estação (volta ao setor da categoria)
                )
                # Campos IBS/CBS (UPDATE adicional, agora na mesma transação)
                self._conn.execute(
                    """UPDATE produtos SET cst_ibs_cbs = ?, c_class_trib = ?,
                       aliquota_ibs = ?, aliquota_cbs = ? WHERE id = ?""",
                    (cst_ibs_cbs or None, c_class_trib or None, aliquota_ibs, aliquota_cbs, produto_id),
                )
                produtos_repo.definir_grade_preco(self._conn, produto_id, grade_json.strip() or None)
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
            self._conn.execute("UPDATE produtos SET ativo = 1 WHERE id = ?", (produto_id,))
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
        return [
            {
                "id": a.id,
                "nome": a.nome,
                "preco": a.preco_centavos,
                "categoriaId": a.categoria_id or 0,
                "grupoId": a.grupo_id or 0,
            }
            for a in advs
        ]

    @Slot(str, int, int)
    def criarAdicional(self, nome: str, preco_centavos: int, categoria_id: int = 0):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.criar_adicional(
                self._conn,
                nome,
                preco_centavos,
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
            produtos_repo.atualizar_categoria(self._conn, categoria_id, nome, setor, ordem)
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
                self._conn,
                adicional_id,
                nome,
                preco_centavos,
                categoria_id=categoria_id or None,
            )
            self.sucesso.emit("Adicional atualizado")
            self.cadastrosAlterados.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    # ---------- Grade de preço, foto e grupos de modificadores (M1) ----------


    @Slot(int, str)
    def definirFotoProduto(self, produto_id: int, caminho_arquivo: str):
        """Copia/redimensiona a foto do produto (WebP ≤512px em photos/)."""
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            from src.services import foto_service

            caminho = caminho_arquivo.removeprefix("file://")
            foto_service.salvar_foto_produto(self._conn, produto_id, caminho)
            self.sucesso.emit("Foto do produto salva")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(result="QVariant")
    def listarGruposModificadores(self):
        if self._conn is None:
            return []
        return [
            {"id": g.id, "nome": g.nome, "minSelect": g.min_select, "maxSelect": g.max_select, "freeQty": g.free_qty}
            for g in produtos_repo.listar_grupos_modificadores(self._conn)
        ]

    @Slot(str, int, int, int)
    def criarGrupoModificador(self, nome: str, min_select: int, max_select: int, free_qty: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.criar_grupo_modificador(self._conn, nome, min_select, max_select, free_qty)
            self.sucesso.emit(f"Grupo '{nome}' criado")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, DuplicateError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(int, int, result="QVariant")
    def listarAdicionaisDoProduto(self, produto_id: int):
        """Adicionais ofertáveis do produto (grupos vinculados ou categoria)."""
        if self._conn is None:
            return []
        return [
            {
                "id": a.id,
                "nome": a.nome,
                "preco": a.preco_centavos,
                "categoriaId": a.categoria_id or 0,
                "grupoId": a.grupo_id or 0,
            }
            for a in produtos_repo.listar_adicionais_do_produto(self._conn, produto_id)
        ]

    @Slot(int, int)
    def desvincularGrupoProduto(self, produto_id: int, grupo_id: int):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.desvincular_grupo_produto(self._conn, produto_id, grupo_id)
            self.sucesso.emit("Grupo desvinculado do produto")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(int, int, int)
    def vincularGrupoProduto(self, produto_id: int, grupo_id: int, ordem: int = 0):
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.vincular_grupo_produto(self._conn, produto_id, grupo_id, ordem)
            self.sucesso.emit("Grupo vinculado ao produto")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(int, result="QVariant")
    def listarGruposDoProduto(self, produto_id: int):
        if self._conn is None:
            return []
        return produtos_repo.listar_grupos_do_produto(self._conn, produto_id)

    @Slot(int, int)
    def atribuirAdicionalGrupo(self, adicional_id: int, grupo_id: int):
        """grupo_id -1 = nenhum grupo."""
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.atribuir_adicional_grupo(self._conn, adicional_id, grupo_id if grupo_id >= 0 else None)
            self.sucesso.emit("Adicional atualizado")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, ResourceNotFoundError, ValidationError) as e:
            self.erro.emit(str(e))

    @Slot(list)
    def reordenarCategorias(self, ids_em_ordem: list):
        """Reordena categorias (drag-and-drop da retaguarda)."""
        if self._conn is None:
            return
        try:
            self._verificar("gerenciar_cadastros")
            produtos_repo.reordenar_categorias(self._conn, [int(i) for i in ids_em_ordem])
            self.sucesso.emit("Categorias reordenadas")
            self.cadastrosAlterados.emit()
        except (RegraDeNegocioError, ValidationError, ValueError) as e:
            self.erro.emit(str(e))
