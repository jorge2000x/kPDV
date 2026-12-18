"""Workers QRunnable para impressão e emissão fiscal. Plano 07/08/09.

Regra: workers NÃO tocam em objetos da UI. Devolve resultado por sinais
(QObject auxiliar) e grava no SQLite com conexão própria (uma por thread).
"""

from __future__ import annotations

import logging
import sqlite3
import time
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from src.db import database
from src.db.repos import fila_impressao as fila_repo
from src.db.repos import notas as notas_repo
from src.services import printer_service
from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota

logger = logging.getLogger("kpdv.worker")


class _WorkerSignals(QObject):
    resultado = Signal(object)  # resultado genérico
    erro = Signal(str)


class ImpressaoWorker(QRunnable):
    """Consome a fila de impressão de um destino e envia para o transporte."""

    def __init__(self, db_path: str, destino: str, transporte: printer_service.Transporte,
                 max_tentativas: int = 5):
        super().__init__()
        self._db_path = db_path
        self._destino = destino
        self._transporte = transporte
        self._max_tentativas = max_tentativas
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            jobs = fila_repo.proximos_pendentes(conn, self._destino, limite=10)
            for job in jobs:
                if job.tentativas >= self._max_tentativas:
                    continue  # já excedeu, deixa como erro
                try:
                    self._transporte.enviar(job.conteudo_escpos)
                    fila_repo.marcar_impresso(conn, job.id)
                    logger.info(f"Impresso job {job.id} em {self._destino}")
                except printer_service.ErroImpressao as e:
                    fila_repo.registrar_erro(conn, job.id, str(e))
                    logger.warning(f"Falha ao imprimir job {job.id}: {e}")
                    self.signals.erro.emit(str(e))
        finally:
            conn.close()
        self.signals.resultado.emit({"destino": self._destino, "ok": True})


class EmitirNfceWorker(QRunnable):
    """Emite NFC-e para um pedido: reserva número, monta payload, chama motor, grava resultado."""

    def __init__(self, db_path: str, pedido_id: int, motor: MotorFiscal,
                 xml_dir: Path | None = None):
        super().__init__()
        self._db_path = db_path
        self._pedido_id = pedido_id
        self._motor = motor
        self._xml_dir = xml_dir
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import pedidos as pedidos_repo
            from src.domain import fiscal_payload as fp

            cfg = config_repo.obter(conn)
            pedido = pedidos_repo.obter_pedido(conn, self._pedido_id)

            # Transação A: reserva número + cria nota pendente
            serie, numero = config_repo.reservar_proximo_numero_nfce(conn)
            nota_id = notas_repo.criar_pendente(
                conn, self._pedido_id, serie, numero, cfg.ambiente
            )

            # Monta payload neutro
            itens_calc = []
            produtos = []
            for item in pedido.itens:
                if item.cancelado_em:
                    continue
                from src.domain.totais import ItemCalc
                from decimal import Decimal
                itens_calc.append(ItemCalc(
                    qtd=item.quantidade,
                    preco_unit=item.preco_unitario_centavos,
                    desconto=item.desconto_centavos,
                    adicionais=tuple(a["preco_centavos"] for a in item.adicionais),
                ))
                produtos.append({
                    "nome": item.nome_produto,
                    "codigo": str(item.produto_id),
                    "ean": "SEM GTIN",
                    "ncm": "00000000",  # TODO: buscar do cadastro
                    "cfop": "5102",
                    "csosn_ou_cst": "102",
                    "unidade": "UN",
                })

            payload = fp.montar_payload(
                emitente={
                    "razao_social": cfg.razao_social,
                    "cnpj": cfg.cnpj,
                    "ie": cfg.inscricao_estadual,
                    "crt": cfg.crt,
                    "uf": cfg.uf,
                    "codigo_municipio": cfg.codigo_municipio_ibge,
                },
                numero=numero, serie=serie, ambiente=cfg.ambiente,
                itens_calc=itens_calc, produtos=produtos,
                desconto_total=pedido.desconto_centavos,
                taxa_servico_pct=10 if pedido.acrescimo_centavos > 0 else None,
                cpf_cnpj=pedido.cliente_cpf_cnpj,
            )

            # Chama o motor (bloqueante — já em worker)
            resultado: ResultadoFiscal = self._motor.emitir(payload.to_dict())

            # Transação B: grava resultado
            if resultado.status == StatusNota.AUTORIZADA:
                xml_path = self._salvar_xml(resultado.xml, numero, serie)
                notas_repo.atualizar_autorizada(
                    conn, nota_id,
                    chave_acesso=resultado.chave_acesso or "",
                    protocolo=resultado.protocolo or "",
                    url_qrcode=resultado.url_qrcode,
                    caminho_xml=str(xml_path) if xml_path else None,
                )
            elif resultado.status == StatusNota.CONTINGENCIA or resultado.erro_de_rede:
                xml_path = self._salvar_xml(resultado.xml, numero, serie)
                notas_repo.atualizar_contingencia(
                    conn, nota_id,
                    chave_acesso=resultado.chave_acesso or f"CONT-{numero}",
                    caminho_xml=str(xml_path) if xml_path else None,
                )
            else:
                notas_repo.atualizar_rejeitada(
                    conn, nota_id,
                    cstat=resultado.codigo_status_sefaz or "",
                    motivo=resultado.motivo_sefaz or "Erro desconhecido",
                )

            self.signals.resultado.emit({
                "nota_id": nota_id, "status": resultado.status.value,
                "pedido_id": self._pedido_id,
            })

        except Exception as e:
            logger.exception("Erro no worker de emissão")
            self.signals.erro.emit(str(e))
        finally:
            conn.close()

    def _salvar_xml(self, xml: str | None, numero: int, serie: int) -> Path | None:
        if not xml:
            return None
        xml_dir = self._xml_dir or Path.home() / ".local" / "share" / "pdv-restaurante" / "xml"
        mes = datetime.now().strftime("%Y-%m")
        diretorio = xml_dir / mes
        diretorio.mkdir(parents=True, exist_ok=True)
        caminho = diretorio / f"nfe-{serie}-{numero}.xml"
        caminho.write_text(xml, encoding="utf-8")
        import os
        os.chmod(caminho, 0o600)
        return caminho


from datetime import datetime


class ReenviarContingenciaWorker(QRunnable):
    """Reenvia notas em contingência à SEFAZ, uma por vez, em ordem."""

    def __init__(self, db_path: str, motor: MotorFiscal):
        super().__init__()
        self._db_path = db_path
        self._motor = motor
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            # Verifica se SEFAZ está online
            status = self._motor.status_servico()
            if status.erro_de_rede:
                logger.info("SEFAZ offline — reenvio adiado")
                return

            notas = notas_repo.notas_contingencia_para_reenviar(conn)
            for nota in notas:
                if nota.caminho_xml is None:
                    continue
                xml_path = Path(nota.caminho_xml)
                if not xml_path.exists():
                    continue
                xml = xml_path.read_text(encoding="utf-8")
                resultado = self._motor.transmitir_contingencia(xml)
                if resultado.status == StatusNota.AUTORIZADA:
                    notas_repo.atualizar_autorizada(
                        conn, nota.id,
                        chave_acesso=resultado.chave_acesso or nota.chave_acesso or "",
                        protocolo=resultado.protocolo or "",
                        url_qrcode=resultado.url_qrcode,
                        caminho_xml=nota.caminho_xml,
                    )
                    logger.info(f"Contingência {nota.id} autorizada")
                else:
                    notas_repo.incrementar_tentativa(conn, nota.id)
                    logger.warning(f"Reenvio {nota.id} falhou: {resultado.motivo_sefaz}")
            self.signals.resultado.emit({"reenvio": True, "total": len(notas)})
        finally:
            conn.close()
