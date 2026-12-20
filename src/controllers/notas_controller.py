"""NotasController — ações em notas fiscais (reimprimir, cancelar, etc.). Plano 08/09/11."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db import database
from src.db.repos import auditoria as auditoria_repo
from src.db.repos import notas as notas_repo
from src.domain import contingencia as cont
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError
from src.services.exportacao_xml import exportar_mes
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


def _fmt_reais(centavos: int) -> str:
    """Centavos -> texto monetário com 2 casas, sem float (Decimal exato)."""
    return f"{Decimal(int(centavos)) / 100:.2f}"


class _NotasSignals(QObject):
    resultado = Signal(object)
    erro = Signal(str)


class _CancelarNotaWorker(QRunnable):
    def __init__(self, db_path: str, nota_id: int, motor, justificativa: str):
        super().__init__()
        self._db_path = db_path
        self._nota_id = nota_id
        self._motor = motor
        self._justificativa = justificativa
        self.signals = _NotasSignals()

    def run(self):
        from src import config

        conn = database.connect(self._db_path)
        try:
            nota = notas_repo.obter_nota(conn, self._nota_id)

            # Valida janela da UF do emitente (SP/PE/PB em fiscal_uf, F-6)
            from src.db.repos import config_emitente as config_repo
            from src.domain.contingencia import NotaCancelamentoInfo, pode_cancelar
            from src.domain.erros import ValidationError
            from src.services.fiscal_uf import obter_uf_config

            try:
                janela_min = obter_uf_config(config_repo.obter(conn).uf).janela_cancelamento_min
                info = NotaCancelamentoInfo(
                    status=nota.status,
                    autorizada_em=datetime.fromisoformat(nota.autorizada_em) if nota.autorizada_em else None,
                    papel="admin",  # Supervisor já validou no controller
                )
                pode, motivo = pode_cancelar(info, datetime.now(), janela_min=janela_min)
                if not pode:
                    self.signals.erro.emit(motivo)
                    return
            except (ValidationError, ValueError) as e:
                self.signals.erro.emit(f"Erro ao validar cancelamento: {e}")
                return

            resultado = self._motor.cancelar(nota.chave_acesso or "", nota.protocolo or "", self._justificativa)
            if resultado.status.value in ("cancelada",):
                # Salva XML de cancelamento se disponível
                xml_cancel_path = ""
                if resultado.xml:
                    # Mesmo layout/nome que a exportação procura:
                    # xml/<AAAA-MM>/<chave>-cancelamento.xml
                    xml_dir = config.xml_dir(datetime.now().strftime("%Y-%m"))
                    xml_dir.mkdir(parents=True, exist_ok=True)
                    nome_cancel = (
                        f"{nota.chave_acesso}-cancelamento.xml"
                        if nota.chave_acesso
                        else f"cancelamento-{nota.serie}-{nota.numero}.xml"
                    )
                    xml_cancel_path = str(xml_dir / nome_cancel)
                    Path(xml_cancel_path).write_text(resultado.xml, encoding="utf-8")
                notas_repo.cancelar_nota(
                    conn,
                    self._nota_id,
                    self._justificativa,
                    resultado.protocolo or "",
                    xml_cancel_path,
                )
                # Estorna o estoque do pedido cancelado
                from src.db.repos import estoque_repo

                try:
                    estoque_repo.estornar_estoque_pedido(conn, nota.pedido_id)
                except Exception as estorno_err:
                    import logging

                    logging.getLogger("kpdv").warning(
                        f"Falha ao estornar estoque do pedido {nota.pedido_id}: {estorno_err}"
                    )
                self.signals.resultado.emit({"ok": True, "nota_id": self._nota_id})
            else:
                self.signals.erro.emit(resultado.motivo_sefaz or "Falha no cancelamento")
        except Exception as e:
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


class _InutilizarWorker(QRunnable):
    def __init__(self, db_path: str, motor, serie: int, num_ini: int, num_fim: int, justificativa: str):
        super().__init__()
        self._db_path = db_path
        self._motor = motor
        self._serie = serie
        self._num_ini = num_ini
        self._num_fim = num_fim
        self._justificativa = justificativa
        self.signals = _NotasSignals()

    def run(self):
        from src.db.repos import config_emitente as config_repo

        conn = database.connect(self._db_path)
        try:
            resultado = self._motor.inutilizar(self._serie, self._num_ini, self._num_fim, self._justificativa)
            if resultado.status.value == "inutilizada":
                cfg = config_repo.obter(conn)
                notas_repo.inutilizar_numeracao(
                    conn,
                    self._serie,
                    self._num_ini,
                    self._num_fim,
                    cfg.ambiente,
                    self._justificativa,
                )
                self.signals.resultado.emit({"ok": True})
            else:
                self.signals.erro.emit(resultado.motivo_sefaz or "Falha na inutilização")
        except Exception as e:
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


class _ReenviarNotaWorker(QRunnable):
    def __init__(self, db_path: str, nota_id: int, motor):
        super().__init__()
        self._db_path = db_path
        self._nota_id = nota_id
        self._motor = motor
        self.signals = _NotasSignals()

    def run(self):
        from src.services.fiscal_service import StatusNota

        conn = database.connect(self._db_path)
        try:
            nota = notas_repo.obter_nota(conn, self._nota_id)
            if not nota.caminho_xml:
                self.signals.erro.emit("Nota sem XML salvo")
                return
            xml_path = Path(nota.caminho_xml)
            if not xml_path.exists():
                self.signals.erro.emit("Arquivo XML não encontrado")
                return
            xml = xml_path.read_text(encoding="utf-8")
            resultado = self._motor.transmitir_contingencia(xml)
            # Fase 2, passo 6: cStat 204 (duplicidade) → consultar e sincronizar
            if resultado.codigo_status_sefaz == "204":
                consulta = self._motor.consultar(nota.chave_acesso or "")
                if consulta.status == StatusNota.AUTORIZADA:
                    notas_repo.atualizar_autorizada(
                        conn,
                        self._nota_id,
                        chave_acesso=nota.chave_acesso or "",
                        protocolo=consulta.protocolo or "",
                        url_qrcode=consulta.url_qrcode,
                        caminho_xml=str(xml_path),
                        autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    self.signals.resultado.emit({"ok": True, "nota_id": self._nota_id})
                    return
            if resultado.status == StatusNota.AUTORIZADA:
                if resultado.xml:
                    xml_path.write_text(resultado.xml, encoding="utf-8")
                notas_repo.atualizar_autorizada(
                    conn,
                    self._nota_id,
                    chave_acesso=resultado.chave_acesso or nota.chave_acesso or "",
                    protocolo=resultado.protocolo or "",
                    url_qrcode=resultado.url_qrcode,
                    caminho_xml=str(xml_path),
                    autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                )
                self.signals.resultado.emit({"ok": True, "nota_id": self._nota_id})
            else:
                notas_repo.incrementar_tentativa(conn, self._nota_id)
                self.signals.erro.emit(resultado.motivo_sefaz or "Falha no reenvio")
        except Exception as e:
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


@QmlElement
class NotasController(BaseViewModel):
    notasAlteradas = Signal()
    erro = Signal(str)
    sucesso = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._motor = None
        self._threadpool = QThreadPool.globalInstance()
        self._supervisor_auth = None
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def _verificar(self, acao: str):
        """Exige papel para a ação fiscal (inutilizar/reenviar/exportar antes não checavam)."""
        seg.exigir_papel(acao, self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao)

    def set_motor(self, motor):
        self._motor = motor

    def set_supervisor_auth(self, supervisor_auth):
        self._supervisor_auth = supervisor_auth

    def _exigir_supervisor(self, acao: str):
        """Exige e consome authorization de supervisor (uso único).

        Fase 2, passo 11: falha fechada — nega se não houver auth configurada.
        """
        auth = getattr(self, "_supervisor_auth", None)
        if auth is None or not auth.consumir(acao):
            raise RegraDeNegocioError(f"{acao} requer authorization de supervisor. Peça a um admin para autorizar.")

    @Slot(int, str)
    def cancelarNota(self, nota_id: int, justificativa: str):
        if self._conn is None or self._motor is None:
            self.erro.emit("Motor fiscal não configurado")
            return
        try:
            cont.validar_justificativa(justificativa)
            self._verificar("cancelar_nfce")
            self._exigir_supervisor("Cancelamento de NFC-e")
            nota = notas_repo.obter_nota(self._conn, nota_id)
            if nota.status != "autorizada":
                self.erro.emit(f"Nota está {nota.status}, não pode ser cancelada")
                return
            from src import config

            worker = _CancelarNotaWorker(str(config.db_path()), nota_id, self._motor, justificativa)
            worker.signals.resultado.connect(
                lambda _: {
                    self.sucesso.emit("NFC-e cancelada"),
                    self.notasAlteradas.emit(),
                }
            )
            worker.signals.erro.connect(self.erro.emit)
            self._threadpool.start(worker)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, int, int, str)
    def inutilizarFaixa(self, serie: int, num_ini: int, num_fim: int, justificativa: str):
        if self._conn is None or self._motor is None:
            self.erro.emit("Motor fiscal não configurado")
            return
        try:
            cont.validar_justificativa(justificativa)
            self._verificar("inutilizar")
            from src import config

            worker = _InutilizarWorker(str(config.db_path()), self._motor, serie, num_ini, num_fim, justificativa)
            worker.signals.resultado.connect(lambda _: self.sucesso.emit("Numeração inutilizada"))
            worker.signals.erro.connect(self.erro.emit)
            self._threadpool.start(worker)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str)
    def exportarMes(self, ano_mes: str):
        if self._conn is None:
            return
        try:
            self._verificar("exportar_relatorios")
            path = exportar_mes(self._conn, ano_mes)
            self.sucesso.emit(f"XMLs exportados para {path}")
        except Exception as e:
            self.erro.emit(str(e))

    @Slot(int)
    def reenviarNota(self, nota_id: int):
        """Reenvia uma nota em contingência para a SEFAZ."""
        if self._conn is None or self._motor is None:
            self.erro.emit("Motor fiscal não configurado")
            return
        try:
            self._verificar("emitir_nfce")
            nota = notas_repo.obter_nota(self._conn, nota_id)
            if nota.status != "contingencia":
                self.erro.emit(f"Nota está {nota.status}, não está em contingência")
                return
            from src import config

            worker = _ReenviarNotaWorker(str(config.db_path()), nota_id, self._motor)
            worker.signals.resultado.connect(lambda _: self.sucesso.emit("Nota reenviada"))
            worker.signals.erro.connect(self.erro.emit)
            self._threadpool.start(worker)
        except Exception as e:
            self.erro.emit(str(e))

    @Slot(int)
    def reimprimirDanfe(self, nota_id: int):
        """Reimprime o DANFE de uma nota com dados reais do pedido."""
        if self._conn is None:
            return
        try:
            self._verificar("emitir_nfce")
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import fila_impressao as fila_repo
            from src.db.repos import pedidos as pedidos_repo
            from src.services import danfe_layout

            nota = notas_repo.obter_nota(self._conn, nota_id)
            cfg = config_repo.obter(self._conn)
            pedido = pedidos_repo.obter_pedido(self._conn, nota.pedido_id)

            from src.domain.dinheiro import multiplicar_centavos

            itens = [
                {
                    "codigo": str(it.produto_id),
                    "descricao": it.nome_produto,
                    "qtd": str(it.quantidade),
                    "unidade": "UN",
                    "valor_unit": _fmt_reais(it.preco_unitario_centavos),
                    "valor_total": _fmt_reais(
                        multiplicar_centavos(
                            it.preco_unitario_centavos
                            + sum(a["preco_centavos"] for a in it.adicionais),
                            it.quantidade,
                        )
                        - it.desconto_centavos
                    ),
                }
                for it in pedido.itens
                if not it.cancelado_em
            ]

            rows_pg = self._conn.execute(
                """SELECT forma, valor_centavos, troco_centavos FROM pagamentos
                   WHERE pedido_id = ? AND status = 'confirmed' ORDER BY id""",
                (pedido.id,),
            ).fetchall()
            pagamentos = [
                {
                    "forma": r["forma"],
                    "valor": _fmt_reais(r["valor_centavos"]),
                    "troco": _fmt_reais(r["troco_centavos"] or 0),
                }
                for r in rows_pg
            ]

            v_outro = (
                pedido.acrescimo_centavos
                + (getattr(pedido, "taxa_entrega_centavos", 0) or 0)
                + (getattr(pedido, "couvert_centavos", 0) or 0)
                + (getattr(pedido, "rolha_centavos", 0) or 0)
            )
            totais = {
                "vProd": _fmt_reais(pedido.subtotal_centavos),
                "vDesc": _fmt_reais(pedido.desconto_centavos),
                "vOutro": _fmt_reais(v_outro),
                "vNF": _fmt_reais(pedido.total_centavos),
            }

            bytes_danfe = danfe_layout.danfe_nfce(
                emitente={
                    "razao_social": cfg.razao_social,
                    "cnpj": cfg.cnpj,
                    "ie": cfg.inscricao_estadual,
                },
                nota={
                    "numero": nota.numero,
                    "serie": nota.serie,
                    "ambiente": nota.ambiente,
                    "emitida_em": nota.emitida_em or "",
                },
                itens=itens,
                pagamentos=pagamentos,
                totais=totais,
                chave_acesso=nota.chave_acesso or "",
                protocolo=nota.protocolo,
                url_qrcode=nota.url_qrcode,
                contingencia=nota.status == "contingencia",
                consumer_doc=pedido.cliente_cpf_cnpj,
            )
            fila_repo.enfileirar(self._conn, "caixa", bytes_danfe)
            self.sucesso.emit("DANFE enfileirado para impressão")
        except Exception as e:
            self.erro.emit(str(e))

    @Slot(int)
    def gerarDanfePdf(self, nota_id: int):
        """Gera o DANFE NF-e 55 em PDF A4 (fallback não térmico, F-7)."""
        if self._conn is None:
            return
        try:
            self._verificar("emitir_nfce")
            from src import config
            from src.db.repos import clientes_repo
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import pedidos as pedidos_repo
            from src.domain.dinheiro import multiplicar_centavos
            from src.services import danfe_pdf

            nota = notas_repo.obter_nota(self._conn, nota_id)
            cfg = config_repo.obter(self._conn)
            pedido = pedidos_repo.obter_pedido(self._conn, nota.pedido_id)
            cliente = (
                clientes_repo.obter_por_id(self._conn, pedido.cliente_id)
                if pedido.cliente_id else None
            )
            itens = [
                {
                    "codigo": str(it.produto_id),
                    "descricao": it.nome_produto,
                    "qtd": str(it.quantidade),
                    "valor_unit": _fmt_reais(it.preco_unitario_centavos),
                    "valor_total": _fmt_reais(
                        multiplicar_centavos(
                            it.preco_unitario_centavos
                            + sum(a["preco_centavos"] for a in it.adicionais),
                            it.quantidade,
                        )
                        - it.desconto_centavos
                    ),
                }
                for it in pedido.itens
                if not it.cancelado_em
            ]
            rows_pg = self._conn.execute(
                """SELECT forma, valor_centavos FROM pagamentos
                   WHERE pedido_id = ? AND status = 'confirmed' ORDER BY id""",
                (pedido.id,),
            ).fetchall()
            pagamentos = [
                {"forma": r["forma"], "valor": _fmt_reais(r["valor_centavos"])}
                for r in rows_pg
            ]
            totais = {
                "vProd": _fmt_reais(pedido.subtotal_centavos),
                "vDesc": _fmt_reais(pedido.desconto_centavos),
                "vOutro": _fmt_reais(pedido.acrescimo_centavos),
                "vNF": _fmt_reais(pedido.total_centavos),
            }
            destino = (
                config.data_dir() / "danfes"
                / f"nfe55-{nota.serie}-{nota.numero}.pdf"
            )
            danfe_pdf.gerar_danfe55_pdf(
                destino,
                emitente={
                    "razao_social": cfg.razao_social, "cnpj": cfg.cnpj,
                    "ie": cfg.inscricao_estadual,
                    "endereco": f"{cfg.logradouro} {cfg.numero} - {cfg.bairro}",
                },
                cliente=(
                    {
                        "nome": cliente.nome_razao_social, "cpf_cnpj": cliente.cpf_cnpj,
                        "logradouro": cliente.logradouro or "", "numero": cliente.numero or "",
                        "bairro": cliente.bairro or "", "municipio": cliente.municipio or "",
                        "uf": cliente.uf or "",
                    }
                    if cliente else {}
                ),
                nota={
                    "numero": nota.numero, "serie": nota.serie,
                    "ambiente": nota.ambiente, "emitida_em": nota.emitida_em or "",
                    "protocolo": nota.protocolo, "chave_acesso": nota.chave_acesso or "",
                },
                itens=itens, pagamentos=pagamentos, totais=totais,
            )
            self.sucesso.emit(f"DANFE PDF gerado: {destino}")
        except Exception as e:
            self.erro.emit(str(e))

    @Slot(int, int, result="QVariant")
    def detectarBuracos(self, serie: int, ambiente: int) -> list:
        """Detecta faixas de numeração ausentes (fase 2, passo 8)."""
        if self._conn is None:
            return []
        from src.domain.contingencia import detectar_buracos

        rows = self._conn.execute(
            "SELECT numero FROM notas_fiscais WHERE serie = ? AND ambiente = ? AND status != 'inutilizada'",
            (serie, ambiente),
        ).fetchall()
        numeros = [r["numero"] for r in rows]
        buracos = detectar_buracos(numeros, serie, ambiente)
        return [{"inicial": b[0], "final": b[1]} for b in buracos]
