"""CaixaController — turno, sangria, suprimento, fechamento, caixa cego. Fase 2."""

from __future__ import annotations

import json
import sqlite3

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.database import transaction
from src.db.repos import caixa as caixa_repo
from src.domain import contagem as contagem_dominio
from src.domain.dinheiro import formatar_brl
from src.domain.erros import RegraDeNegocioError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class CaixaController(BaseViewModel):
    turnoAlterado = Signal()
    erro = Signal(str)
    sucesso = Signal(str)
    resumoAlterado = Signal()

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._turno_atual_id: int | None = None
        self._resumo: dict = {}
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"
        self._caixa_cego_ativo: bool = True

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def set_supervisor_auth(self, supervisor_auth):
        self._supervisor_auth = supervisor_auth

    def _exigir_supervisor(self, acao: str):
        """Exige e consome authorization de supervisor (uso único).

        Fase 2, passo 11: falha fechada — nega se não houver auth configurada.
        """
        auth = getattr(self, "_supervisor_auth", None)
        if auth is None or not auth.consumir():
            raise RegraDeNegocioError(f"{acao} requer authorization de supervisor. Peça a um admin para autorizar.")

    def _verificar(self, acao: str):
        from src.db.repos import auditoria as auditoria_repo
        from src.domain import seguranca as seg

        seg.exigir_papel(acao, self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    def _caixa_cego_aplicavel(self) -> bool:
        """Caixa cego aplica-se apenas para papel 'caixa' (não admin)."""
        if not self._caixa_cego_ativo:
            return False
        return self._papel_atual == "caixa"

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self._carregar_parametros()
        self._carregar_turno_atual()

    def _carregar_parametros(self):
        if self._conn is None:
            return
        from src.db.repos import parametros as param_repo

        self._caixa_cego_ativo = param_repo.obter_int(self._conn, "caixa_cego_ativo", 1) == 1

    def _carregar_turno_atual(self):
        if self._conn is None:
            return
        turno = caixa_repo.turno_aberto(self._conn)
        self._turno_atual_id = turno.id if turno else None
        if turno:
            self._atualizar_resumo(turno.id)
        self.turnoAlterado.emit()

    def _atualizar_resumo(self, turno_id: int):
        if self._conn is None:
            return
        resumo = caixa_repo.resumir_turno(self._conn, turno_id)
        self._resumo = {
            "valor_inicial": resumo.valor_inicial,
            "vendas_dinheiro": resumo.vendas_dinheiro_liquido,
            "vendas_cartao": resumo.vendas_cartao,
            "vendas_pix": resumo.vendas_pix,
            "vendas_vr": resumo.vendas_vr,
            "suprimentos": resumo.suprimentos,
            "sangrias": resumo.sangrias,
            "dinheiro_esperado": resumo.dinheiro_esperado,
        }
        self.resumoAlterado.emit()

    # ---------- Slots ----------

    @Slot(int)
    def abrirTurno(self, valor_inicial: int = 0):
        if self._conn is None:
            return
        if self._usuario_atual_id is None:
            self.erro.emit("Usuário não autenticado")
            return
        try:
            self._verificar("abrir_caixa")
            tid = caixa_repo.abrir_turno(self._conn, self._usuario_atual_id, valor_inicial)
            self._turno_atual_id = tid
            self._atualizar_resumo(tid)
            self.turnoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def registrarSangria(self, turno_id: int, valor: int, motivo: str):
        if self._conn is None:
            return
        try:
            self._verificar("sangria")
            self._exigir_supervisor("Sangria")
            caixa_repo.registrar_movimento(self._conn, turno_id, "sangria", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def registrarSuprimento(self, turno_id: int, valor: int, motivo: str):
        if self._conn is None:
            return
        try:
            self._verificar("sangria")  # suprimento usa mesma permissão
            caixa_repo.registrar_movimento(self._conn, turno_id, "suprimento", valor, motivo)
            self._atualizar_resumo(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, int, str)
    def registrarDespesa(self, categoria: str, valor: int, descricao: str):
        """Registra uma despesa do caixa."""
        if self._conn is None or self._turno_atual_id is None:
            return
        try:
            self._verificar("fechar_caixa")
            if self._usuario_atual_id is None:
                raise RegraDeNegocioError("Usuário não autenticado")
            self._conn.execute(
                """INSERT INTO despesas_caixa
                   (turno_id, categoria, descricao, valor_centavos, usuario_id)
                   VALUES (?, ?, ?, ?, ?)""",
                (self._turno_atual_id, categoria, descricao, valor, self._usuario_atual_id),
            )
            self.sucesso.emit("Despesa registrada")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def fecharTurno(self, turno_id: int, valor_contado: int, observacao: str = ""):
        if self._conn is None:
            return
        if self._usuario_atual_id is None:
            self.erro.emit("Usuário não autenticado")
            return
        try:
            self._verificar("fechar_caixa")
            caixa_repo.fechar_turno(self._conn, turno_id, self._usuario_atual_id, valor_contado, observacao or None)
            self._turno_atual_id = None
            self._resumo = {}
            self.turnoAlterado.emit()
            self.resumoAlterado.emit()
            # Backup automático ao fechar turno
            self._fazer_backup_automatico()
            self._emitir_fechamento_automatico(turno_id)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, "QVariant")
    def fecharTurnoComFormas(self, turno_id: int, formas: list, observacao: str = ""):
        """Fecha turno com conferência por forma de pagamento.

        `formas`: lista de {forma, informado} em centavos.
        O valor esperado é calculado no backend (fundo + vendas + suprimentos - sangrias).
        """
        if self._conn is None:
            return
        if self._usuario_atual_id is None:
            self.erro.emit("Usuário não autenticado")
            return
        try:
            self._verificar("fechar_caixa")
            resumo = caixa_repo.resumir_turno(self._conn, turno_id)

            # Mapeia forma -> valor esperado calculado no backend
            esperado_por_forma = {
                "dinheiro": resumo.dinheiro_esperado,
                "credito": resumo.vendas_cartao,
                "debito": resumo.vendas_cartao,
                "cartao": resumo.vendas_cartao,
                "pix": resumo.vendas_pix,
                "vr": resumo.vendas_vr,
                "va": resumo.vendas_vr,
            }

            # Valida formas informadas
            formas_vistas = set()
            for f in formas:
                forma = f["forma"]
                informado = f["informado"]
                if forma in formas_vistas:
                    self.erro.emit(f"Forma '{forma}' informada mais de uma vez")
                    return
                formas_vistas.add(forma)
                if informado < 0:
                    self.erro.emit(f"Valor informado para '{forma}' não pode ser negativo")
                    return
                if forma not in esperado_por_forma:
                    self.erro.emit(f"Forma '{forma}' não reconhecida")
                    return

            # Verifica se todas as formas com valor esperado > 0 foram informadas
            for forma, esperado in esperado_por_forma.items():
                if esperado > 0 and forma not in formas_vistas:
                    # Normaliza nomes equivalentes
                    equivalents = {"cartao": {"credito", "debito"}, "va": {"vr"}}
                    tem_equivalente = any(eq in formas_vistas for eq in equivalents.get(forma, set()))
                    if not tem_equivalente:
                        self.erro.emit(
                            f"Forma '{forma}' com valor esperado de R$ {esperado / 100:.2f} não foi informada"
                        )
                        return

            with transaction(self._conn):
                for f in formas:
                    forma = f["forma"]
                    informado = f["informado"]
                    esperado = esperado_por_forma.get(forma, 0)
                    diferenca = informado - esperado
                    self._conn.execute(
                        """INSERT OR REPLACE INTO caixa_fechamento_formas
                           (turno_id, forma, esperado_centavos, informado_centavos, diferenca_centavos)
                           VALUES (?, ?, ?, ?, ?)""",
                        (turno_id, forma, esperado, informado, diferenca),
                    )
                # Valor contado total (soma das formas em dinheiro)
                valor_contado = sum(f["informado"] for f in formas if f["forma"] == "dinheiro")
                caixa_repo.fechar_turno(self._conn, turno_id, self._usuario_atual_id, valor_contado, observacao or None)
            self._turno_atual_id = None
            self._resumo = {}
            self.turnoAlterado.emit()
            self.resumoAlterado.emit()
            self._fazer_backup_automatico()
            self._emitir_fechamento_automatico(turno_id)
            self.sucesso.emit("Turno fechado com conferência")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    def _emitir_fechamento_automatico(self, turno_id: int):
        """Enfileira o relatório Z automaticamente após fechar o turno."""
        try:
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import fila_impressao as fila_repo
            from src.domain.dinheiro import formatar_brl
            from src.services import escpos_layout as lay

            cfg = config_repo.obter(self._conn)
            resumo = caixa_repo.resumir_turno(self._conn, turno_id)
            turno = caixa_repo.obter_turno(self._conn, turno_id)
            formas_rows = self._conn.execute(
                "SELECT * FROM caixa_fechamento_formas WHERE turno_id = ? ORDER BY forma",
                (turno_id,),
            ).fetchall()
            vendas_formas = [
                ("Dinheiro", formatar_brl(resumo.vendas_dinheiro_liquido)),
                ("Cartão", formatar_brl(resumo.vendas_cartao)),
                ("Pix", formatar_brl(resumo.vendas_pix)),
                ("VR", formatar_brl(resumo.vendas_vr)),
            ]
            diferencas = [
                (
                    r["forma"].upper(),
                    f"{formatar_brl(r['informado_centavos'])} "
                    f"({'+' if r['diferenca_centavos'] >= 0 else ''}"
                    f"{formatar_brl(r['diferenca_centavos'])})",
                )
                for r in formas_rows
            ]
            bytes_rel = lay.relatorio_turno_xz(
                emitente_nome=cfg.nome_fantasia or cfg.razao_social,
                turno_id=turno_id,
                aberto_em=turno.aberto_em or "",
                fechado_em=turno.fechado_em or "",
                operador="Operador",
                valor_inicial=formatar_brl(resumo.valor_inicial),
                vendas_por_forma=vendas_formas,
                suprimentos=formatar_brl(resumo.suprimentos),
                sangrias=formatar_brl(resumo.sangrias),
                dinheiro_esperado=formatar_brl(resumo.dinheiro_esperado),
                dinheiro_contado=formatar_brl(turno.valor_fechamento_informado_centavos or 0),
                diferencas=diferencas,
                cancelamentos=resumo.pedidos_cancelados,
                descontos=formatar_brl(resumo.descontos),
                tipo="Z",
            )
            fila_repo.enfileirar(self._conn, "caixa", bytes_rel)
            self._disparar_impressao("caixa")
        except Exception:
            import logging

            logging.getLogger("kpdv").warning("Falha ao emitir relatório Z automático", exc_info=True)

    @Slot()
    def imprimirRelatorioX(self):
        """Gera e enfileira relatório X (leitura parcial do turno atual)."""
        if self._conn is None or self._turno_atual_id is None:
            self.erro.emit("Nenhum turno aberto")
            return
        try:
            self._verificar("fechar_caixa")
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import fila_impressao as fila_repo
            from src.domain.dinheiro import formatar_brl
            from src.services import escpos_layout as lay

            cfg = config_repo.obter(self._conn)
            resumo = caixa_repo.resumir_turno(self._conn, self._turno_atual_id)
            turno = caixa_repo.obter_turno(self._conn, self._turno_atual_id)
            vendas_formas = [
                ("Dinheiro", formatar_brl(resumo.vendas_dinheiro_liquido)),
                ("Cartão", formatar_brl(resumo.vendas_cartao)),
                ("Pix", formatar_brl(resumo.vendas_pix)),
                ("VR", formatar_brl(resumo.vendas_vr)),
            ]
            bytes_rel = lay.relatorio_turno_xz(
                emitente_nome=cfg.nome_fantasia or cfg.razao_social,
                turno_id=self._turno_atual_id,
                aberto_em=turno.aberto_em or "",
                fechado_em=None,
                operador="Operador",
                valor_inicial=formatar_brl(resumo.valor_inicial),
                vendas_por_forma=vendas_formas,
                suprimentos=formatar_brl(resumo.suprimentos),
                sangrias=formatar_brl(resumo.sangrias),
                dinheiro_esperado=formatar_brl(resumo.dinheiro_esperado),
                cancelamentos=resumo.pedidos_cancelados,
                descontos=formatar_brl(resumo.descontos),
                tipo="X",
            )
            fila_repo.enfileirar(self._conn, "caixa", bytes_rel)
            self.sucesso.emit("Relatório X enfileirado para impressão")
            self._disparar_impressao("caixa")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def imprimirRelatorioZ(self, turno_id: int):
        """Gera e enfileira relatório Z (fechamento definitivo do turno)."""
        if self._conn is None:
            return
        try:
            self._verificar("fechar_caixa")
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import fila_impressao as fila_repo
            from src.domain.dinheiro import formatar_brl
            from src.services import escpos_layout as lay

            cfg = config_repo.obter(self._conn)
            resumo = caixa_repo.resumir_turno(self._conn, turno_id)
            turno = caixa_repo.obter_turno(self._conn, turno_id)
            formas_rows = self._conn.execute(
                "SELECT * FROM caixa_fechamento_formas WHERE turno_id = ? ORDER BY forma",
                (turno_id,),
            ).fetchall()
            vendas_formas = [
                ("Dinheiro", formatar_brl(resumo.vendas_dinheiro_liquido)),
                ("Cartão", formatar_brl(resumo.vendas_cartao)),
                ("Pix", formatar_brl(resumo.vendas_pix)),
                ("VR", formatar_brl(resumo.vendas_vr)),
            ]
            diferencas = [
                (
                    r["forma"].upper(),
                    f"{formatar_brl(r['informado_centavos'])} "
                    f"({'+' if r['diferenca_centavos'] >= 0 else ''}"
                    f"{formatar_brl(r['diferenca_centavos'])})",
                )
                for r in formas_rows
            ]
            bytes_rel = lay.relatorio_turno_xz(
                emitente_nome=cfg.nome_fantasia or cfg.razao_social,
                turno_id=turno_id,
                aberto_em=turno.aberto_em or "",
                fechado_em=turno.fechado_em or "",
                operador="Operador",
                valor_inicial=formatar_brl(resumo.valor_inicial),
                vendas_por_forma=vendas_formas,
                suprimentos=formatar_brl(resumo.suprimentos),
                sangrias=formatar_brl(resumo.sangrias),
                dinheiro_esperado=formatar_brl(resumo.dinheiro_esperado),
                dinheiro_contado=formatar_brl(turno.valor_fechamento_informado_centavos or 0),
                diferencas=diferencas,
                cancelamentos=resumo.pedidos_cancelados,
                descontos=formatar_brl(resumo.descontos),
                tipo="Z",
            )
            fila_repo.enfileirar(self._conn, "caixa", bytes_rel)
            self.sucesso.emit("Relatório Z enfileirado para impressão")
            self._disparar_impressao("caixa")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    def _fazer_backup_automatico(self):
        """Agenda backup completo ao fechar turno (fase 2, passo 9).

        Roda em worker (I/O lento fora da UI) com conexão própria via
        ``database.connect`` — nada de ``sqlite3.connect`` cru sem PRAGMAs.
        """
        try:
            from PySide6.QtCore import QThreadPool

            from src import config
            from src.services.fiscal_worker import BackupWorker

            QThreadPool.globalInstance().start(BackupWorker(str(config.db_path())))
        except Exception as e:
            import logging

            logging.getLogger("kpdv").warning(f"Falha ao agendar backup automático: {e}")

    def _disparar_impressao(self, destino: str):
        """Dispara ImpressaoWorker para um destino."""
        from src import config
        from src.db.repos import config_emitente as config_repo
        from src.services import printer_service
        from src.services.fiscal_worker import ImpressaoWorker

        try:
            cfg = config_repo.obter(self._conn)
            if destino == "caixa":
                tipo = cfg.impressora_caixa_tipo
                address = cfg.impressora_caixa_destino
            else:
                tipo = cfg.impressora_cozinha_tipo
                address = cfg.impressora_cozinha_destino
            if not address:
                return
            transporte = printer_service.transporte_por_config(tipo, address)
            from PySide6.QtCore import QThreadPool

            worker = ImpressaoWorker(str(config.db_path()), destino, transporte)
            QThreadPool.globalInstance().start(worker)
        except Exception as e:
            import logging

            logging.getLogger("kpdv").warning(f"Falha ao iniciar worker: {e}")

    @Slot(str, result=int)
    def calcularTotalContagem(self, quantidades_json: str) -> int:
        """Total em centavos da contagem de cédulas (JSON: lista de quantidades)."""
        try:
            quantidades = json.loads(quantidades_json)
            return contagem_dominio.total_contagem_centavos(quantidades)
        except (ValueError, TypeError):
            return 0

    @Slot(int)
    def refreshResumo(self, turno_id: int):
        self._atualizar_resumo(turno_id)

    @Slot(int, result="QVariant")
    def listarExtrato(self, turno_id: int):
        """Retorna extrato cronológico do turno (movimentos + despesas)."""
        if self._conn is None:
            return []
        movs = caixa_repo.listar_movimentos_turno(self._conn, turno_id)
        despesas = caixa_repo.listar_despesas_turno(self._conn, turno_id)
        items = []
        for m in movs:
            items.append(
                {
                    "tipo": m["tipo"],
                    "descricao": m["motivo"],
                    "valor": m["valor_centavos"],
                    "data": m["criado_em"],
                    "sinal": "+" if m["tipo"] == "suprimento" else "-",
                }
            )
        for d in despesas:
            items.append(
                {
                    "tipo": "despesa",
                    "descricao": f"[{d['categoria']}] {d['descricao']}",
                    "valor": d["valor_centavos"],
                    "data": d["pago_em"],
                    "sinal": "-",
                }
            )
        # Ordena por data
        items.sort(key=lambda x: x["data"])
        return items

    @Slot(result="QVariant")
    def listarHistoricoTurnos(self):
        """Retorna os últimos turnos fechados com diferença."""
        if self._conn is None:
            return []
        return caixa_repo.listar_turnos_fechados(self._conn, limite=15)

    @Slot(int, result=int)
    def pedidosAbertosContagem(self, turno_id: int) -> int:
        if self._conn is None:
            return 0
        return caixa_repo.pedidos_abertos_contagem(self._conn, turno_id)

    # ---------- Properties ----------

    @Property(bool, notify=turnoAlterado)
    def turnoAberto(self) -> bool:
        return self._turno_atual_id is not None

    @Property(int, notify=turnoAlterado)
    def turnoAtualId(self) -> int | None:
        return self._turno_atual_id

    @Property(bool, notify=turnoAlterado)
    def caixaCegoAtivo(self) -> bool:
        """Indica se o modo caixa cego está aplicando para o usuário atual."""
        return self._caixa_cego_aplicavel()

    @Property(bool, notify=turnoAlterado)
    def podeVerEsperado(self) -> bool:
        """True se o usuário pode ver valores esperados (admin ou caixa cego desativado)."""
        return not self._caixa_cego_aplicavel()

    @Property(int, notify=resumoAlterado)
    def dinheiroEsperado(self) -> int:
        if self._caixa_cego_aplicavel():
            return 0  # Oculta valor para papel caixa
        return self._resumo.get("dinheiro_esperado", 0)

    @Property(str, notify=resumoAlterado)
    def dinheiroEsperadoTexto(self) -> str:
        if self._caixa_cego_aplicavel():
            return "***"
        return formatar_brl(self._resumo.get("dinheiro_esperado", 0))

    @Property(int, notify=resumoAlterado)
    def vendasDinheiro(self) -> int:
        if self._caixa_cego_aplicavel():
            return 0
        return self._resumo.get("vendas_dinheiro", 0)

    @Property(str, notify=resumoAlterado)
    def vendasDinheiroTexto(self) -> str:
        if self._caixa_cego_aplicavel():
            return "***"
        return formatar_brl(self._resumo.get("vendas_dinheiro", 0))

    @Property(int, notify=resumoAlterado)
    def vendasCartao(self) -> int:
        if self._caixa_cego_aplicavel():
            return 0
        return self._resumo.get("vendas_cartao", 0)

    @Property(str, notify=resumoAlterado)
    def vendasCartaoTexto(self) -> str:
        if self._caixa_cego_aplicavel():
            return "***"
        return formatar_brl(self._resumo.get("vendas_cartao", 0))

    @Property(int, notify=resumoAlterado)
    def vendasPix(self) -> int:
        if self._caixa_cego_aplicavel():
            return 0
        return self._resumo.get("vendas_pix", 0)

    @Property(str, notify=resumoAlterado)
    def vendasPixTexto(self) -> str:
        if self._caixa_cego_aplicavel():
            return "***"
        return formatar_brl(self._resumo.get("vendas_pix", 0))

    @Property(int, notify=resumoAlterado)
    def vendasVr(self) -> int:
        if self._caixa_cego_aplicavel():
            return 0
        return self._resumo.get("vendas_vr", 0)

    @Property(str, notify=resumoAlterado)
    def vendasVrTexto(self) -> str:
        if self._caixa_cego_aplicavel():
            return "***"
        return formatar_brl(self._resumo.get("vendas_vr", 0))
