"""PdvController — fluxo de pedido, mesa e pagamento. Plano 05/08/11."""

from __future__ import annotations

import sqlite3
from datetime import datetime

from PySide6.QtCore import Property, QThreadPool, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.database import transaction
from src.db.repos import auditoria as auditoria_repo
from src.db.repos import caixa as caixa_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.domain import pagamento as pgto
from src.domain import seguranca as seg
from src.domain.dinheiro import aplicar_percentual, formatar_brl, multiplicar_centavos, parse_taxa_entrega
from src.domain.erros import InvalidTransitionError, RegraDeNegocioError
from src.services.fiscal_worker import EmitirNfceWorker, EmitirNfe55Worker
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


def _itens_para_impressao(pedido) -> list[tuple[str, str, str]]:
    """Linhas (qtd, nome, valor) p/ pré-conta/recibo — centavos exatos, com adicionais."""
    itens: list[tuple[str, str, str]] = []
    for it in pedido.itens:
        if it.cancelado_em:
            continue
        total_item = (
            multiplicar_centavos(
                it.preco_unitario_centavos + sum(a["preco_centavos"] for a in it.adicionais),
                it.quantidade,
            )
            - it.desconto_centavos
        )
        itens.append((str(it.quantidade), it.nome_produto, formatar_brl(total_item)))
    return itens


@QmlElement
class PdvController(BaseViewModel):
    pedidoAlterado = Signal()
    erro = Signal(str)
    sucesso = Signal(str)
    notaEmitida = Signal(int)  # pedidoId
    pagamentoInsuficiente = Signal(int)  # restante em centavos
    mesaAlterada = Signal()
    erroOcorrido = Signal(str)
    avisoSucesso = Signal(str)
    itemCancelado = Signal(int)  # item_id
    contextoAlterado = Signal()
    vendaFechada = Signal(int)  # pedidoId; só quando não há emissão automática pendente

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._pedido_atual_id: int | None = None
        self._mesa_atual_id: int | None = None
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"
        self._threadpool = QThreadPool.globalInstance()
        self._motor_fiscal = None  # injetado via set_motor
        self._supervisor_auth = None  # injetado via set_supervisor_auth
        self._reimpressoes: dict[tuple[str, int], int] = {}

    def _contar_reimpressao(self, tipo: str, pedido_id: int) -> int:
        """0 na 1ª emissão; reimpressões numeradas 1, 2, 3… no rodapé."""
        chave = (tipo, pedido_id)
        n = self._reimpressoes.get(chave, 0)
        self._reimpressoes[chave] = n + 1
        return n

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    def set_motor(self, motor):
        self._motor_fiscal = motor

    def set_supervisor_auth(self, supervisor_auth):
        self._supervisor_auth = supervisor_auth

    def _exigir_supervisor(self, acao: str):
        """Exige e consome authorization de supervisor (uso único).

        Fase 2, passo 11: falha fechada — nega se não houver auth configurada.
        """
        supervisor = getattr(self, "_supervisor_auth", None)
        if supervisor is None or not supervisor.consumir(acao):
            raise RegraDeNegocioError(f"{acao} requer authorization de supervisor. Peça a um admin para autorizar.")

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def _verificar(self, acao: str):
        """Verifica permissão do usuário atual."""
        seg.exigir_papel(acao, self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    # ---------- Slots ----------

    @Slot(int, result=bool)
    def abrirMesa(self, mesa_id: int) -> bool:
        if self._conn is None:
            return False
        try:
            self._verificar("lancar_item")
            existente = pedidos_repo.obter_pedido_aberto_da_mesa(self._conn, mesa_id)
            if existente:
                self._pedido_atual_id = existente.id
                self._mesa_atual_id = mesa_id
            else:
                turno = caixa_repo.turno_aberto(self._conn)
                if turno is None:
                    self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                    return False
                pid = pedidos_repo.abrir_pedido(self._conn, "salao", turno.id, mesa_id=mesa_id)
                self._pedido_atual_id = pid
                self._mesa_atual_id = mesa_id
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    @Slot(result=bool)
    def novaVendaBalcao(self) -> bool:
        if self._conn is None:
            return False
        try:
            self._verificar("lancar_item")
            turno = caixa_repo.turno_aberto(self._conn)
            if turno is None:
                self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                return False
            # Não abandona um pedido aberto com itens: ele continuaria aberto no banco
            if self._pedido_atual_id is not None:
                atual = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
                if atual.subtotal_centavos > 0:
                    self.erro.emit("Feche ou cancele o pedido atual antes de abrir outro.")
                    return False
            pid = pedidos_repo.abrir_pedido(self._conn, "balcao", turno.id)
            self._pedido_atual_id = pid
            self._mesa_atual_id = None
            self.pedidoAlterado.emit()
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    @Slot(int, int, str)
    def moverItemParaMesa(self, item_id: int, pedido_destino_id: int, motivo: str = ""):
        """Move um item de um pedido para outro."""
        if self._conn is None:
            return
        try:
            self._verificar("transferir_item")
            pedidos_repo.transferir_item(
                self._conn,
                item_id,
                pedido_destino_id,
                usuario_id=self._usuario_atual_id,
            )
            self.pedidoAlterado.emit()
            self.sucesso.emit("Item movido")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str)
    def cancelarItem(self, item_id: int, motivo: str):
        """Cancela um item. Exige supervisor se já foi impresso na cozinha."""
        if self._conn is None:
            return
        if item_id <= 0:
            self.erroOcorrido.emit("Item inválido")
            return
        if len(motivo.strip()) < 5:
            self.erroOcorrido.emit("Motivo do cancelamento deve ter pelo menos 5 caracteres")
            return
        try:
            self._verificar("cancelar_item")
            # Verifica se item foi impresso
            item = self._conn.execute(
                "SELECT impresso_cozinha FROM itens_pedido WHERE id = ?",
                (item_id,),
            ).fetchone()
            if item and item["impresso_cozinha"]:
                self._exigir_supervisor("Cancelamento de item já enviado")
                info = pedidos_repo.cancelar_item_pos_envio(self._conn, item_id, self._usuario_atual_id or 0, motivo)
                # Enfileira ticket de cancelamento
                self._enfileirar_ticket_cancelamento(info)
            else:
                pedidos_repo.cancelar_item(self._conn, item_id, motivo)
            if self._pedido_atual_id:
                pedidos_repo.recalcular(self._conn, self._pedido_atual_id)
            self.pedidoAlterado.emit()
            self.itemCancelado.emit(item_id)
            self.avisoSucesso.emit("Item cancelado e ticket impresso")
            self.sucesso.emit("Item cancelado")
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))
            self.erro.emit(str(e))

    def _enfileirar_ticket_cancelamento(self, info: dict):
        """Enfileira ticket de cancelamento na cozinha."""
        from src.db.repos import fila_impressao as fila_repo
        from src.services import escpos_layout as lay

        setor = info.get("setor_impressao", "cozinha")
        if setor == "nenhum":
            return
        bytes_ticket = lay.ticket_cancelamento_cozinha(
            mesa="Balcão",
            pedido_id=info["pedido_id"],
            item_nome=info["produto_nome"],
            quantidade=info["quantidade"],
            motivo=info["motivo"],
            usuario="Operador",
        )
        fila_repo.enfileirar(self._conn, setor, bytes_ticket)
        self._disparar_impressao_setor(setor)

    @Slot(int)
    def definirPessoas(self, pessoas: int):
        """Define o número de pessoas para divisão de conta."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        if pessoas < 1:
            self.erro.emit("Número de pessoas deve ser >= 1")
            return
        self._conn.execute(
            "UPDATE pedidos SET pessoas_qtd = ? WHERE id = ?",
            (pessoas, self._pedido_atual_id),
        )
        self.pedidoAlterado.emit()
        self.contextoAlterado.emit()

    @Slot(int, result="QVariant")
    def calcularDivisaoIgual(self, pessoas: int):
        """Calcula divisão igualitária da conta atual."""
        if self._conn is None or self._pedido_atual_id is None:
            return []
        from src.domain.salao import calcular_divisao_igual

        pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
        try:
            return calcular_divisao_igual(pedido.total_centavos, pessoas)
        except Exception as e:
            self.erro.emit(str(e))
            return []

    @Slot(int, result="QVariant")
    def dividirContaIgual(self, pessoas: int):
        """Persiste a divisão igualitária em conta_divisoes (baixa automática
        conforme os pagamentos entram via ``pagar_parcial``)."""
        if self._conn is None or self._pedido_atual_id is None:
            return []
        try:
            self._verificar("fechar_comanda")
            valores = pedidos_repo.dividir_conta_igual(
                self._conn, self._pedido_atual_id, pessoas, self._usuario_atual_id
            )
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            return valores
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return []

    @Slot()
    def imprimirConferenciaMesa(self):
        """Imprime pré-conta da mesa atual."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("imprimir_conferencia")
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            n = self._contar_reimpressao("preconta", pedido.id)
            self._enfileirar_pre_conta(pedido, reimpressao=n)
            self.sucesso.emit("Pré-conta enfileirada")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    def _enfileirar_pre_conta(self, pedido, reimpressao: int = 0):
        from src.db.repos import config_emitente as config_repo
        from src.db.repos import fila_impressao as fila_repo
        from src.domain.dinheiro import formatar_brl
        from src.services import escpos_layout as lay

        cfg = config_repo.obter(self._conn)
        itens = _itens_para_impressao(pedido)
        total_sem = formatar_brl(pedido.subtotal_centavos)
        total_com = formatar_brl(pedido.total_centavos)
        pessoas = max(1, getattr(pedido, "pessoas_qtd", 1) or 1)
        valor_pp = formatar_brl(pedido.total_centavos // pessoas)
        mesa_num = self._identificacao_mesa(pedido)
        bytes_conf = lay.conferencia_mesa(
            emitente_nome=cfg.nome_fantasia or cfg.razao_social,
            mesa=mesa_num,
            pedido_id=pedido.id,
            itens=itens,
            total_sem_taxa=total_sem,
            total_com_taxa=total_com,
            valor_por_pessoa=valor_pp,
            pessoas=pessoas,
            reimpressao=reimpressao,
        )
        fila_repo.enfileirar(self._conn, "caixa", bytes_conf)
        self._disparar_impressao("caixa")

    @Slot(int, int, str)
    def transferirMesa(self, pedido_id: int, nova_mesa_id: int, motivo: str = ""):
        """Transfere um pedido aberto de uma mesa para outra."""
        if self._conn is None:
            return
        try:
            self._verificar("transferir_mesa")
            pedidos_repo.transferir_mesa(
                self._conn,
                pedido_id,
                nova_mesa_id,
                usuario_id=self._usuario_atual_id,
                motivo=motivo or None,
            )
            self.mesaAlterada.emit()
            self.sucesso.emit("Mesa transferida")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, str)
    def juntarMesas(self, mesa_origem_id: int, mesa_destino_id: int, motivo: str = ""):
        """Junta dois pedidos de mesas diferentes."""
        if self._conn is None:
            return
        try:
            self._verificar("juntar_mesas")
            info = pedidos_repo.juntar_mesas(
                self._conn,
                mesa_origem_id,
                mesa_destino_id,
                usuario_id=self._usuario_atual_id,
                motivo=motivo or None,
            )
            self._pedido_atual_id = info["pedido_destino_id"]
            # Dispara ticket de transferência na cozinha
            self._enfileirar_ticket_transferencia(
                info["mesa_origem_numero"],
                info["mesa_destino_numero"],
                info["pedido_destino_id"],
            )
            self.mesaAlterada.emit()
            self.pedidoAlterado.emit()
            self.sucesso.emit("Mesas unidas")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    def _enfileirar_ticket_transferencia(self, mesa_origem: str, mesa_destino: str, pedido_id: int):
        """Enfileira ticket de transferência na cozinha."""
        from src.db.repos import fila_impressao as fila_repo
        from src.services import escpos_layout as lay

        bytes_ticket = lay.ticket_transferencia_cozinha(
            mesa_origem=mesa_origem,
            mesa_destino=mesa_destino,
            pedido_id=pedido_id,
        )
        fila_repo.enfileirar(self._conn, "cozinha", bytes_ticket)
        self._disparar_impressao_setor("cozinha")

    @Slot(int, result=bool)
    def carregarPedido(self, pedido_id: int):
        """Retoma uma comanda aberta. Devolve True se ficou como pedido atual."""
        if self._conn is None:
            return False
        try:
            p = pedidos_repo.obter_pedido(self._conn, pedido_id)
            if p.status != "aberto":
                self.erro.emit(f"Pedido {pedido_id} está {p.status}")
                return False
            self._pedido_atual_id = pedido_id
            self._mesa_atual_id = p.mesa_id
            self.pedidoAlterado.emit()
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    def _disparar_impressao_setor(self, setor: str):
        """Dispara ImpressaoWorker para um setor específico."""
        from src import config
        from src.services import printer_service
        from src.services.fiscal_worker import ImpressaoWorker

        try:
            # Transporte resolvido pelo setor (bar tem impressora própria/fallback)
            transporte = printer_service.transporte_por_setor(self._conn, setor)
            fallback = printer_service.transporte_fallback_por_setor(self._conn, setor)
            worker = ImpressaoWorker(str(config.db_path()), setor, transporte, transporte_fallback=fallback)
            self._threadpool.start(worker)
        except Exception as e:
            import logging

            logging.getLogger("kpdv").warning(f"Falha ao iniciar worker de impressão: {e}")

    def _disparar_impressao(self, destino: str):
        """Dispara ImpressaoWorker para um destino (caixa ou cozinha)."""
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
            fallback = printer_service.transporte_fallback(cfg, tipo, address)
            worker = ImpressaoWorker(str(config.db_path()), destino, transporte, transporte_fallback=fallback)
            self._threadpool.start(worker)
        except Exception as e:
            import logging

            logging.getLogger("kpdv").warning(f"Falha ao iniciar worker: {e}")

    @Slot()
    def enviarParaCozinha(self):
        """Envia todos os itens pendentes (K-3, default)."""
        self._enviar_itens(None)

    @Slot(list)
    def enviarItensSelecionados(self, item_ids: list):
        """Envio parcial: só os itens marcados na tela (K-3)."""
        try:
            selecionados = [int(i) for i in item_ids]
        except (TypeError, ValueError):
            self.erro.emit("Seleção de itens inválida")
            return
        self._enviar_itens(selecionados)

    def _nome_garcom(self, pedido) -> str:
        uid = pedido.garcom_id or self._usuario_atual_id
        if uid is None:
            return ""
        row = self._conn.execute("SELECT nome FROM usuarios WHERE id = ?", (uid,)).fetchone()
        return row["nome"] if row else ""

    def _enviar_itens(self, item_ids: list[int] | None):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("enviar_cozinha")
            from src.db.repos import fila_impressao as fila_repo
            from src.db.repos import kots as kots_repo
            from src.db.repos import parametros as parametros_repo
            from src.services import escpos_layout as lay

            grupos = pedidos_repo.listar_itens_nao_impressos(self._conn, self._pedido_atual_id, item_ids)
            if not grupos:
                self.erro.emit("Nenhum item pendente para enviar")
                return
            # Grupos obrigatórios/limites (F-039) validados antes de imprimir
            pedidos_repo.validar_min_max_grupos(
                self._conn,
                [it["item_id"] for g in grupos for it in g["itens"]],
            )
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            por_item = parametros_repo.obter(self._conn, "kot_por_item", "0") == "1"
            mesa_label = self._identificacao_mesa(pedido)
            garcom = self._nome_garcom(pedido)
            hora = datetime.now().strftime("%H:%M")
            setores: set[str] = set()

            # KOT gravado + job enfileirado ANTES de marcar enviado (mesma tx):
            # queda de energia no meio não perde o KOT (K-2).
            with transaction(self._conn):
                for g in grupos:
                    setor = g["setor"]
                    if setor == "nenhum":
                        pedidos_repo.marcar_itens_impressos(
                            self._conn,
                            [it["item_id"] for it in g["itens"]],
                            kot_id=None,
                            estacao="nenhum",
                        )
                        continue
                    itens_envio = [[it] for it in g["itens"]] if por_item else [g["itens"]]
                    for lote in itens_envio:
                        kot_id, numero = kots_repo.criar_kot(self._conn, self._pedido_atual_id, setor)
                        b = lay.montar_kot(
                            mesa_label,
                            hora,
                            lote,
                            garcom=garcom,
                            ticket=pedido.ticket or "",
                            kot_numero=numero,
                            estacao=setor,
                        )
                        fila_repo.enfileirar(self._conn, setor, b)
                        pedidos_repo.marcar_itens_impressos(
                            self._conn,
                            [it["item_id"] for it in lote],
                            kot_id=kot_id,
                            estacao=setor,
                        )
                    setores.add(setor)

            # Máquina de estados: aberto -> parcial_enviado/aguardando_producao
            pedidos_repo.sincronizar_estado_envio(self._conn, self._pedido_atual_id)
            for setor in setores:
                self._disparar_impressao_setor(setor)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(result="QVariant")
    def listarProdutosSimples(self):
        """Produtos ativos (id/nome/grade) p/ os combos do meio-a-meio."""
        if self._conn is None:
            return []
        return [
            {"id": p.id, "nome": p.nome, "precoGrade": p.preco_grade_json or ""}
            for p in produtos_repo.listar_produtos(self._conn)
        ]

    @Slot(result="QVariant")
    def listarKotsDoDia(self):
        """KOTs de hoje por estação/dia (lista de reimpressão, K-2)."""
        if self._conn is None:
            return []
        from src.db.repos import kots as kots_repo

        return kots_repo.listar_do_dia(self._conn)

    @Slot(int)
    def reimprimirKot(self, kot_id: int):
        """Reimprime exatamente o KOT, marcado REIMPRESSÃO no topo (K-2)."""
        if self._conn is None:
            return
        try:
            self._verificar("imprimir_conferencia")
            from src.db.repos import fila_impressao as fila_repo
            from src.db.repos import kots as kots_repo
            from src.services import escpos_layout as lay

            kot = kots_repo.obter_kot(self._conn, kot_id)
            pedido = pedidos_repo.obter_pedido(self._conn, kot["pedidoId"])
            itens = kots_repo.itens_do_kot(self._conn, kot_id)
            n = kots_repo.registrar_reimpressao(self._conn, kot_id)
            b = lay.montar_kot(
                self._identificacao_mesa(pedido),
                datetime.now().strftime("%H:%M"),
                itens,
                garcom=self._nome_garcom(pedido),
                ticket=pedido.ticket or "",
                kot_numero=kot["numero"],
                estacao=kot["estacao"],
                reimpressao=n,
            )
            destino = kot["estacao"] if kot["estacao"] in ("cozinha", "bar", "caixa") else "cozinha"
            fila_repo.enfileirar(self._conn, destino, b)
            self._disparar_impressao_setor(destino)
            self.sucesso.emit(f"KOT reimpresso (reimpressão nº {n})")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot()
    def reprocessarImpressora(self):
        """Botão 'Reimprimir tudo' do banner: reenfileira os jobs mortos (K-2)."""
        if self._conn is None:
            return
        try:
            self._verificar("imprimir_conferencia")
            from src.db.repos import fila_impressao as fila_repo

            n = fila_repo.reenfileirar_mortos(self._conn)
            for setor in ("cozinha", "bar"):
                self._disparar_impressao_setor(setor)
            self._disparar_impressao("caixa")
            self.contextoAlterado.emit()
            self.sucesso.emit(f"{n} job(s) de impressão reenfileirado(s)")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def definirDesconto(self, centavos: int):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if centavos < 0 or centavos > pedido.subtotal_centavos:
                self.erroOcorrido.emit("Desconto deve estar entre 0 e o subtotal")
                return
            if centavos > 0 and pedido.subtotal_centavos > 0:
                from src.db.repos import parametros as param_repo

                limite_pct = param_repo.obter_int(self._conn, "desconto_grande_percentual", 10)
                percentual = (centavos / pedido.subtotal_centavos) * 100
                if percentual > limite_pct:
                    self._verificar("desconto_grande")
                    self._exigir_supervisor("Desconto grande")
                else:
                    self._verificar("desconto_pequeno")
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id, desconto_total=centavos)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))
            self.erro.emit(str(e))

    @Slot(float)
    def definirDescontoPercentual(self, percentual: float):
        """Define desconto em percentual do subtotal."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if percentual < 0 or percentual > 100:
                self.erroOcorrido.emit("Percentual deve estar entre 0 e 100")
                return
            centavos = aplicar_percentual(pedido.subtotal_centavos, percentual)
            self.definirDesconto(centavos)
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))

    @Slot(bool)
    def alternarTaxaServico(self, ativo: bool):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            if ativo:
                from src.db.repos import parametros as parametros_repo

                pct = parametros_repo.obter_int(self._conn, "taxa_servico_percentual", 10)
            else:
                pct = None
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id, taxa_servico_pct=pct)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str)
    def definirCpf(self, texto: str):
        if self._conn is None or self._pedido_atual_id is None:
            return
        digitos = "".join(c for c in texto if c.isdigit())
        if digitos:
            from src.domain.seguranca import validar_cnpj, validar_cpf

            if len(digitos) == 11 and not validar_cpf(digitos):
                self.erroOcorrido.emit("CPF inválido (dígito verificador incorreto)")
                return
            if len(digitos) == 14 and not validar_cnpj(digitos):
                self.erroOcorrido.emit("CNPJ inválido (dígito verificador incorreto)")
                return
            if len(digitos) not in (11, 14):
                self.erroOcorrido.emit("CPF/CNPJ inválido")
                return
        pedidos_repo.definir_cliente_doc(self._conn, self._pedido_atual_id, digitos or None)
        self.pedidoAlterado.emit()
        self.contextoAlterado.emit()

    @Slot(str)
    def cancelarPedidoAtual(self, motivo: str):
        """Cancela a venda de balcão inteira antes do fechamento."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        if len(motivo.strip()) < 5:
            self.erroOcorrido.emit("Motivo do cancelamento deve ter pelo menos 5 caracteres")
            return
        try:
            self._verificar("cancelar_pedido")
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            # Exige supervisor se houver item enviado para cozinha
            tem_enviado = any(it.impresso_cozinha for it in pedido.itens if not it.cancelado_em)
            if tem_enviado:
                self._exigir_supervisor("Cancelamento de pedido com itens enviados")
            pedidos_repo.cancelar_pedido(self._conn, self._pedido_atual_id, motivo, self._papel_atual)
            self._pedido_atual_id = None
            self._mesa_atual_id = None
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()
            self.contextoAlterado.emit()
            self.avisoSucesso.emit("Pedido cancelado")
        except RegraDeNegocioError as e:
            self.erroOcorrido.emit(str(e))
            self.erro.emit(str(e))

    @Slot(result="QVariant")
    def gerarPagamentosPorItem(self):
        """Gera lista de pagamentos dividindo por item do pedido.

        Retorna lista de maps {forma: 'dinheiro', valor: centavos, descricao: nome_do_item}.
        """
        if self._conn is None or self._pedido_atual_id is None:
            return []
        try:
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            pagamentos = []
            for item in pedido.itens:
                if item.cancelado_em:
                    continue
                valor = (
                    multiplicar_centavos(
                        item.preco_unitario_centavos + sum(a["preco_centavos"] for a in item.adicionais),
                        item.quantidade,
                    )
                    - item.desconto_centavos
                )
                if valor > 0:
                    pagamentos.append(
                        {
                            "forma": "dinheiro",
                            "valor": valor,
                            "descricao": f"{item.nome_produto} ({item.quantidade}x)",
                        }
                    )
            # Adiciona taxa de serviço e desconto como linhas separadas se houver
            if pedido.acrescimo_centavos > 0:
                pagamentos.append(
                    {
                        "forma": "dinheiro",
                        "valor": pedido.acrescimo_centavos,
                        "descricao": "Taxa de serviço",
                    }
                )
            for campo, rotulo in (
                ("taxa_entrega_centavos", "Entrega"),
                ("couvert_centavos", "Couvert"),
                ("rolha_centavos", "Rolha"),
            ):
                valor_extra = getattr(pedido, campo, 0) or 0
                if valor_extra > 0:
                    pagamentos.append(
                        {
                            "forma": "dinheiro",
                            "valor": valor_extra,
                            "descricao": rotulo,
                        }
                    )
            if pedido.desconto_centavos > 0:
                pagamentos.append(
                    {
                        "forma": "dinheiro",
                        "valor": -pedido.desconto_centavos,
                        "descricao": "Desconto",
                    }
                )
            return pagamentos
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return []

    @Slot(str, str, str, result=bool)
    def abrirDelivery(self, entregador: str, taxa_entrega_texto: str, endereco: str):
        """Abre pedido de delivery já com entregador/taxa/endereço (M2/V-3)."""
        if self._conn is None:
            return False
        try:
            taxa_entrega_centavos = parse_taxa_entrega(taxa_entrega_texto)
        except ValueError as e:
            self.erro.emit(str(e) if str(e) else "Taxa de entrega inválida.")
            return False
        try:
            self._verificar("lancar_item")
            turno = caixa_repo.turno_aberto(self._conn)
            if turno is None:
                self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                return False
            # Não abandona um pedido aberto com itens (mesma guarda de novaVendaBalcao)
            if self._pedido_atual_id is not None:
                atual = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
                if atual.subtotal_centavos > 0:
                    self.erro.emit("Feche ou cancele o pedido atual antes de abrir outro.")
                    return False
            pid = pedidos_repo.abrir_pedido(self._conn, "delivery", turno.id)
            self._pedido_atual_id = pid
            self._mesa_atual_id = None
            self._conn.execute(
                """UPDATE pedidos SET entregador = ?, taxa_entrega_centavos = ?,
                   endereco_entrega = ?, status_entrega = 'preparo' WHERE id = ?""",
                (entregador or None, taxa_entrega_centavos, endereco or None, pid),
            )
            pedidos_repo.recalcular(self._conn, pid)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Delivery aberto")
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    @Slot(str, str, str)
    def configurarDelivery(self, entregador: str, taxa_entrega_texto: str, endereco: str):
        """Configura dados de delivery no pedido atual.

        A taxa de entrega passa a compor o total (``recalcular`` soma
        ``taxa_entrega_centavos`` ao total do pedido).
        """
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            taxa_entrega_centavos = parse_taxa_entrega(taxa_entrega_texto)
        except ValueError as e:
            self.erro.emit(str(e) if str(e) else "Taxa de entrega inválida.")
            return
        try:
            # Não reseta status_entrega: edição não volta o andamento da entrega
            self._conn.execute(
                """UPDATE pedidos SET entregador = ?, taxa_entrega_centavos = ?,
                   endereco_entrega = ? WHERE id = ?""",
                (entregador or None, taxa_entrega_centavos, endereco or None, self._pedido_atual_id),
            )
            pedidos_repo.recalcular(self._conn, self._pedido_atual_id)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Delivery configurado")
        except Exception as e:
            self.erro.emit(str(e))

    @Slot(result="QVariantMap")
    def dadosDelivery(self) -> dict:
        """Entregador, taxa e endereço atuais do pedido (pré-preenche a edição).

        Sem isso, abrir "Editar entrega" mostrava campos vazios e confirmar
        gravava os dados em branco por cima dos existentes.
        """
        if self._conn is None or self._pedido_atual_id is None:
            return {}
        row = self._conn.execute(
            "SELECT entregador, taxa_entrega_centavos, endereco_entrega FROM pedidos WHERE id = ?",
            (self._pedido_atual_id,),
        ).fetchone()
        if row is None:
            return {}
        return {
            "entregador": row[0] or "",
            "taxaCentavos": row[1] or 0,
            "endereco": row[2] or "",
        }

    @Slot(str)
    def atualizarStatusEntrega(self, status: str):
        """Atualiza status de entrega: preparo, saiu, entregue."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        if status not in ("preparo", "saiu", "entregue"):
            self.erro.emit(f"Status inválido: {status}")
            return
        self._conn.execute(
            "UPDATE pedidos SET status_entrega = ? WHERE id = ?",
            (status, self._pedido_atual_id),
        )
        self.pedidoAlterado.emit()
        self.contextoAlterado.emit()
        self.sucesso.emit(f"Status de entrega: {status}")

    @Slot(int, int, int, str, result=bool)
    def abrirComandaMesa(self, mesa_id: int, pessoas: int, garcom_id: int, ticket: str = "") -> bool:
        """Abre comanda adicional na mesa (F-018); garcom_id 0 = operador atual."""
        if self._conn is None:
            return False
        try:
            self._verificar("lancar_item")
            turno = caixa_repo.turno_aberto(self._conn)
            if turno is None:
                self.erro.emit("Não há turno de caixa aberto. Abra o caixa primeiro.")
                return False
            pid = pedidos_repo.abrir_pedido(
                self._conn,
                "salao",
                turno.id,
                mesa_id=mesa_id,
                pessoas_qtd=pessoas,
                garcom_id=garcom_id or self._usuario_atual_id or None,
                ticket=ticket or None,
                permitir_mesa_ocupada=True,
            )
            self._pedido_atual_id = pid
            self._mesa_atual_id = mesa_id
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()
            self.sucesso.emit("Comanda aberta")
            return True
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return False

    @Slot(result="QVariant")
    def listarPedidosAbertos(self):
        """Destinos p/ mover item: pedidos abertos com mesa/ticket/total."""
        if self._conn is None:
            return []
        return pedidos_repo.listar_pedidos_abertos(self._conn)

    @Slot(int, result="QVariant")
    def listarComandasMesa(self, mesa_id: int):
        if self._conn is None:
            return []
        return [
            {
                "id": p.id,
                "ticket": p.ticket or "",
                "totalCentavos": p.total_centavos,
                "pessoas": p.pessoas_qtd,
                "estado": p.estado,
            }
            for p in pedidos_repo.listar_comandas_da_mesa(self._conn, mesa_id)
        ]

    @Slot()
    def solicitarPreConta(self):
        """estado ativo -> pre_conta (V-4); inválida levanta erro traduzido."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("solicitar_pre_conta")
            pedidos_repo.solicitar_pre_conta(self._conn, self._pedido_atual_id, self._usuario_atual_id)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Pré-conta solicitada")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))

    @Slot()
    def voltarPreConta(self):
        """pre_conta -> aberto (voltar ao consumo exige supervisor)."""
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("solicitar_pre_conta")
            self._exigir_supervisor("Voltar da pré-conta ao consumo")
            pedidos_repo.voltar_pre_conta(self._conn, self._pedido_atual_id, self._usuario_atual_id)
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Pedido voltou ao consumo")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))

    @Slot(int)
    def definirCouvertPorPessoa(self, centavos_por_pessoa: int):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("lancar_item")
            pedidos_repo.definir_couvert_por_pessoa(self._conn, self._pedido_atual_id, centavos_por_pessoa)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int)
    def definirRolha(self, centavos: int):
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("lancar_item")
            pedidos_repo.definir_rolha(self._conn, self._pedido_atual_id, centavos)
            self.pedidoAlterado.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    def _identificacao_mesa(self, pedido) -> str:
        if not pedido.mesa_id:
            return "Balcão"
        from src.db.repos import mesas as mesas_repo

        return str(mesas_repo.obter_mesa(self._conn, pedido.mesa_id).numero)

    def _enfileirar_recibo(
        self, pedido, pagamentos, troco_centavos: int, reimpressao: int = 0, ajuste_centavos: int = 0
    ):
        from src.db.repos import config_emitente as config_repo
        from src.db.repos import fila_impressao as fila_repo
        from src.domain.dinheiro import formatar_brl
        from src.services import escpos_layout as lay

        cfg = config_repo.obter(self._conn)
        itens = _itens_para_impressao(pedido)
        b = lay.recibo_fechamento(
            emitente_nome=cfg.nome_fantasia or cfg.razao_social,
            pedido_id=pedido.id,
            itens=itens,
            pagamentos=[(f, formatar_brl(v)) for f, v in pagamentos],
            troco=formatar_brl(troco_centavos),
            total=formatar_brl(pedido.total_centavos),
            reimpressao=reimpressao,
            ajuste_arredondamento=(formatar_brl(ajuste_centavos) if ajuste_centavos > 0 else ""),
        )
        fila_repo.enfileirar(self._conn, "caixa", b)
        self._disparar_impressao("caixa")

    @staticmethod
    def _pagamentos_novos(pagamentos: list) -> list:
        """Só os lançamentos ainda não persistidos (sem ``id``).

        A tela de fechamento mistura os já salvos (retomada pós-restart, com
        id) com os novos; reenviar os persistidos duplicaria a cobrança.
        """
        return [p for p in pagamentos if not (isinstance(p, dict) and p.get("id"))]

    @staticmethod
    def _pagamento_de_map(p: dict) -> pgto.Pagamento:
        return pgto.Pagamento(
            forma=p["forma"],
            valor=int(p["valor"]),
            bandeira=p.get("bandeira") or None,
            autorizacao=p.get("autorizacao") or None,
            parcelas=int(p.get("parcelas") or 1),
            contactless=bool(p.get("contactless", False)),
            instituicao_cnpj=p.get("instituicaoCnpj") or None,
        )

    @Slot(list)
    def registrarPagamentosParciais(self, pagamentos: list):
        """Lança os pagamentos da lista como parciais persistidos (M4).

        Retomável após restart: as linhas ficam no banco e a tela recarrega
        via listarPagamentosPedido. Se a soma quitar, fecha e emite recibo.
        """
        if self._conn is None or self._pedido_atual_id is None:
            return
        try:
            self._verificar("fechar_comanda")
            novos = self._pagamentos_novos(pagamentos)
            if not novos:
                return
            from src.db.repos import parametros as parametros_repo

            emitido_auto = parametros_repo.obter(self._conn, "emitir_nfce_automatico", "0") == "1"
            # Pagamento parcial exige pré-conta: solicitar se ainda não pedida
            pedido_atual = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if pedido_atual.estado not in (
                "pre_conta",
                "aguardando_pagamento",
                "parcialmente_pago",
            ):
                pedidos_repo.solicitar_pre_conta(self._conn, self._pedido_atual_id, self._usuario_atual_id)
            ultimo: dict = {}
            for p in novos:
                ultimo = pedidos_repo.pagar_parcial(
                    self._conn,
                    self._pedido_atual_id,
                    self._pagamento_de_map(p),
                    self._usuario_atual_id,
                    criar_documento_fiscal=emitido_auto,
                )
                if ultimo.get("quitado"):
                    break
            if ultimo.get("quitado"):
                pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
                rows = pedidos_repo.listar_pagamentos(self._conn, pedido.id)
                try:
                    n_recibo = self._contar_reimpressao("recibo", pedido.id)
                    self._enfileirar_recibo(
                        pedido,
                        [(r["forma"], r["valor"]) for r in rows],
                        sum(r["troco"] for r in rows),
                        reimpressao=n_recibo,
                        ajuste_centavos=sum(r["ajusteArredondamento"] for r in rows),
                    )
                except Exception as e:
                    import logging

                    logging.getLogger("kpdv").warning(f"Falha ao enfileirar recibo: {e}")
                if not self._disparar_emissao_nfce():
                    self.vendaFechada.emit(pedido.id)
                self._pedido_atual_id = None
                self._mesa_atual_id = None
                self.mesaAlterada.emit()
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Pagamento registrado")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))
            self.erroOcorrido.emit(str(e))

    @Slot(result="QVariant")
    def listarPagamentosPedido(self):
        """Pagamentos confirmados do pedido atual (retomada pós-restart)."""
        if self._conn is None or self._pedido_atual_id is None:
            return []

        return [
            {
                "id": r["id"],
                "forma": r["forma"],
                "valor": r["valor"],
                "parcelas": r["parcelas"],
                "contactless": r["contactless"],
                "bandeira": r["bandeira"] or "",
                "autorizacao": r["autorizacao"] or "",
            }
            for r in pedidos_repo.listar_pagamentos(self._conn, self._pedido_atual_id)
        ]

    @Slot(int, str)
    def cancelarPagamento(self, pagamento_id: int, motivo: str):
        """Cancela pagamento confirmado por engano (permissão + auditoria, M4)."""
        if self._conn is None:
            return
        try:
            self._verificar("cancelar_pagamento")

            pedidos_repo.cancelar_pagamento(
                self._conn,
                pagamento_id,
                self._usuario_atual_id,
                motivo,
                self._papel_atual,
            )
            self.pedidoAlterado.emit()
            self.contextoAlterado.emit()
            self.sucesso.emit("Pagamento cancelado")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))
            self.erroOcorrido.emit(str(e))

    def _disparar_emissao_nfce(self) -> bool:
        """Dispara o worker de NFC-e se o automático estiver ligado; True se disparou."""
        if self._motor_fiscal is None or self._pedido_atual_id is None:
            return False
        from src import config
        from src.db.repos import parametros as params_repo

        if params_repo.obter(self._conn, "emitir_nfce_automatico", "0") != "1":
            return False
        worker = EmitirNfceWorker(
            db_path=str(config.db_path()),
            pedido_id=self._pedido_atual_id,
            motor=self._motor_fiscal,
        )
        worker.signals.resultado.connect(self._on_nota_emitida)
        worker.signals.erro.connect(self.erro.emit)
        self._threadpool.start(worker)
        return True

    @Slot(str, result="QVariant")
    def listarItensKds(self, estacao: str = ""):
        """Itens em produção/serviço para a tela KDS (M3)."""
        if self._conn is None:
            return []
        try:
            # Leitura não audita (o _verificar gravaria auditoria a cada refresh do KDS)
            seg.exigir_papel("enviar_cozinha", self._papel_atual, self._conn)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return []
        return pedidos_repo.listar_itens_kds(self._conn, estacao if estacao in ("cozinha", "bar", "caixa") else None)

    @Slot(int)
    def marcarItemPronto(self, item_id: int):
        """Cozinha conclui o item (KDS): sent -> ready."""
        if self._conn is None:
            return
        try:
            self._verificar("item_pronto")
            pedidos_repo.marcar_item_pronto(self._conn, item_id, self._usuario_atual_id)
            self.pedidoAlterado.emit()
            self.sucesso.emit("Item marcado como pronto")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))

    @Slot(int)
    def marcarItemServido(self, item_id: int):
        """Salão serve o item (KDS): ready -> served."""
        if self._conn is None:
            return
        try:
            self._verificar("item_servido")
            pedidos_repo.marcar_item_servido(self._conn, item_id, self._usuario_atual_id)
            self.pedidoAlterado.emit()
            self.sucesso.emit("Item marcado como servido")
        except (RegraDeNegocioError, InvalidTransitionError) as e:
            self.erro.emit(str(e))

    @Slot(list)
    def fecharEEmitir(self, pagamentos: list):
        """Fecha o pedido com pagamentos e dispara emissão NFC-e.

        `pagamentos`: lista de maps {forma, valor, bandeira?, autorizacao?}
        """
        if self._conn is None or self._pedido_atual_id is None:
            self.erro.emit("Nenhum pedido aberto")
            return
        try:
            self._verificar("fechar_comanda")
            self._verificar("emitir_nfce")

            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if pedido.total_centavos <= 0:
                self.erro.emit("Pedido sem itens ou total zero")
                return

            # Converte pagamentos QML → domain (só os ainda não persistidos)
            pgtos = [self._pagamento_de_map(p) for p in self._pagamentos_novos(pagamentos)]

            # Rascunho fiscal nasce na transação do fechamento (§11.4) quando auto
            from src.db.repos import parametros as params_repo

            emitido_auto = params_repo.obter(self._conn, "emitir_nfce_automatico", "0") == "1"

            # Fecha o pedido (transação atômica)
            resultado = pedidos_repo.fechar_pedido(
                self._conn,
                self._pedido_atual_id,
                pgtos,
                criar_documento_fiscal=emitido_auto,
            )
            if not resultado.quitado:
                self.pagamentoInsuficiente.emit(resultado.restante)
                self.erro.emit("Pagamento insuficiente")
                return

            # Recibo térmico simples do fechamento (V-4; reimpressão numerada)
            try:
                n_recibo = self._contar_reimpressao("recibo", pedido.id)
                self._enfileirar_recibo(
                    pedido,
                    [(p.forma, p.valor) for p in pgtos],
                    resultado.troco,
                    reimpressao=n_recibo,
                    ajuste_centavos=resultado.troco_ajuste,
                )
            except Exception as e:
                import logging

                logging.getLogger("kpdv").warning(f"Falha ao enfileirar recibo: {e}")

            # Emissão automática NFC-e (parâmetro emitir_nfce_automatico)
            if self._disparar_emissao_nfce():
                pass
            else:
                # Sem worker, a tela não recebe notaEmitida: avisa que a venda fechou,
                # para a tela liberar o botão de finalizar.
                self.vendaFechada.emit(pedido.id)

            # Venda concluída: não deixar o controller apontando para o
            # pedido já fechado (uma segunda chamada fecharia de novo).
            self._pedido_atual_id = None
            self._mesa_atual_id = None
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()

        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(object)
    def _on_nota_emitida(self, resultado: dict):
        self.notaEmitida.emit(resultado.get("pedido_id", 0))

    @Slot(int, object)
    def emitirNfe55(self, cliente_id: int, pagamentos: list):
        """Emite NF-e modelo 55 para o pedido atual com cliente PJ/PF.

        `pagamentos`: lista de maps {forma, valor, bandeira?, autorizacao?}
        """
        if self._conn is None or self._pedido_atual_id is None:
            self.erro.emit("Nenhum pedido aberto")
            return
        try:
            self._verificar("emitir_nfce")  # mesma permissão
            if self._motor_fiscal is None:
                self.erro.emit("Motor fiscal não configurado")
                return

            # Converte pagamentos QML → domain (só os ainda não persistidos)
            pgtos = [self._pagamento_de_map(p) for p in self._pagamentos_novos(pagamentos)]

            # Garante que o pedido está fechado e quitado
            pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
            if pedido.status != "fechado":
                # Fecha o pedido primeiro
                resultado_fechamento = pedidos_repo.fechar_pedido(self._conn, self._pedido_atual_id, pgtos)
                if not resultado_fechamento.quitado:
                    self.pagamentoInsuficiente.emit(resultado_fechamento.restante)
                    self.erro.emit("Pagamento insuficiente")
                    return

            # Dispara worker de emissão NF-e 55
            from src import config

            worker = EmitirNfe55Worker(
                db_path=str(config.db_path()),
                pedido_id=self._pedido_atual_id,
                cliente_id=cliente_id,
                motor=self._motor_fiscal,
            )
            worker.signals.resultado.connect(self._on_nota_emitida)
            worker.signals.erro.connect(self.erro.emit)
            self._threadpool.start(worker)
            self.sucesso.emit("Emissão NF-e 55 iniciada")
            self._pedido_atual_id = None
            self._mesa_atual_id = None
            self.pedidoAlterado.emit()
            self.mesaAlterada.emit()

        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    # ---------- Properties ----------

    @Property(int, notify=pedidoAlterado)
    def pedidoAtualId(self) -> int | None:
        return self._pedido_atual_id

    @Property(int, notify=mesaAlterada)
    def mesaAtualId(self) -> int | None:
        return self._mesa_atual_id

    @Property(str, notify=contextoAlterado)
    def tipoPedido(self) -> str:
        if self._pedido_atual_id is None or self._conn is None:
            return ""
        pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
        return pedido.tipo

    @Property(str, notify=contextoAlterado)
    def estadoPedido(self) -> str:
        if self._pedido_atual_id is None or self._conn is None:
            return ""
        return pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id).estado

    @Property(str, notify=contextoAlterado)
    def statusEntrega(self) -> str:
        if self._pedido_atual_id is None or self._conn is None:
            return ""
        row = self._conn.execute("SELECT status_entrega FROM pedidos WHERE id = ?", (self._pedido_atual_id,)).fetchone()
        return (row["status_entrega"] if row else "") or ""

    @Property(str, notify=contextoAlterado)
    def mesaIdentificacao(self) -> str:
        if self._mesa_atual_id is None or self._conn is None:
            return "Balcão"
        from src.db.repos import mesas as mesas_repo

        mesa = mesas_repo.obter_mesa(self._conn, self._mesa_atual_id)
        return f"Mesa {mesa.numero}"

    @Property(int, notify=contextoAlterado)
    def pessoasQtd(self) -> int:
        if self._pedido_atual_id is None or self._conn is None:
            return 1
        row = self._conn.execute("SELECT pessoas_qtd FROM pedidos WHERE id = ?", (self._pedido_atual_id,)).fetchone()
        return row["pessoas_qtd"] if row else 1

    @Property(str, notify=contextoAlterado)
    def cpfCliente(self) -> str:
        if self._pedido_atual_id is None or self._conn is None:
            return ""
        pedido = pedidos_repo.obter_pedido(self._conn, self._pedido_atual_id)
        return pedido.cliente_cpf_cnpj or ""

    @Property(bool, notify=contextoAlterado)
    def caixaAberto(self) -> bool:
        if self._conn is None:
            return False
        turno = caixa_repo.turno_aberto(self._conn)
        return turno is not None

    @Property(int, notify=contextoAlterado)
    def impressaoPendentes(self) -> int:
        """Numero de jobs pendentes na fila de impressao (fase 2, passo 4)."""
        if self._conn is None:
            return 0
        from src.db.repos import fila_impressao as fila_repo

        return fila_repo.contar_pendentes(self._conn)

    @Property(int, notify=contextoAlterado)
    def impressaoComErro(self) -> int:
        """Jobs mortos (retries esgotados) — banner 'impressora offline' (K-2)."""
        if self._conn is None:
            return 0
        from src.db.repos import fila_impressao as fila_repo

        return fila_repo.contar_mortos(self._conn)
