"""ProdutosModel — lista reativa com busca e filtro por categoria. Plano 04."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QModelIndex,
    Qt,
    QTimer,
    Signal,
    Slot,
)
from PySide6.QtQml import QmlElement

from src import config
from src.db.repos import produtos as produtos_repo
from src.domain.dinheiro import formatar_brl

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


class ProdutosRoles:
    ProdutoId = Qt.ItemDataRole.UserRole + 1
    Nome = Qt.ItemDataRole.UserRole + 2
    CodigoInterno = Qt.ItemDataRole.UserRole + 3
    PrecoCentavos = Qt.ItemDataRole.UserRole + 4
    PrecoTexto = Qt.ItemDataRole.UserRole + 5
    CategoriaId = Qt.ItemDataRole.UserRole + 6
    Unidade = Qt.ItemDataRole.UserRole + 7
    CustoCentavos = Qt.ItemDataRole.UserRole + 8
    CustoTexto = Qt.ItemDataRole.UserRole + 9
    MargemPercentual = Qt.ItemDataRole.UserRole + 10
    ControlaEstoque = Qt.ItemDataRole.UserRole + 11
    CodigoBarras = Qt.ItemDataRole.UserRole + 12
    PrecoGrade = Qt.ItemDataRole.UserRole + 13
    FotoPath = Qt.ItemDataRole.UserRole + 14
    Ativo = Qt.ItemDataRole.UserRole + 15
    Ncm = Qt.ItemDataRole.UserRole + 16
    Cest = Qt.ItemDataRole.UserRole + 17
    Cfop = Qt.ItemDataRole.UserRole + 18
    CsosnOuCst = Qt.ItemDataRole.UserRole + 19
    Origem = Qt.ItemDataRole.UserRole + 20
    AliquotaIcms = Qt.ItemDataRole.UserRole + 21
    AliquotaPis = Qt.ItemDataRole.UserRole + 22
    AliquotaCofins = Qt.ItemDataRole.UserRole + 23
    CstIbsCbs = Qt.ItemDataRole.UserRole + 24
    CClassTrib = Qt.ItemDataRole.UserRole + 25
    AliquotaIbs = Qt.ItemDataRole.UserRole + 26
    AliquotaCbs = Qt.ItemDataRole.UserRole + 27
    Estacao = Qt.ItemDataRole.UserRole + 28


@QmlElement
class ProdutosModel(QAbstractListModel):
    buscaChanged = Signal()
    categoriaIdChanged = Signal()
    countChanged = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._itens: list[produtos_repo.Produto] = []
        self._busca = ""
        self._categoria_id = 0  # 0 = todas
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(150)
        self._debounce.timeout.connect(self._recarregar)

    # ---------- Propriedades QML ----------

    @Property(str, notify=buscaChanged)
    def busca(self) -> str:
        return self._busca

    @busca.setter
    def busca(self, valor: str):
        if valor != self._busca:
            self._busca = valor
            self.buscaChanged.emit()
            self._debounce.start()

    @Property(int, notify=categoriaIdChanged)
    def categoriaId(self) -> int:
        return self._categoria_id

    @categoriaId.setter
    def categoriaId(self, valor: int):
        if valor != self._categoria_id:
            self._categoria_id = valor
            self.categoriaIdChanged.emit()
            self._debounce.start()

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._itens)

    # ---------- Qt model interface ----------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008 — padrão Qt
        if parent.isValid():
            return 0
        return len(self._itens)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._itens):
            return None
        item = self._itens[index.row()]
        if role == ProdutosRoles.ProdutoId:
            return item.id
        if role == ProdutosRoles.Nome:
            return item.nome
        if role == ProdutosRoles.CodigoInterno:
            return item.codigo_interno or ""
        if role == ProdutosRoles.PrecoCentavos:
            return item.preco_centavos
        if role == ProdutosRoles.PrecoTexto:
            return formatar_brl(item.preco_centavos)
        if role == ProdutosRoles.CategoriaId:
            return item.categoria_id
        if role == ProdutosRoles.Unidade:
            return item.unidade
        if role == ProdutosRoles.CustoCentavos:
            return item.custo_centavos
        if role == ProdutosRoles.CustoTexto:
            return formatar_brl(item.custo_centavos)
        if role == ProdutosRoles.MargemPercentual:
            if item.preco_centavos > 0 and item.custo_centavos > 0:
                return round((item.preco_centavos - item.custo_centavos) / item.preco_centavos * 100, 1)
            return 0.0
        if role == ProdutosRoles.ControlaEstoque:
            return item.controla_estoque
        if role == ProdutosRoles.CodigoBarras:
            return item.codigo_barras or ""
        if role == ProdutosRoles.PrecoGrade:
            return item.preco_grade_json or ""
        if role == ProdutosRoles.FotoPath:
            if not item.foto_path:
                return ""
            caminho = config.data_dir() / item.foto_path
            return str(caminho) if caminho.exists() else ""
        if role == ProdutosRoles.Ativo:
            return item.ativo
        if role == ProdutosRoles.Ncm:
            return item.ncm
        if role == ProdutosRoles.Cest:
            return item.cest or ""
        if role == ProdutosRoles.Cfop:
            return item.cfop
        if role == ProdutosRoles.CsosnOuCst:
            return item.csosn_ou_cst
        if role == ProdutosRoles.Origem:
            return item.origem
        if role == ProdutosRoles.AliquotaIcms:
            return item.aliquota_icms
        if role == ProdutosRoles.AliquotaPis:
            return item.aliquota_pis
        if role == ProdutosRoles.AliquotaCofins:
            return item.aliquota_cofins
        if role == ProdutosRoles.CstIbsCbs:
            return item.cst_ibs_cbs or ""
        if role == ProdutosRoles.CClassTrib:
            return item.c_class_trib or ""
        if role == ProdutosRoles.AliquotaIbs:
            return item.aliquota_ibs
        if role == ProdutosRoles.AliquotaCbs:
            return item.aliquota_cbs
        if role == ProdutosRoles.Estacao:
            return item.estacao or ""
        if role == Qt.ItemDataRole.DisplayRole:
            return item.nome
        return None

    def roleNames(self) -> dict:
        return {
            ProdutosRoles.ProdutoId: b"produtoId",
            ProdutosRoles.Nome: b"nome",
            ProdutosRoles.CodigoInterno: b"codigoInterno",
            ProdutosRoles.PrecoCentavos: b"precoCentavos",
            ProdutosRoles.PrecoTexto: b"precoTexto",
            ProdutosRoles.CategoriaId: b"categoriaId",
            ProdutosRoles.Unidade: b"unidade",
            ProdutosRoles.CustoCentavos: b"custoCentavos",
            ProdutosRoles.CustoTexto: b"custoTexto",
            ProdutosRoles.MargemPercentual: b"margemPercentual",
            ProdutosRoles.ControlaEstoque: b"controlaEstoque",
            ProdutosRoles.CodigoBarras: b"codigoBarras",
            ProdutosRoles.PrecoGrade: b"precoGrade",
            ProdutosRoles.FotoPath: b"fotoPath",
            ProdutosRoles.Ativo: b"ativo",
            ProdutosRoles.Ncm: b"ncm",
            ProdutosRoles.Cest: b"cest",
            ProdutosRoles.Cfop: b"cfop",
            ProdutosRoles.CsosnOuCst: b"csosnOuCst",
            ProdutosRoles.Origem: b"origem",
            ProdutosRoles.AliquotaIcms: b"aliquotaIcms",
            ProdutosRoles.AliquotaPis: b"aliquotaPis",
            ProdutosRoles.AliquotaCofins: b"aliquotaCofins",
            ProdutosRoles.CstIbsCbs: b"cstIbsCbs",
            ProdutosRoles.CClassTrib: b"cClassTrib",
            ProdutosRoles.AliquotaIbs: b"aliquotaIbs",
            ProdutosRoles.AliquotaCbs: b"aliquotaCbs",
            ProdutosRoles.Estacao: b"estacao",
        }

    # ---------- Slots QML ----------

    @Slot(str, result="QVariant")
    def produtoPorCodigo(self, codigo: str):
        """Busca por código de barras, interno ou match único da busca filtrada.

        Suporta EAN-13 de balança (inicia com '2') e match único para ವೇಗ.
        """
        if not self._conn:
            return None
        codigo_limpo = "".join(c for c in codigo if c.isdigit())

        # 1. Busca exata por codigo_barras ou codigo_interno
        p = produtos_repo.por_codigo_barras(self._conn, codigo_limpo or codigo)
        if p is not None:
            return {
                "produtoId": p.id,
                "nome": p.nome,
                "precoCentavos": p.preco_centavos,
                "unidade": p.unidade,
                "qtd": 1,
                "categoriaId": p.categoria_id,
                # Grade (tamanhos) em JSON: o Enter na busca precisa do mesmo
                # fluxo de seleção de tamanho do clique no card.
                "precoGrade": p.preco_grade_json or "",
            }

        # 2. EAN-13 de balança (inicia com '2', 13 dígitos)
        if len(codigo_limpo) == 13 and codigo_limpo.startswith("2"):
            # Extrai peso (5 dígitos após o '2') e preço (5 dígitos)
            try:
                peso = int(codigo_limpo[1:6]) / 1000  # 3 casas decimais
                preco_total = int(codigo_limpo[6:11])
                # Busca produto pelo prefixo do código (4 primeiros dígitos após '2')
                prefixo = codigo_limpo[1:5]
                produtos = produtos_repo.buscar_produtos(self._conn, prefixo, limite=1)
                if produtos:
                    prod = produtos[0]
                    return {
                        "produtoId": prod.id,
                        "nome": prod.nome,
                        "precoCentavos": preco_total,
                        "unidade": "KG",
                        "qtd": peso,
                        "categoriaId": prod.categoria_id,
                    }
            except (ValueError, IndexError):
                pass

        # 3. Match único da busca filtrada (acelera caixa por teclado)
        if not codigo_limpo and len(codigo) >= 3:
            resultados = produtos_repo.buscar_produtos(self._conn, codigo, limite=2)
            if len(resultados) == 1:
                prod = resultados[0]
                return {
                    "produtoId": prod.id,
                    "nome": prod.nome,
                    "precoCentavos": prod.preco_centavos,
                    "unidade": prod.unidade,
                    "qtd": 1,
                    "categoriaId": prod.categoria_id,
                }

        # 4. Fallback: busca nos itens atualmente filtrados
        for item in self._itens:
            if item.codigo_interno == codigo:
                return {
                    "produtoId": item.id,
                    "nome": item.nome,
                    "precoCentavos": item.preco_centavos,
                    "unidade": item.unidade,
                    "qtd": 1,
                    "categoriaId": item.categoria_id,
                }
        return None

    @Slot(result="QVariant")
    def listarCategorias(self):
        """Retorna lista de categorias para filtro na tela de venda."""
        if not self._conn:
            return []
        rows = self._conn.execute("SELECT id, nome FROM categorias ORDER BY ordem, nome").fetchall()
        cats = [{"id": 0, "nome": "Todas"}]
        for r in rows:
            cats.append({"id": r["id"], "nome": r["nome"]})
        return cats

    @Slot()
    def refresh(self):
        self._recarregar()

    # ---------- Interno ----------

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._recarregar()

    def _recarregar(self):
        if self._conn is None:
            return
        self.beginResetModel()
        if self._busca:
            self._itens = produtos_repo.buscar_produtos(
                self._conn,
                self._busca,
                categoria_id=self._categoria_id or None,
            )
        else:
            self._itens = produtos_repo.listar_produtos(
                self._conn,
                categoria_id=self._categoria_id or None,
            )
        self.endResetModel()
        self.countChanged.emit()
