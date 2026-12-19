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
        }

    # ---------- Slots QML ----------

    @Slot(str, result="QVariant")
    def produtoPorCodigo(self, codigo: str):
        """Busca exata por código de barras ou interno (leitor de código)."""
        if not self._conn:
            return None
        p = produtos_repo.por_codigo_barras(self._conn, codigo)
        if p is not None:
            return {"produtoId": p.id, "nome": p.nome, "precoCentavos": p.preco_centavos}
        for item in self._itens:
            if item.codigo_interno == codigo:
                return {"produtoId": item.id, "nome": item.nome,
                        "precoCentavos": item.preco_centavos}
        return None

    @Slot(result="QVariant")
    def listarCategorias(self):
        """Retorna lista de categorias para filtro na tela de venda."""
        if not self._conn:
            return []
        rows = self._conn.execute(
            "SELECT id, nome FROM categorias ORDER BY ordem, nome"
        ).fetchall()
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
                self._conn, self._busca,
                categoria_id=self._categoria_id or None,
            )
        else:
            self._itens = produtos_repo.listar_produtos(
                self._conn,
                categoria_id=self._categoria_id or None,
            )
        self.endResetModel()
        self.countChanged.emit()
