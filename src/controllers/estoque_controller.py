"""EstoqueController — gerencia insumos, ficha técnica e Movimentações."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import auditoria as auditoria_repo
from src.db.repos import estoque_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError, ValidationError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class EstoqueController(BaseViewModel):
    erro = Signal(str)
    sucesso = Signal(str)
    estoqueAlterado = Signal()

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

    def _exigir(self) -> None:
        """Escritas de estoque exigem papel admin/caixa (antes: nenhum check)."""
        seg.exigir_papel("gerenciar_estoque", self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, "gerenciar_estoque")

    @Slot(str, str, str, str, int)
    def criarInsumo(self, nome: str, unidade: str, estoque_inicial: str, estoque_minimo: str, custo: int):
        if self._conn is None:
            return
        try:
            self._exigir()
            estoque_repo.criar_insumo(
                self._conn,
                nome=nome,
                unidade=unidade or "UN",
                estoque_atual=float(estoque_inicial or 0),
                estoque_minimo=float(estoque_minimo or 0),
                custo_medio_centavos=custo,
            )
            self.estoqueAlterado.emit()
            self.sucesso.emit(f"Insumo '{nome}' criado")
        except (ValidationError, RegraDeNegocioError, ValueError) as e:
            self.erro.emit(str(e))

    @Slot(result="QVariant")
    def listarInsumos(self):
        if self._conn is None:
            return []
        insumos = estoque_repo.listar_insumos(self._conn)
        return [
            {
                "id": i.id,
                "nome": i.nome,
                "unidade": i.unidade,
                "estoque_atual": i.estoque_atual,
                "estoque_minimo": i.estoque_minimo,
                "custo_medio": i.custo_medio_centavos / 100,
                "abaixo_minimo": i.estoque_atual <= i.estoque_minimo,
            }
            for i in insumos
        ]

    @Slot(result="QVariant")
    def listarAbaixoMinimo(self):
        if self._conn is None:
            return []
        insumos = estoque_repo.insumos_abaixo_minimo(self._conn)
        return [
            {
                "id": i.id,
                "nome": i.nome,
                "estoque_atual": i.estoque_atual,
                "estoque_minimo": i.estoque_minimo,
                "unidade": i.unidade,
            }
            for i in insumos
        ]

    @Slot(int, str, str, str)
    def definirFichaTecnica(self, produto_id: int, insumo_id: str, quantidade: str, fator_perda: str):
        if self._conn is None:
            return
        try:
            self._exigir()
            itens = [
                {
                    "insumo_id": int(insumo_id),
                    "quantidade": float(quantidade),
                    "fator_perda_pct": float(fator_perda or 0),
                }
            ]
            estoque_repo.definir_ficha_tecnica(self._conn, produto_id, itens)
            self.estoqueAlterado.emit()
            self.sucesso.emit("Ficha técnica definida")
        except (ValidationError, RegraDeNegocioError, ValueError) as e:
            self.erro.emit(str(e))

    @Slot(int, result="QVariant")
    def obterFichaTecnica(self, produto_id: int):
        if self._conn is None:
            return []
        ficha = estoque_repo.obter_ficha_tecnica(self._conn, produto_id)
        return [
            {"insumo_id": f.insumo_id, "quantidade": f.quantidade, "fator_perda_pct": f.fator_perda_pct} for f in ficha
        ]

    @Slot(int, str, str, str)
    def registrarMovimentacao(self, insumo_id: int, tipo: str, quantidade: str, motivo: str):
        if self._conn is None:
            return
        try:
            self._exigir()
            estoque_repo.registrar_movimentacao(
                self._conn,
                insumo_id,
                tipo,
                float(quantidade or 0),
                usuario_id=self._usuario_atual_id,
                motivo=motivo or None,
            )
            self.estoqueAlterado.emit()
            self.sucesso.emit("Movimentação registrada")
        except (ValidationError, RegraDeNegocioError, ValueError) as e:
            self.erro.emit(str(e))

    @Slot(int, result="QVariant")
    def listarMovimentacoes(self, insumo_id: int):
        if self._conn is None:
            return []
        movs = estoque_repo.listar_movimentacoes(self._conn, insumo_id, limite=50)
        return [
            {"tipo": m.tipo, "quantidade": m.quantidade, "motivo": m.motivo or "", "criado_em": m.criado_em}
            for m in movs
        ]

    @Slot(str, int, result="QVariant")
    def importarXmlCompra(self, caminho_xml: str, usuario_id: int):
        """Importa XML de NF-e de compra e dá entrada no estoque."""
        if self._conn is None:
            return None
        try:
            self._exigir()
            from pathlib import Path

            from src.services import importador_nfe_compra

            xml_path = Path(caminho_xml)
            if not xml_path.exists():
                self.erro.emit(f"Arquivo não encontrado: {caminho_xml}")
                return None
            # Carega mapeamentos do fornecedor após parse
            dados = importador_nfe_compra.parse_xml_nfe(xml_path)
            mapeamentos = importador_nfe_compra.listar_mapeamentos(self._conn, dados.fornecedor_cnpj)
            compra_id = importador_nfe_compra.importar_compra(self._conn, xml_path, usuario_id, mapeamentos)
            self.estoqueAlterado.emit()
            self.sucesso.emit(f"Compra importada (ID {compra_id})")
            return {
                "compra_id": compra_id,
                "chave": dados.chave_nfe,
                "fornecedor": dados.fornecedor_nome,
                "valor_total": dados.valor_total_centavos / 100,
            }
        except (ValidationError, RegraDeNegocioError) as e:
            self.erro.emit(str(e))
            return None
        except Exception as e:
            self.erro.emit(f"Falha ao importar XML: {e}")
            return None

    @Slot(str, str, int, float)
    def salvarMapeamento(self, fornecedor_cnpj: str, codigo_fornecedor: str, insumo_id: int, fator_conversao: float):
        """Salva mapeamento fornecedor_cnpj + cProd -> insumo_id + fator."""
        if self._conn is None:
            return
        try:
            self._exigir()
            from src.services import importador_nfe_compra

            importador_nfe_compra.salvar_mapeamento(
                self._conn,
                fornecedor_cnpj,
                codigo_fornecedor,
                insumo_id,
                fator_conversao,
            )
            self.sucesso.emit("Mapeamento salvo")
        except Exception as e:
            self.erro.emit(f"Falha ao salvar mapeamento: {e}")
