"""NotasModel — lista reativa de notas fiscais para QML. Plano 08/11/ Fase 3."""

from __future__ import annotations

import sqlite3
from datetime import date

from PySide6.QtCore import Property, QAbstractListModel, QModelIndex, Qt, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import notas as notas_repo
from src.domain.periodo import intervalo_periodo

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


class NotasRoles:
    NotaId = Qt.ItemDataRole.UserRole + 1
    PedidoId = Qt.ItemDataRole.UserRole + 2
    Serie = Qt.ItemDataRole.UserRole + 3
    Numero = Qt.ItemDataRole.UserRole + 4
    Status = Qt.ItemDataRole.UserRole + 5
    EmitidaEm = Qt.ItemDataRole.UserRole + 6
    ChaveAcesso = Qt.ItemDataRole.UserRole + 7
    MotivoSefaz = Qt.ItemDataRole.UserRole + 8
    TentativasEnvio = Qt.ItemDataRole.UserRole + 9


@QmlElement
class NotasModel(QAbstractListModel):
    numerosContingenciaChanged = Signal()
    countChanged = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._notas: list[notas_repo.NotaFiscal] = []
        self._status_filtro: str | None = None
        self._busca: str = ""
        self._periodo: str = "todos"
        self._modelo: int | None = None
        self._numeros_contingencia: int = 0

    @Property(int, notify=countChanged)
    def count(self) -> int:
        return len(self._notas)

    @Property(int, notify=numerosContingenciaChanged)
    def contingenciaVencendo(self) -> int:
        """Notas em contingência próximas do prazo de transmissão (fase 2, passo 7)."""
        from datetime import datetime

        from src.domain.contingencia import prazo_contingencia_vencendo

        agora = datetime.now()
        count = 0
        for n in self._notas:
            if n.status != "contingencia" or not n.emitida_em:
                continue
            try:
                emitida = datetime.fromisoformat(n.emitida_em)
                nivel = prazo_contingencia_vencendo(emitida, agora)
                if nivel in ("alerta", "vencido"):
                    count += 1
            except (ValueError, TypeError):
                pass
        return count

    # ---------- Propriedades QML ----------

    @Property(int, notify=numerosContingenciaChanged)
    def numerosContingencia(self) -> int:
        return self._numeros_contingencia

    # ---------- Qt model interface ----------

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: B008 — padrão Qt
        if parent.isValid():
            return 0
        return len(self._notas)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self._notas):
            return None
        n = self._notas[index.row()]
        if role == NotasRoles.NotaId:
            return n.id
        if role == NotasRoles.PedidoId:
            return n.pedido_id
        if role == NotasRoles.Serie:
            return n.serie
        if role == NotasRoles.Numero:
            return n.numero
        if role == NotasRoles.Status:
            return n.status
        if role == NotasRoles.EmitidaEm:
            return n.emitida_em or ""
        if role == NotasRoles.ChaveAcesso:
            return n.chave_acesso or ""
        if role == NotasRoles.MotivoSefaz:
            return n.motivo_sefaz or ""
        if role == NotasRoles.TentativasEnvio:
            return n.tentativas_envio
        if role == Qt.ItemDataRole.DisplayRole:
            return f"NFC-e {n.numero}"
        return None

    def roleNames(self) -> dict:
        return {
            NotasRoles.NotaId: b"id",
            NotasRoles.PedidoId: b"pedidoId",
            NotasRoles.Serie: b"serie",
            NotasRoles.Numero: b"numero",
            NotasRoles.Status: b"status",
            NotasRoles.EmitidaEm: b"emitidaEm",
            NotasRoles.ChaveAcesso: b"chaveAcesso",
            NotasRoles.MotivoSefaz: b"motivoSefaz",
            NotasRoles.TentativasEnvio: b"tentativasEnvio",
        }

    # ---------- Slots QML ----------

    @Slot(str)
    def filtrarPorStatus(self, status: str):
        self._status_filtro = status if status else None
        self._recarregar()

    @Slot(str)
    def filtrarPorPeriodo(self, periodo: str):
        self._periodo = periodo or "todos"
        self._recarregar()

    @Slot(str)
    def filtrarPorModelo(self, modelo: str):
        """'65' = NFC-e, '55' = NF-e; qualquer outro valor (ex.: 'todos') não filtra."""
        self._modelo = int(modelo) if modelo in ("55", "65") else None
        self._recarregar()

    @Slot(str)
    def buscar(self, texto: str):
        self._busca = texto
        self._recarregar()

    @Slot()
    def refresh(self):
        self._recarregar()

    @Slot()
    def transmitirContingencia(self):
        """Reenvia notas em contingência. Deleita para NotasController."""
        # A transmissão real é feita pelo NotasController/PdvController
        # Este slot apenas dispara o refresh para atualizar a UI
        self._recarregar()

    # ---------- Interno ----------

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._recarregar()

    def _recarregar(self):
        if self._conn is None:
            return
        self.beginResetModel()
        janela = intervalo_periodo(self._periodo, date.today())
        self._notas = notas_repo.listar_notas(
            self._conn,
            status=self._status_filtro,
            modelo=self._modelo,
            periodo=janela,
        )
        if self._busca:
            termo = self._busca.lower()
            self._notas = [
                n
                for n in self._notas
                if termo in str(n.numero).lower()
                or termo in (n.chave_acesso or "").lower()
                or termo in (n.motivo_sefaz or "").lower()
            ]
        # Calcula notas em contingência
        novo_numero = sum(1 for n in self._notas if n.status == "contingencia")
        if novo_numero != self._numeros_contingencia:
            self._numeros_contingencia = novo_numero
            self.numerosContingenciaChanged.emit()
        self.endResetModel()
        self.countChanged.emit()
