"""PdvController — fluxo de pedido, mesa e pagamento. Plano 05/11."""

from __future__ import annotations

import sqlite3
from decimal import Decimal

from PySide6.QtCore import QObject, Property, Slot, Signal
from PySide6.QtQml import QmlElement

from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.domain import pagamento as pgto
from src.domain.erros import RegraDeNegocioError

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class PdvController(QObject):
    pedidoAlterado = Signal()
    erro = Signal(str)
    notaEmitida = Signal(int)  # pedidoId
    pagamentoInsuficiente = Signal(int)  # restante em centavos
    mesaAlterada = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._pedido_atual_id: int | None = None
        self._mesa_atual_id: int | None = None

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    # ---------- Slots ----------

    @Slot(int)
    def abrirMesa(self, mesa_id: int):
        """Abre ou recupera o pedido aberto de uma mesa."""
        if self._conn is None:
            return
        try:
            existente = pedidos_repo.obter_pedido_aberto_da_mesa(self._conn, mesa_id)
            if existente:
                self._pedido_atual_id = existente.id
                self._mesa_atual_id = mesa_id
            else:
                turno = caixa_repo.turno_aberto(self._conn)
                if turno is None:
                    self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                    return
                pid = pedidos_repo.abrir_pedido(self._conn, "salao", turno.id, mesa_id=mesa_id)
                self._pedido_atual_id = pid
                self._mesa_atual_id = mesa_id
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot()
    def novaVendaBalcao(self):
        """Abre venda rápida de balcão (F2)."""
        if self._conn is None:
            return
        try:
            turno = caixa_repo.turno_aberto(self._conn)
            if turno is None:
                self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                return
            pid = pedidos_repo.abrir_pedido(self._conn, "balcao", turno.id)
            self._pedido_atual_id = pid
            self._mesa_atual_id = None
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def carregarPedido(self, pedido_id: int):
        if self._conn is None:
            return
        try:
            p = pedidos_repo.obter_pedido(self._conn, pedido_id)
            if p.status != "aberto":
                self.erro.emit(f"Pedido {pedido_id} está {p.status}")
                return
            self._pedido_atual_id = pedido_id
            self._mesa_atual_id = p.mesa_id
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, float)
    def adicionarItem(self, produto_id: int, qtd: float = 1.0):
        """Adiciona item ao pedido atual (persiste no banco)."""
        if self._conn is None or self._pedido_atual_id is None:
            self.erro.emit("Nenhum pedido aberto")
            return
        try:
            p = produtos_repo.obter_produto(self._conn, produto_id)
            pedidos_repo.adicionar_item(
                self._conn, self._pedido_atual_id, produto_id,
                Decimal(str(qtd)), p.preco_centavos,
            )
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def removerItem(self, item_id: int):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            pedidos_repo.cancelar_item(self._conn, item_id, "removido pelo operador")
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot()
    def enviarParaCozinha(self):
        """Marca itens como enviados e enfileira impressão (plano 07)."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            grupos = pedidos_repo.listar_itens_nao_impressos(self._conn, self._pedido_atual_id)
            item_ids = []
            for g in grupos:
                for it in g["itens"]:
                    item_ids.append(it["item_id"])
            if item_ids:
                pedidos_repo.marcar_itens_impressos(self._conn, item_ids)
                # TODO(07): enfileirar em fila_impressao por setor
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def definirDesconto(self, centavos: int):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id, desconto_total=centavos)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(bool)
    def alternarTaxaServico(self, ativo: bool):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            pct = 10 if ativo else None
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id, taxa_servico_pct=pct)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str)
    def definirCpf(self, texto: str):
        if self._conn is None or self._pedido_atual_id is None:
            return
        digitos = "".join(c for c in texto if c.isdigit())
        if digitos and len(digitos) not in (11, 14):
            self.erro.emit("CPF/CNPJ inválido")
            return
        pedidos_repo.definir_cliente_doc(self._conn, self._pedido_atual_id, digitos or None)
        self.pedidoAlterado.emit()

    @Slot(str, int, str, str)
    def adicionarPagamento(self, forma: str, centavos: int, bandeira: str = "", autorizacao: str = ""):
        """Adiciona pagamento à lista em memória. Fechamento valida tudo de uma vez."""
        # Os pagamentos são gerenciados pela FechamentoPage via CarrinhoModel
        # Aqui apenas valida a forma
        if forma not in pgto.TPAG:
            self.erro.emit(f"Forma de pagamento inválida: {forma}")

    @Slot()
    def fecharEEmitir(self):
        """Fecha o pedido e dispara emissão da NFC-e (plano 08).

        Os pagamentos devem ter sido definidos previously via CarrinhoModel.
        """
        if self._conn is None or self._pedido_atual_id is None:
            self.erro.emit("Nenhum pedido aberto")
            return
        try:
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if pedido.total_centavos <= 0:
                self.erro.emit("Pedido sem itens ou total zero")
                return
            # TODO(08): obter pagamentos do CarrinhoModel, validar, fechar_pedido,
            # reservar número NFC-e, criar nota pendente, disparar worker
            self.notaEmitida.emit(self._pedido_atual_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    # ---------- Properties ----------

    @Property(int, notify=pedidoAlterado)
    def pedidoAtualId(self) -> int | None:
        return self._pedido_atual_id

    @Property(int, notify=mesaAlterada)
    def mesaAtualId(self) -> int | None:
        return self._mesa_atual_id
