"""CarrinhoModel — itens da venda atual com totais reativos. Plano 04/05."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from decimal import Decimal

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, Qt, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.database import transaction
from src.db.repos import pedidos as pedidos_repo
from src.domain import totais as totais_mod
from src.domain.adicionais import diff_adicionais
from src.domain.dinheiro import formatar_brl
from src.domain.erros import RegraDeNegocioError
from src.domain.totais import ItemCalc

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


class CarrinhoRoles:
    ProdutoId = Qt.ItemDataRole.UserRole + 1
    Nome = Qt.ItemDataRole.UserRole + 2
    Qtd = Qt.ItemDataRole.UserRole + 3
    PrecoUnitCentavos = Qt.ItemDataRole.UserRole + 4
    PrecoUnitTexto = Qt.ItemDataRole.UserRole + 5
    SubtotalCentavos = Qt.ItemDataRole.UserRole + 6
    SubtotalTexto = Qt.ItemDataRole.UserRole + 7
    Observacao = Qt.ItemDataRole.UserRole + 8
    Adicionais = Qt.ItemDataRole.UserRole + 9
    EnviadoCozinha = Qt.ItemDataRole.UserRole + 10
    ItemId = Qt.ItemDataRole.UserRole + 11
    DescontoCentavos = Qt.ItemDataRole.UserRole + 12
    DescontoTexto = Qt.ItemDataRole.UserRole + 13
    Unidade = Qt.ItemDataRole.UserRole + 14


@dataclass
class CarrinhoItem:
    produto_id: int
    nome: str
    qtd: Decimal = Decimal(1)
    preco_unit_centavos: int = 0
    desconto_centavos: int = 0
    observacao: str = ""
    adicionais: list[dict] = field(default_factory=list)
    enviado_cozinha: bool = False
    item_id: int | None = None  # ID no banco, None se ainda não persistido

    def total_item(self) -> int:
        return totais_mod.total_item(
            ItemCalc(
                qtd=self.qtd,
                preco_unit=self.preco_unit_centavos,
                desconto=self.desconto_centavos,
                adicionais=tuple(a["precoCentavos"] for a in self.adicionais),
            )
        )


@QmlElement
class CarrinhoModel(QAbstractListModel):
    totaisAlterados = Signal()
    pedidoCriado = Signal(int)  # emitido quando pedido_id é criado pela primeira vez
    erroOcorrido = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._itens: list[CarrinhoItem] = []
        self._pedido_id: int | None = None
        self._toques = 0  # instrumentação V-5: contador de toques por pedido (debug)
        self._desconto_total = 0
        self._taxa_servico_pct = None
        self._totais = totais_mod.Totais(subtotal=0, desconto=0, taxa_servico=0, total=0)

    # ---------- Propriedades QML (totais) ----------

    @Property(int, notify=totaisAlterados)
    def subtotalCentavos(self) -> int:
        return self._totais.subtotal

    @Property(str, notify=totaisAlterados)
    def subtotalTexto(self) -> str:
        return formatar_brl(self._totais.subtotal)

    @Property(int, notify=totaisAlterados)
    def descontoCentavos(self) -> int:
        return self._totais.desconto

    @Property(str, notify=totaisAlterados)
    def descontoTexto(self) -> str:
        return formatar_brl(self._totais.desconto)

    @Property(int, notify=totaisAlterados)
    def taxaServicoCentavos(self) -> int:
        return self._totais.taxa_servico

    @Property(str, notify=totaisAlterados)
    def taxaServicoTexto(self) -> str:
        return formatar_brl(self._totais.taxa_servico)

    @Property(int, notify=totaisAlterados)
    def totalCentavos(self) -> int:
        return self._totais.total

    @Property(str, notify=totaisAlterados)
    def totalTexto(self) -> str:
        return formatar_brl(self._totais.total)

    @Property(int, notify=pedidoCriado)
    def pedidoId(self) -> int | None:
        return self._pedido_id

    @Property(int, notify=totaisAlterados)
    def totalItens(self) -> int:
        return len(self._itens)

    @Property(int, notify=totaisAlterados)
    def itensPendentesCozinha(self) -> int:
        return sum(1 for i in self._itens if not i.enviado_cozinha)

    @Property(bool, notify=totaisAlterados)
    def taxaServicoAtiva(self) -> bool:
        return self._taxa_servico_pct is not None

    @Property(int, notify=totaisAlterados)
    def descontoItemTotalCentavos(self) -> int:
        return sum(i.desconto_centavos for i in self._itens)

    # ---------- Qt model interface ----------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008 — padrão Qt
        if parent.isValid():
            return 0
        return len(self._itens)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._itens):
            return None
        item = self._itens[index.row()]
        if role == CarrinhoRoles.ProdutoId:
            return item.produto_id
        if role == CarrinhoRoles.Nome:
            return item.nome
        if role == CarrinhoRoles.Qtd:
            return float(item.qtd)
        if role == CarrinhoRoles.PrecoUnitCentavos:
            return item.preco_unit_centavos
        if role == CarrinhoRoles.PrecoUnitTexto:
            return formatar_brl(item.preco_unit_centavos)
        if role == CarrinhoRoles.SubtotalCentavos:
            return item.total_item()
        if role == CarrinhoRoles.SubtotalTexto:
            return formatar_brl(item.total_item())
        if role == CarrinhoRoles.Observacao:
            return item.observacao
        if role == CarrinhoRoles.Adicionais:
            return [dict(a) for a in item.adicionais]
        if role == CarrinhoRoles.EnviadoCozinha:
            return item.enviado_cozinha
        if role == CarrinhoRoles.ItemId:
            return item.item_id if item.item_id is not None else -1
        if role == CarrinhoRoles.DescontoCentavos:
            return item.desconto_centavos
        if role == CarrinhoRoles.DescontoTexto:
            return formatar_brl(item.desconto_centavos)
        if role == CarrinhoRoles.Unidade:
            if self._conn is not None:
                from src.db.repos import produtos as produtos_repo

                try:
                    p = produtos_repo.obter_produto(self._conn, item.produto_id)
                    return p.unidade
                except Exception:
                    return "UN"
            return "UN"
        if role == Qt.ItemDataRole.DisplayRole:
            return item.nome
        return None

    def roleNames(self) -> dict:
        return {
            CarrinhoRoles.ProdutoId: b"produtoId",
            CarrinhoRoles.Nome: b"nome",
            CarrinhoRoles.Qtd: b"qtd",
            CarrinhoRoles.PrecoUnitCentavos: b"precoUnitCentavos",
            CarrinhoRoles.PrecoUnitTexto: b"precoUnitTexto",
            CarrinhoRoles.SubtotalCentavos: b"subtotalCentavos",
            CarrinhoRoles.SubtotalTexto: b"subtotalTexto",
            CarrinhoRoles.Observacao: b"observacao",
            CarrinhoRoles.Adicionais: b"adicionais",
            CarrinhoRoles.EnviadoCozinha: b"enviadoCozinha",
            CarrinhoRoles.ItemId: b"itemId",
            CarrinhoRoles.DescontoCentavos: b"descontoCentavos",
            CarrinhoRoles.DescontoTexto: b"descontoTexto",
            CarrinhoRoles.Unidade: b"unidade",
        }

    # ---------- Slots QML ----------

    @Slot(int, float)
    def adicionar(self, produto_id: int, qtd: float = 1.0):
        if self._conn is None:
            return
        self._registrar_toque()
        from src.db.repos import produtos as produtos_repo

        p = produtos_repo.obter_produto(self._conn, produto_id)
        # Se já existe item com mesmo produto/preço, obs vazia e não enviado, incrementa
        for i, item in enumerate(self._itens):
            if (
                item.produto_id == produto_id
                and not item.observacao
                and not item.enviado_cozinha
                and item.preco_unit_centavos == p.preco_centavos
            ):
                self.alterarQuantidade(i, float(item.qtd + Decimal(str(qtd))))
                return
        novo = CarrinhoItem(
            produto_id=p.id,
            nome=p.nome,
            qtd=Decimal(str(qtd)),
            preco_unit_centavos=p.preco_centavos,
        )
        self.beginInsertRows(QModelIndex(), len(self._itens), len(self._itens))
        self._itens.append(novo)
        self.endInsertRows()
        self._recalcular_e_persistir()

    def _registrar_toque(self):
        self._toques += 1
        import logging

        logging.getLogger("kpdv").debug(f"toque de venda #{self._toques} (pedido={self._pedido_id})")

    @Slot(int, int, str)
    def adicionarMeioAMeio(self, produto_a: int, produto_b: int, chave: str = ""):
        """Pizza meio a meio: preço = maior metade (grade), item único ½+½."""
        if self._conn is None:
            return
        try:
            self._adicionar_meio_a_meio(produto_a, produto_b, chave)
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))

    def _adicionar_meio_a_meio(self, produto_a: int, produto_b: int, chave: str = ""):
        from src.db.repos import produtos as produtos_repo
        from src.domain.pricing import preco_meio_a_meio

        pa = produtos_repo.obter_produto(self._conn, produto_a)
        pb = produtos_repo.obter_produto(self._conn, produto_b)
        preco = preco_meio_a_meio(
            produtos_repo.preco_da_grade(pa, chave or None),
            produtos_repo.preco_da_grade(pb, chave or None),
        )
        novo = CarrinhoItem(
            produto_id=pa.id,
            nome=f"1/2 {pa.nome} + 1/2 {pb.nome}",
            qtd=Decimal(1),
            preco_unit_centavos=preco,
        )
        self.beginInsertRows(QModelIndex(), len(self._itens), len(self._itens))
        self._itens.append(novo)
        self.endInsertRows()
        self._registrar_toque()
        self._recalcular_e_persistir()

    @Slot(int, float, str)
    def adicionarComGrade(self, produto_id: int, qtd: float = 1.0, chave: str = ""):
        """Adiciona pela chave da grade (P/M/G…): o preço vem da grade do produto."""
        if self._conn is None:
            return
        try:
            self._adicionar_com_grade(produto_id, qtd, chave)
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))

    def _adicionar_com_grade(self, produto_id: int, qtd: float = 1.0, chave: str = ""):
        from src.db.repos import produtos as produtos_repo

        p = produtos_repo.obter_produto(self._conn, produto_id)
        preco = produtos_repo.preco_da_grade(p, chave or None)
        novo = CarrinhoItem(
            produto_id=p.id,
            nome=f"{p.nome} ({chave})" if chave else p.nome,
            qtd=Decimal(str(qtd)),
            preco_unit_centavos=preco,
        )
        self.beginInsertRows(QModelIndex(), len(self._itens), len(self._itens))
        self._itens.append(novo)
        self.endInsertRows()
        self._registrar_toque()
        self._recalcular_e_persistir()

    @Slot(int)
    def remover(self, row: int):
        if row < 0 or row >= len(self._itens):
            return
        item = self._itens[row]
        if item.enviado_cozinha:
            self._cancelar_item_enviado(row, "removido do carrinho")
            return
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._itens[row]
        self.endRemoveRows()
        self._recalcular_e_persistir()

    @Slot(int, float)
    def alterarQuantidade(self, row: int, qtd: float):
        if row < 0 or row >= len(self._itens):
            return
        item = self._itens[row]
        if item.enviado_cozinha:
            self._cancelar_item_enviado(row, "quantidade alterada após envio")
            return
        if qtd <= 0:
            self.remover(row)
            return
        item.qtd = Decimal(str(qtd))
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx)
        self._recalcular_e_persistir()

    @Slot(int, int)
    def aplicarDescontoItem(self, row: int, centavos: int):
        if row < 0 or row >= len(self._itens):
            return
        self._itens[row].desconto_centavos = centavos
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx)
        self._recalcular_e_persistir()

    @Slot(int, str)
    def definirObservacao(self, row: int, texto: str):
        if row < 0 or row >= len(self._itens):
            return
        self._itens[row].observacao = texto
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx)
        self._recalcular_e_persistir()

    @Slot(int, int, result=bool)
    def temAdicional(self, row: int, adicional_id: int) -> bool:
        if row < 0 or row >= len(self._itens):
            return False
        return any(a.get("adicionalId") == adicional_id for a in self._itens[row].adicionais)

    @Slot(int, int)
    def removerAdicional(self, row: int, adicional_id: int):
        if row < 0 or row >= len(self._itens):
            return
        item = self._itens[row]
        item.adicionais = [a for a in item.adicionais if a.get("adicionalId") != adicional_id]
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx)
        self._recalcular_e_persistir()

    @Slot(int, "QVariantList")
    def aplicarAdicionaisSelecionados(self, row: int, marcados: list):
        """Aplica a seleção do diálogo: a regra de diff fica no domínio."""
        if row < 0 or row >= len(self._itens) or self._conn is None:
            return
        from src.db.repos import produtos as produtos_repo

        item = self._itens[row]
        ofertaveis = {a.id: a for a in produtos_repo.listar_adicionais_do_produto(self._conn, item.produto_id)}
        presentes = [a.get("adicionalId") for a in item.adicionais]
        adicionar, remover = diff_adicionais(
            presentes=[p for p in presentes if p is not None],
            marcados=[int(m) for m in marcados],
            ofertaveis=ofertaveis.keys(),
        )
        if not adicionar and not remover:
            return
        item.adicionais = [a for a in item.adicionais if a.get("adicionalId") not in remover]
        for aid in adicionar:
            adv = ofertaveis[aid]
            item.adicionais.append({"adicionalId": adv.id, "nome": adv.nome, "precoCentavos": adv.preco_centavos})
        idx = self.index(row, 0)
        self.dataChanged.emit(idx, idx)
        self._recalcular_e_persistir()

    @Slot(int, int)
    def adicionarAdicional(self, row: int, adicional_id: int):
        if row < 0 or row >= len(self._itens) or self._conn is None:
            return
        from src.db.repos import produtos as produtos_repo

        for adv in produtos_repo.listar_adicionais(self._conn):
            if adv.id == adicional_id:
                self._itens[row].adicionais.append(
                    {
                        "adicionalId": adv.id,
                        "nome": adv.nome,
                        "precoCentavos": adv.preco_centavos,
                    }
                )
                idx = self.index(row, 0)
                self.dataChanged.emit(idx, idx)
                self._recalcular_e_persistir()
                return

    @Slot()
    def limpar(self):
        self.beginResetModel()
        self._itens.clear()
        self._pedido_id = None
        self.endResetModel()
        self._recalcular_e_persistir()

    @Slot(int)
    def carregarPedido(self, pedido_id: int):
        if self._conn is None:
            return
        pedido = pedidos_repo.obter_pedido(self._conn, pedido_id)
        self.beginResetModel()
        self._itens.clear()
        self._pedido_id = pedido_id
        for it in pedido.itens:
            if it.cancelado_em:
                continue
            self._itens.append(
                CarrinhoItem(
                    produto_id=it.produto_id,
                    nome=it.nome_produto,
                    qtd=it.quantidade,
                    preco_unit_centavos=it.preco_unitario_centavos,
                    desconto_centavos=it.desconto_centavos,
                    observacao=it.observacao or "",
                    adicionais=[
                        {"adicionalId": a.get("adicional_id"), "nome": a["nome"], "precoCentavos": a["preco_centavos"]}
                        for a in it.adicionais
                    ],
                    enviado_cozinha=it.impresso_cozinha,
                    item_id=it.id,
                )
            )
        self.endResetModel()
        self._desconto_total = pedido.desconto_centavos
        # Restaura a taxa de serviço salva (antes era perdida ao recarregar).
        row_taxa = self._conn.execute("SELECT taxa_servico_pct FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        pct = float(row_taxa["taxa_servico_pct"] or 0) if row_taxa else 0
        self._taxa_servico_pct = pct if pct else None
        self._recalcular_totais()

    @Slot()
    def enviarParaCozinha(self):
        """Legado: o envio real (KOT na fila) é do PdvController.

        Este slot só ressincroniza as flags visuais a partir do banco —
        marcar enviado aqui sem enfileirar KOT era o bug que deixava a
        cozinha sem a comanda quando o botão chamava o modelo.
        """
        if self._conn is None or self._pedido_id is None:
            return
        self.carregarPedido(self._pedido_id)

    @Slot(int, result=int)
    def obterItemId(self, row: int) -> int:
        if row < 0 or row >= len(self._itens):
            return -1
        item = self._itens[row]
        return item.item_id if item.item_id is not None else -1

    @Slot(int, result=float)
    def quantidadeProduto(self, produto_id: int) -> float:
        total = Decimal(0)
        for item in self._itens:
            if item.produto_id == produto_id:
                total += item.qtd
        return float(total)

    @Slot(int)
    def removerPorItemId(self, item_id: int):
        """Remove item da lista local APÓS confirmação do backend."""
        for i, item in enumerate(self._itens):
            if item.item_id == item_id:
                self.beginRemoveRows(QModelIndex(), i, i)
                del self._itens[i]
                self.endRemoveRows()
                self._recalcular_e_persistir()
                return

    @Slot(int, result="QVariant")
    def adicionaisDoItem(self, row: int):
        if row < 0 or row >= len(self._itens):
            return []
        return [
            {
                "id": a.get("adicionalId"),
                "nome": a.get("nome", ""),
                "precoCentavos": a.get("precoCentavos", 0),
                "precoTexto": formatar_brl(a.get("precoCentavos", 0)),
            }
            for a in self._itens[row].adicionais
        ]

    @Slot(int, result=int)
    def descontoItemCentavos(self, row: int) -> int:
        if row < 0 or row >= len(self._itens):
            return 0
        return self._itens[row].desconto_centavos

    # ---------- Interno ----------

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    def definirDescontoTotal(self, centavos: int):
        self._desconto_total = centavos
        self._recalcular_e_persistir()

    def alternarTaxaServico(self, ativo: bool):
        if ativo and self._conn is not None:
            from src.db.repos import parametros as parametros_repo

            self._taxa_servico_pct = parametros_repo.obter_int(self._conn, "taxa_servico_percentual", 10)
        else:
            self._taxa_servico_pct = 10 if ativo else None
        self._recalcular_e_persistir()

    def _recalcular_totais(self):
        itens_calc = [
            ItemCalc(
                qtd=i.qtd,
                preco_unit=i.preco_unit_centavos,
                desconto=i.desconto_centavos,
                adicionais=tuple(a["precoCentavos"] for a in i.adicionais),
            )
            for i in self._itens
        ]
        self._totais = totais_mod.calcular(
            itens_calc,
            desconto_total=self._desconto_total,
            taxa_servico_pct=self._taxa_servico_pct,
        )
        self.totaisAlterados.emit()

    def _recalcular_e_persistir(self):
        self._recalcular_totais()
        self._persistir()

    def _persistir(self):
        """Persiste o carrinho com update selective (não delete+insert)."""
        if self._conn is None:
            return
        if self._pedido_id is None:
            from src.db.repos import caixa as caixa_repo

            turno = caixa_repo.turno_aberto(self._conn)
            if turno is None:
                # Nada persistido: avisar em vez de deixar carrinho fantasma.
                self.erroOcorrido.emit("Sem turno de caixa aberto: item exibido mas NÃO salvo.")
                return
            self._pedido_id = pedidos_repo.abrir_pedido(self._conn, "balcao", turno.id)
            # Taxa padrão do terminal (flag da Config) vale p/ pedido novo
            from src.db.repos import parametros as parametros_repo

            if parametros_repo.obter(self._conn, "terminal_mostrar_taxa_padrao", "1") == "1":
                self._taxa_servico_pct = parametros_repo.obter_int(self._conn, "taxa_servico_percentual", 10)
            self.pedidoCriado.emit(self._pedido_id)

        # DELETE/INSERT/UPDATE de uma vez: ou persiste tudo, ou nada.
        with transaction(self._conn):
            self._persistir_itens()

    def _persistir_itens(self):
        """Corpo de ``_persistir`` — chamar dentro de ``transaction()``."""
        # IDs dos itens que estão no carrinho
        ids_no_carrinho = {item.item_id for item in self._itens if item.item_id is not None}

        # Remove do banco itens que foram removidos do carrinho (apenas não-enviados)
        rows_db = self._conn.execute(
            "SELECT id FROM itens_pedido WHERE pedido_id = ? AND cancelado_em IS NULL",
            (self._pedido_id,),
        ).fetchall()
        for r in rows_db:
            if r["id"] not in ids_no_carrinho:
                # Item foi removido do carrinho — verifica se foi enviado
                item_db = self._conn.execute(
                    "SELECT impresso_cozinha FROM itens_pedido WHERE id = ?", (r["id"],)
                ).fetchone()
                if item_db and not item_db["impresso_cozinha"]:
                    self._conn.execute("DELETE FROM itens_pedido WHERE id = ?", (r["id"],))

        # Upsert de cada item do carrinho
        for item in self._itens:
            if item.item_id is None:
                # Novo item
                iid = pedidos_repo.adicionar_item(
                    self._conn,
                    self._pedido_id,
                    item.produto_id,
                    item.qtd,
                    item.preco_unit_centavos,
                    item.desconto_centavos,
                    item.observacao or None,
                    adicionais=[
                        {"adicional_id": a.get("adicionalId"), "nome": a["nome"], "preco_centavos": a["precoCentavos"]}
                        for a in item.adicionais
                    ],
                )
                item.item_id = iid
                if item.enviado_cozinha:
                    self._conn.execute("UPDATE itens_pedido SET impresso_cozinha = 1 WHERE id = ?", (iid,))
            else:
                # Item existente — update
                self._conn.execute(
                    """UPDATE itens_pedido SET quantidade = ?, preco_unitario_centavos = ?,
                       desconto_centavos = ?, observacao = ? WHERE id = ?""",
                    (
                        float(item.qtd),
                        item.preco_unit_centavos,
                        item.desconto_centavos,
                        item.observacao or None,
                        item.item_id,
                    ),
                )
                # Update adicionais: delete os antigos e reinsere
                self._conn.execute("DELETE FROM itens_pedido_adicionais WHERE item_id = ?", (item.item_id,))
                for a in item.adicionais:
                    self._conn.execute(
                        "INSERT INTO itens_pedido_adicionais (item_id, adicional_id, nome, preco_centavos) "
                        "VALUES (?, ?, ?, ?)",
                        (item.item_id, a.get("adicionalId"), a["nome"], a["precoCentavos"]),
                    )
                if item.enviado_cozinha:
                    self._conn.execute("UPDATE itens_pedido SET impresso_cozinha = 1 WHERE id = ?", (item.item_id,))

        pedidos_repo.recalcular(
            self._conn,
            self._pedido_id,
            desconto_total=self._desconto_total,
            taxa_servico_pct=self._taxa_servico_pct,
        )

    def _cancelar_item_enviado(self, row: int, motivo: str):
        if self._conn is None or self._pedido_id is None:
            return
        item = self._itens[row]
        if item.item_id:
            pedidos_repo.cancelar_item(self._conn, item.item_id, motivo)
        self.beginRemoveRows(QModelIndex(), row, row)
        del self._itens[row]
        self.endRemoveRows()
        self._recalcular_e_persistir()
