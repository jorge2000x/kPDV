"""Workers QRunnable para impressão e emissão fiscal. Plano 07/08/09.

Regra: workers NÃO tocam em objetos da UI. Devolve resultado por sinais
(QObject auxiliar) e grava no SQLite com conexão própria (uma por thread).
"""

from __future__ import annotations

import logging
import os
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from src import config
from src.db import database
from src.db.repos import fila_impressao as fila_repo
from src.db.repos import notas as notas_repo
from src.domain.rejeicoes import enriquecer_motivo
from src.services import backup_service, printer_service
from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota
from src.services.fiscal_uf import obter_uf_config

logger = logging.getLogger("kpdv.worker")


def _id_nota(nota_id: int | None) -> int:
    """A nota pendente é criada em ``_preparar`` antes de qualquer gravação de resultado."""
    if nota_id is None:
        raise RuntimeError("nota pendente não foi criada antes da gravação do resultado")
    return nota_id


class _WorkerSignals(QObject):
    resultado = Signal(object)
    erro = Signal(str)


class BackupWorker(QRunnable):
    """Backup completo (DB + XMLs + rotação) fora da thread da UI.

    Backup é I/O lento: rodar no slot do QTimer travava a interface inteira
    por segundos. Quem dispara só agenda; o resultado vai para o log.
    """

    def __init__(self, db_path: str):
        super().__init__()
        self._db_path = db_path
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            resultado = backup_service.backup_completo(conn)
            if resultado["integridade"]:
                logger.info(f"Backup completo OK: {resultado['backup_db']}")
            else:
                logger.warning("Backup com integridade inválida!")
            self.signals.resultado.emit(resultado)
        except Exception as e:
            logger.warning(f"Falha no backup: {e}")
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


def montar_url_qr_contingencia(xml: str, payload: dict, csc_id: str, csc_token: str, uf_cfg) -> str:
    """URL do QR de contingência (Manual NFC-e): consulta + hash CSC (F-5).

    Extrai chave/dhEmi/digVal do XML assinado; hash = SHA1(chave+idToken+CSC).
    Retorna "" se faltar qualquer peça ou a UF não tiver URL configurada.
    """
    if not xml or not csc_id or not csc_token:
        return ""
    import hashlib

    from defusedxml import ElementTree as ET

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1]

    try:
        raiz = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except ET.ParseError:
        return ""
    chave = ""
    dh_emi = ""
    dig_val = ""
    for elem in raiz.iter():
        nome = local(elem.tag)
        if nome == "infNFe" and elem.get("Id"):
            chave = (elem.get("Id") or "").removeprefix("NFe")
        elif nome == "chNFe" and elem.text:
            chave = elem.text.strip()
        elif nome == "dhEmi" and elem.text:
            dh_emi = elem.text.strip()
        elif nome == "DigestValue" and elem.text:
            dig_val = elem.text.strip()
    if len(chave) != 44 or not dh_emi or not dig_val:
        return ""
    ambiente = payload.get("ambiente", 2)
    base = uf_cfg.url_qr(ambiente)
    if not base:
        return ""
    v_nf = payload.get("totais", {}).get("vNF", "0.00")
    # SHA-1 exigido pela SEFAZ para o hash do QR code (não é uso de segurança)
    hash_qr = hashlib.sha1(f"{chave}{csc_id}{csc_token}".encode(), usedforsecurity=False).hexdigest().upper()
    dh14 = "".join(c for c in dh_emi if c.isdigit())[:14]
    dig_val_sem_padding = dig_val.rstrip("=")
    # Formato pipe do QR v2 (NT 2025.001): ?p=chave|2|tpAmb|idCSC|hash|dhEmi|vNF|vICMS|digVal
    return f"{base}?p={chave}|2|{ambiente}|{csc_id}|{hash_qr}|{dh14}|{v_nf}|0.00|{dig_val_sem_padding}"


class ImpressaoWorker(QRunnable):
    """Consome a fila de impressão de um destino e envia para o transporte."""

    def __init__(
        self,
        db_path: str,
        destino: str,
        transporte: printer_service.Transporte,
        max_tentativas: int = 5,
        transporte_fallback=None,
    ):
        super().__init__()
        self._db_path = db_path
        self._destino = destino
        self._transporte = transporte
        self._transporte_fallback = transporte_fallback
        self._max_tentativas = max_tentativas
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            # Fase 2, passo 1: recupera jobs 'enviando' travados após crash
            fila_repo.recuperar_enviando(conn)
            jobs = fila_repo.jobs_prontos(conn, self._destino, limite=10)
            for job in jobs:
                # Reserva o job antes de imprimir (UPDATE condicional)
                if not fila_repo.reservar_job(conn, job.id):
                    continue  # outro worker pegou primeiro
                enviar_fb = self._transporte_fallback.enviar if self._transporte_fallback else None
                resultado = fila_repo.processar_job(conn, job, self._transporte.enviar, enviar_fb)
                if resultado in ("impresso", "fallback"):
                    logger.info(f"Impresso job {job.id} em {self._destino} ({resultado})")
                else:
                    logger.warning(f"Falha ao imprimir job {job.id}")
                    self.signals.erro.emit("Falha ao imprimir job")
        finally:
            conn.close()
        self.signals.resultado.emit({"destino": self._destino, "ok": True})


class EmitirNfceWorker(QRunnable):
    """Emite NFC-e para um pedido: reserva número, monta payload com dados REAIS,
    chama motor, grava resultado. Nunca deixa nota pendente em limbo."""

    def __init__(self, db_path: str, pedido_id: int, motor: MotorFiscal, xml_dir: Path | None = None):
        super().__init__()
        self._db_path = db_path
        self._pedido_id = pedido_id
        self._motor = motor
        self._xml_dir = xml_dir
        self.signals = _WorkerSignals()
        self._nota_id: int | None = None

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            cfg, pedido, serie, numero = self._preparar(conn)
            payload = self._montar_payload(conn, cfg, pedido, serie, numero)
            resultado = self._motor.emitir(payload.to_dict())
            self._gravar_resultado(conn, resultado, payload, pedido, serie, numero)
            self.signals.resultado.emit(
                {
                    "nota_id": self._nota_id,
                    "status": resultado.status.value,
                    "pedido_id": self._pedido_id,
                }
            )
        except Exception as e:
            logger.exception("Erro no worker de emissão")
            self._marcar_como_rejeitada(conn, str(e))
            self.signals.erro.emit(str(e))
        finally:
            conn.close()

    def _preparar(self, conn):
        """Reserva número, cria nota pendente e carrega dados base."""
        from src.db.repos import config_emitente as config_repo
        from src.db.repos import pedidos as pedidos_repo

        cfg = config_repo.obter(conn)
        pedido = pedidos_repo.obter_pedido(conn, self._pedido_id)
        serie, numero = config_repo.reservar_proximo_numero_nfce(conn)
        self._nota_id = notas_repo.criar_pendente(conn, self._pedido_id, serie, numero, cfg.ambiente)
        return cfg, pedido, serie, numero

    def _montar_payload(self, conn, cfg, pedido, serie, numero):
        """Monta o payload fiscal com dados reais do banco."""
        from src.db.repos import produtos as produtos_repo
        from src.domain import fiscal_payload as fp
        from src.domain import pagamento as pgto
        from src.domain.totais import ItemCalc

        rows_pg = conn.execute(
            "SELECT forma, valor_centavos, bandeira, codigo_autorizacao FROM pagamentos "
            "WHERE pedido_id = ? AND status = 'confirmed' ORDER BY id",
            (self._pedido_id,),
        ).fetchall()
        pagamentos = [
            pgto.Pagamento(
                forma=r["forma"],
                valor=r["valor_centavos"],
                bandeira=r["bandeira"],
                autorizacao=r["codigo_autorizacao"],
            )
            for r in rows_pg
        ]

        itens_calc = []
        produtos = []
        for item in pedido.itens:
            if item.cancelado_em:
                continue
            prod = produtos_repo.obter_produto(conn, item.produto_id)
            itens_calc.append(
                ItemCalc(
                    qtd=item.quantidade,
                    preco_unit=item.preco_unitario_centavos,
                    desconto=item.desconto_centavos,
                    adicionais=tuple(a["preco_centavos"] for a in item.adicionais),
                )
            )
            produtos.append(
                {
                    "nome": prod.nome,
                    "codigo": prod.codigo_interno or str(prod.id),
                    "ean": prod.codigo_barras or "SEM GTIN",
                    "ncm": prod.ncm,
                    "cest": prod.cest,
                    "cfop": prod.cfop,
                    "unidade": prod.unidade,
                    "origem": prod.origem,
                    "csosn_ou_cst": prod.csosn_ou_cst,
                    "aliquota_icms": prod.aliquota_icms,
                    "aliquota_pis": prod.aliquota_pis,
                    "aliquota_cofins": prod.aliquota_cofins,
                    "cst_ibs_cbs": prod.cst_ibs_cbs,
                    "c_class_trib": prod.c_class_trib,
                    "aliquota_ibs": prod.aliquota_ibs,
                    "aliquota_cbs": prod.aliquota_cbs,
                }
            )

        row_pedido = conn.execute(
            """SELECT taxa_servico_pct, taxa_entrega_centavos,
                      couvert_centavos, rolha_centavos FROM pedidos WHERE id = ?""",
            (self._pedido_id,),
        ).fetchone()
        taxa_pct = float(row_pedido["taxa_servico_pct"] or 0) if row_pedido else None
        if taxa_pct == 0:
            taxa_pct = None
        # Acréscimos fixos compõem o vOutro fiscal junto da taxa de serviço
        taxa_entrega = (
            (
                int(row_pedido["taxa_entrega_centavos"] or 0)
                + int(row_pedido["couvert_centavos"] or 0)
                + int(row_pedido["rolha_centavos"] or 0)
            )
            if row_pedido
            else 0
        )

        return fp.montar_payload(
            emitente={
                "razao_social": cfg.razao_social,
                "nome_fantasia": cfg.nome_fantasia,
                "cnpj": cfg.cnpj,
                "ie": cfg.inscricao_estadual,
                "crt": cfg.crt,
                "uf": cfg.uf,
                "municipio": cfg.municipio,
                "codigo_municipio": cfg.codigo_municipio_ibge,
                "logradouro": cfg.logradouro,
                "numero": cfg.numero,
                "bairro": cfg.bairro,
                "cep": cfg.cep,
            },
            numero=numero,
            serie=serie,
            ambiente=cfg.ambiente,
            itens_calc=itens_calc,
            produtos=produtos,
            desconto_total=pedido.desconto_centavos,
            taxa_servico_pct=taxa_pct,
            pagamentos=pagamentos,
            cpf_cnpj=pedido.cliente_cpf_cnpj,
            taxa_entrega_centavos=taxa_entrega,
            limite_cpf_obrigatorio_centavos=obter_uf_config(cfg.uf).limite_cpf_centavos,
        )

    def _gravar_resultado(self, conn, resultado, payload, pedido, serie, numero):
        """Grava o resultado da emissão no banco.

        Fase 1, passo 8: grave primeiro chave, protocolo e status em transação
        curta. Salvar XML e enfileirar DANFE vêm depois — uma falha local
        nessa etapa vai para o log, sem rebaixar a nota autorizada.
        """
        if resultado.status == StatusNota.AUTORIZADA:
            # Grava status autorizado ANTES dos efeitos locais
            notas_repo.atualizar_autorizada(
                conn,
                _id_nota(self._nota_id),
                chave_acesso=resultado.chave_acesso or "",
                protocolo=resultado.protocolo or "",
                url_qrcode=resultado.url_qrcode,
                caminho_xml=None,
                autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            # Efeitos locais: falhas são logadas, não rebaixam a nota
            try:
                xml_path = self._salvar_xml(
                    resultado.xml,
                    numero,
                    serie,
                    ambiente=payload.get("ambiente", 2),
                    chave_acesso=resultado.chave_acesso,
                )
                if xml_path:
                    notas_repo.atualizar_autorizada(
                        conn,
                        _id_nota(self._nota_id),
                        chave_acesso=resultado.chave_acesso or "",
                        protocolo=resultado.protocolo or "",
                        url_qrcode=resultado.url_qrcode,
                        caminho_xml=str(xml_path),
                        autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
                self._enfileirar_danfe(conn, resultado, payload, pedido)
            except Exception as e:
                logger.warning(f"Falha em efeito local da nota {self._nota_id} (autorizada na SEFAZ): {e}")
        elif resultado.status == StatusNota.CONTINGENCIA or resultado.erro_de_rede:
            xml_path = self._salvar_xml(
                resultado.xml,
                numero,
                serie,
                ambiente=payload.get("ambiente", 2),
                chave_acesso=resultado.chave_acesso,
            )
            notas_repo.atualizar_contingencia(
                conn,
                _id_nota(self._nota_id),
                chave_acesso=resultado.chave_acesso or f"CONT-{numero}",
                caminho_xml=str(xml_path) if xml_path else None,
            )
            try:
                self._enfileirar_danfe(conn, resultado, payload, pedido)
            except Exception as e:
                logger.warning(f"Falha ao enfileirar DANFE de contingência: {e}")
        else:
            notas_repo.atualizar_rejeitada(
                conn,
                _id_nota(self._nota_id),
                cstat=resultado.codigo_status_sefaz or "",
                motivo=enriquecer_motivo(resultado.codigo_status_sefaz, resultado.motivo_sefaz or "Erro desconhecido"),
            )

    def _marcar_como_rejeitada(self, conn, motivo: str):
        """Garante que nota pendente nunca fica em limbo.

        Nunca rebaixa nota já autorizada/contingência/cancelada: uma exceção
        depois da gravação do resultado (ex.: ao emitir o sinal) não pode
        contradizer a SEFAZ, que já autorizou a nota.
        """
        if self._nota_id is not None:
            try:
                atual = notas_repo.obter_nota(conn, self._nota_id)
                if atual.status in ("autorizada", "contingencia", "cancelada"):
                    logger.warning(
                        f"Exceção pós-gravação na nota {self._nota_id} (status atual={atual.status}); não rebaixando"
                    )
                    return
                notas_repo.atualizar_rejeitada(conn, self._nota_id, cstat="LOCAL", motivo=motivo)
            except Exception as e:
                logger.warning(f"Falha ao marcar nota como rejeitada: {e}")

    def _salvar_xml(
        self,
        xml: str | None,
        numero: int,
        serie: int,
        ambiente: int = 2,
        chave_acesso: str | None = None,
        modelo: int = 65,
    ) -> Path | None:
        """Salva XML em xml/<ambiente>/AAAA-MM/<chave>-nfe.xml (fase 1, passo 9).

        Escrita atômica (temp + rename), permissão 0600, recusa em sobrescrever.
        """
        if not xml:
            return None
        # Layout canônico: data_dir/xml/<AAAA-MM>/ (respeita KPDV_DATA_DIR) —
        # é o mesmo layout que exportacao_xml procura.
        xml_dir = self._xml_dir or config.xml_dir()
        mes = datetime.now().strftime("%Y-%m")
        diretorio = xml_dir / mes
        diretorio.mkdir(parents=True, exist_ok=True)
        prefixo = "nfe55" if modelo == 55 else "nfe"
        nome_arquivo = f"{chave_acesso}-{prefixo}.xml" if chave_acesso else f"{prefixo}-{serie}-{numero}.xml"
        caminho = diretorio / nome_arquivo
        if caminho.exists():
            logger.warning(f"XML já existe, não sobrescrevendo: {caminho}")
            return caminho
        # Escrita atômica: temp + rename
        temp = diretorio / f".{nome_arquivo}.tmp"
        temp.write_text(xml, encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.rename(caminho)
        return caminho

    def _enfileirar_danfe(self, conn, resultado: ResultadoFiscal, payload: dict, pedido):
        """Enfileira impressão do DANFE NFC-e na impressora do caixa."""
        try:
            from src.db.repos import config_emitente as config_repo
            from src.db.repos import fila_impressao as fila_repo
            from src.services import danfe_layout

            cfg = config_repo.obter(conn)  # valida config antes de enfileirar
            url_qr = resultado.url_qrcode
            if not url_qr and resultado.status == StatusNota.CONTINGENCIA:
                # QR de contingência (F-5): montar da URL de consulta da UF
                from src.services.certificate_store import resolver_csc
                from src.services.fiscal_uf import obter_uf_config

                csc_id, csc_token = resolver_csc(conn, cfg.ambiente)
                url_qr = (
                    montar_url_qr_contingencia(
                        resultado.xml or "",
                        payload,
                        csc_id,
                        csc_token,
                        obter_uf_config(cfg.uf),
                    )
                    or None
                )
            itens_danfe = [
                {
                    "descricao": i["xProd"],
                    "qtd": i["qCom"],
                    "valor_unit": i["vUnCom"],
                    "valor_total": i["vProd"],
                }
                for i in payload["itens"]
            ]
            pg_danfe = [
                {"forma": p["tPag"], "valor": p["vPag"], "troco": p.get("vTroco", "0.00")}
                for p in payload["pagamentos"]
            ]
            bytes_danfe = danfe_layout.danfe_nfce(
                emitente=payload["emitente"],
                nota={
                    "numero": payload["numero"],
                    "serie": payload["serie"],
                    "ambiente": payload["ambiente"],
                    "emitida_em": datetime.now().strftime("%d/%m/%Y %H:%M"),
                },
                itens=itens_danfe,
                pagamentos=pg_danfe,
                totais=payload["totais"],
                chave_acesso=resultado.chave_acesso or "",
                protocolo=resultado.protocolo,
                url_qrcode=url_qr,
                contingencia=resultado.status == StatusNota.CONTINGENCIA,
                consumer_doc=payload.get("consumidor", {}).get("cpfCnpj") if payload.get("consumidor") else None,
            )
            fila_repo.enfileirar(conn, "caixa", bytes_danfe)
        except Exception as e:
            logger.warning(f"Falha ao enfileirar DANFE: {e}")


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
            status = self._motor.status_servico()
            if status.erro_de_rede:
                logger.info("SEFAZ offline — reenvio adiado")
                # Emitir resultado mesmo offline: quem chamou usa o sinal para
                # liberar a trava de "reenvio ativo" (timers.py).
                self.signals.resultado.emit({"reenvio": False, "offline": True})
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
                # Fase 2, passo 6: cStat 204 (duplicidade) → consultar e sincronizar
                if resultado.codigo_status_sefaz == "204":
                    consulta = self._motor.consultar(nota.chave_acesso or "")
                    if consulta.status == StatusNota.AUTORIZADA:
                        notas_repo.atualizar_autorizada(
                            conn,
                            nota.id,
                            chave_acesso=nota.chave_acesso or "",
                            protocolo=consulta.protocolo or "",
                            url_qrcode=consulta.url_qrcode,
                            caminho_xml=str(xml_path),
                            autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        )
                        logger.info(f"Nota {nota.id} já autorizada (204) — sincronizada")
                        continue
                if resultado.status == StatusNota.AUTORIZADA:
                    # Atualiza o arquivo XML com o XML autorizado/protocolado
                    if resultado.xml:
                        xml_path.write_text(resultado.xml, encoding="utf-8")
                        os.chmod(xml_path, 0o600)
                    notas_repo.atualizar_autorizada(
                        conn,
                        nota.id,
                        chave_acesso=resultado.chave_acesso or nota.chave_acesso or "",
                        protocolo=resultado.protocolo or "",
                        url_qrcode=resultado.url_qrcode,
                        caminho_xml=str(xml_path),
                        autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    logger.info(f"Contingência {nota.id} autorizada")
                else:
                    notas_repo.incrementar_tentativa(conn, nota.id)
                    logger.warning(f"Reenvio {nota.id} falhou: {resultado.motivo_sefaz}")
            self.signals.resultado.emit({"reenvio": True, "total": len(notas)})
        except Exception as e:
            logger.exception("Erro no reenvio de contingência")
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


class EmitirNfe55Worker(QRunnable):
    """Emite NF-e modelo 55 para um pedido com cliente PJ/PF.

    Similar ao EmitirNfceWorker mas usa montar_payload_nfe55 e emitir_nfe55.
    """

    def __init__(self, db_path: str, pedido_id: int, cliente_id: int, motor: MotorFiscal, xml_dir: Path | None = None):
        super().__init__()
        self._db_path = db_path
        self._pedido_id = pedido_id
        self._cliente_id = cliente_id
        self._motor = motor
        self._xml_dir = xml_dir
        self.signals = _WorkerSignals()
        self._nota_id: int | None = None

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            cfg, pedido, cliente, serie, numero = self._preparar(conn)
            payload = self._montar_payload(conn, cfg, pedido, cliente, serie, numero)
            resultado = self._motor.emitir_nfe55(payload.to_dict())
            self._gravar_resultado(conn, resultado, payload, pedido, serie, numero)
            self.signals.resultado.emit(
                {
                    "nota_id": self._nota_id,
                    "status": resultado.status.value,
                    "pedido_id": self._pedido_id,
                    "modelo": 55,
                }
            )
        except Exception as e:
            logger.exception("Erro no worker de emissão NF-e 55")
            self._marcar_como_rejeitada(conn, str(e))
            self.signals.erro.emit(str(e))
        finally:
            conn.close()

    def _preparar(self, conn):
        from src.db.repos import clientes_repo
        from src.db.repos import config_emitente as config_repo
        from src.db.repos import pedidos as pedidos_repo

        cfg = config_repo.obter(conn)
        pedido = pedidos_repo.obter_pedido(conn, self._pedido_id)
        cliente = clientes_repo.listar(conn)
        cliente_encontrado = next((c for c in cliente if c.id == self._cliente_id), None)
        if cliente_encontrado is None:
            raise ValueError(f"Cliente {self._cliente_id} não encontrado")
        serie, numero = config_repo.reservar_proximo_numero_nfe(conn)
        self._nota_id = notas_repo.criar_pendente(conn, self._pedido_id, serie, numero, cfg.ambiente)
        return cfg, pedido, cliente_encontrado, serie, numero

    def _montar_payload(self, conn, cfg, pedido, cliente, serie, numero):
        from src.db.repos import produtos as produtos_repo
        from src.domain import fiscal_payload as fp
        from src.domain import pagamento as pgto
        from src.domain.totais import ItemCalc

        rows_pg = conn.execute(
            "SELECT forma, valor_centavos, bandeira, codigo_autorizacao FROM pagamentos "
            "WHERE pedido_id = ? AND status = 'confirmed' ORDER BY id",
            (self._pedido_id,),
        ).fetchall()
        pagamentos = [
            pgto.Pagamento(
                forma=r["forma"],
                valor=r["valor_centavos"],
                bandeira=r["bandeira"],
                autorizacao=r["codigo_autorizacao"],
            )
            for r in rows_pg
        ]

        itens_calc = []
        produtos = []
        for item in pedido.itens:
            if item.cancelado_em:
                continue
            prod = produtos_repo.obter_produto(conn, item.produto_id)
            itens_calc.append(
                ItemCalc(
                    qtd=item.quantidade,
                    preco_unit=item.preco_unitario_centavos,
                    desconto=item.desconto_centavos,
                    adicionais=tuple(a["preco_centavos"] for a in item.adicionais),
                )
            )
            produtos.append(
                {
                    "nome": prod.nome,
                    "codigo": prod.codigo_interno or str(prod.id),
                    "ean": prod.codigo_barras or "SEM GTIN",
                    "ncm": prod.ncm,
                    "cest": prod.cest,
                    "cfop": prod.cfop,
                    "unidade": prod.unidade,
                    "origem": prod.origem,
                    "csosn_ou_cst": prod.csosn_ou_cst,
                    "aliquota_icms": prod.aliquota_icms,
                    "aliquota_pis": prod.aliquota_pis,
                    "aliquota_cofins": prod.aliquota_cofins,
                    "cst_ibs_cbs": prod.cst_ibs_cbs,
                    "c_class_trib": prod.c_class_trib,
                    "aliquota_ibs": prod.aliquota_ibs,
                    "aliquota_cbs": prod.aliquota_cbs,
                }
            )

        row_pedido = conn.execute(
            """SELECT taxa_servico_pct, taxa_entrega_centavos,
                      couvert_centavos, rolha_centavos FROM pedidos WHERE id = ?""",
            (self._pedido_id,),
        ).fetchone()
        taxa_pct = float(row_pedido["taxa_servico_pct"] or 0) if row_pedido else None
        if taxa_pct == 0:
            taxa_pct = None
        # Acréscimos fixos compõem o vOutro fiscal junto da taxa de serviço
        taxa_entrega = (
            (
                int(row_pedido["taxa_entrega_centavos"] or 0)
                + int(row_pedido["couvert_centavos"] or 0)
                + int(row_pedido["rolha_centavos"] or 0)
            )
            if row_pedido
            else 0
        )

        destinatario = fp.DestinatarioNfe(
            cpf_cnpj=cliente.cpf_cnpj,
            nome=cliente.nome_razao_social,
            indicador_ie=cliente.indicador_ie,
            inscricao_estadual=cliente.inscricao_estadual,
            telefone=cliente.telefone,
            email=cliente.email,
            cep=cliente.cep,
            logradouro=cliente.logradouro,
            numero=cliente.numero,
            complemento=cliente.complemento,
            bairro=cliente.bairro,
            municipio=cliente.municipio,
            codigo_municipio_ibge=cliente.codigo_municipio_ibge,
            uf=cliente.uf,
        )

        return fp.montar_payload_nfe55(
            emitente={
                "razao_social": cfg.razao_social,
                "nome_fantasia": cfg.nome_fantasia,
                "cnpj": cfg.cnpj,
                "ie": cfg.inscricao_estadual,
                "crt": cfg.crt,
                "uf": cfg.uf,
                "municipio": cfg.municipio,
                "codigo_municipio": cfg.codigo_municipio_ibge,
                "logradouro": cfg.logradouro,
                "numero": cfg.numero,
                "bairro": cfg.bairro,
                "cep": cfg.cep,
            },
            destinatario=destinatario,
            numero=numero,
            serie=serie,
            ambiente=cfg.ambiente,
            itens_calc=itens_calc,
            produtos=produtos,
            desconto_total=pedido.desconto_centavos,
            taxa_servico_pct=taxa_pct,
            pagamentos=pagamentos,
            taxa_entrega_centavos=taxa_entrega,
        )

    def _gravar_resultado(self, conn, resultado, payload, pedido, serie, numero):
        if resultado.status == StatusNota.AUTORIZADA:
            # Grava status autorizado ANTES dos efeitos locais (fase 1, passo 8)
            notas_repo.atualizar_autorizada(
                conn,
                _id_nota(self._nota_id),
                chave_acesso=resultado.chave_acesso or "",
                protocolo=resultado.protocolo or "",
                url_qrcode=resultado.url_qrcode,
                caminho_xml=None,
                autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            )
            try:
                xml_path = self._salvar_xml(
                    resultado.xml,
                    numero,
                    serie,
                    modelo=55,
                    ambiente=payload.get("ambiente", 2),
                    chave_acesso=resultado.chave_acesso,
                )
                if xml_path:
                    notas_repo.atualizar_autorizada(
                        conn,
                        _id_nota(self._nota_id),
                        chave_acesso=resultado.chave_acesso or "",
                        protocolo=resultado.protocolo or "",
                        url_qrcode=resultado.url_qrcode,
                        caminho_xml=str(xml_path),
                        autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
            except Exception as e:
                logger.warning(f"Falha em efeito local da NF-e 55 {self._nota_id} (autorizada): {e}")
        elif resultado.status == StatusNota.CONTINGENCIA or resultado.erro_de_rede:
            xml_path = self._salvar_xml(
                resultado.xml,
                numero,
                serie,
                modelo=55,
                ambiente=payload.get("ambiente", 2),
                chave_acesso=resultado.chave_acesso,
            )
            notas_repo.atualizar_contingencia(
                conn,
                _id_nota(self._nota_id),
                chave_acesso=resultado.chave_acesso or f"CONT-{numero}",
                caminho_xml=str(xml_path) if xml_path else None,
            )
        else:
            notas_repo.atualizar_rejeitada(
                conn,
                _id_nota(self._nota_id),
                cstat=resultado.codigo_status_sefaz or "",
                motivo=enriquecer_motivo(resultado.codigo_status_sefaz, resultado.motivo_sefaz or "Erro desconhecido"),
            )

    def _marcar_como_rejeitada(self, conn, motivo: str):
        if self._nota_id is not None:
            try:
                atual = notas_repo.obter_nota(conn, self._nota_id)
                if atual.status in ("autorizada", "contingencia", "cancelada"):
                    logger.warning(
                        f"Exceção pós-gravação na NF-e 55 {self._nota_id} (status atual={atual.status}); não rebaixando"
                    )
                    return
                notas_repo.atualizar_rejeitada(conn, self._nota_id, cstat="LOCAL", motivo=motivo)
            except Exception as e:
                logger.warning(f"Falha ao marcar NF-e 55 como rejeitada: {e}")

    def _salvar_xml(
        self,
        xml: str | None,
        numero: int,
        serie: int,
        modelo: int = 55,
        ambiente: int = 2,
        chave_acesso: str | None = None,
    ) -> Path | None:
        """Salva XML NF-e 55 em xml/<ambiente>/AAAA-MM/<chave>-nfe55.xml (fase 1, passo 9)."""
        if not xml:
            return None
        # Layout canônico: data_dir/xml/<AAAA-MM>/ (respeita KPDV_DATA_DIR) —
        # é o mesmo layout que exportacao_xml procura.
        xml_dir = self._xml_dir or config.xml_dir()
        mes = datetime.now().strftime("%Y-%m")
        diretorio = xml_dir / mes
        diretorio.mkdir(parents=True, exist_ok=True)
        prefixo = "nfe55" if modelo == 55 else "nfe"
        nome_arquivo = f"{chave_acesso}-{prefixo}.xml" if chave_acesso else f"{prefixo}-{serie}-{numero}.xml"
        caminho = diretorio / nome_arquivo
        if caminho.exists():
            logger.warning(f"XML já existe, não sobrescrevendo: {caminho}")
            return caminho
        temp = diretorio / f".{nome_arquivo}.tmp"
        temp.write_text(xml, encoding="utf-8")
        os.chmod(temp, 0o600)
        temp.rename(caminho)
        return caminho


class ReconciliarPendentesWorker(QRunnable):
    """Reconcilia notas 'pendente' ao iniciar o app (fase 1, passo 7).

    Consulta a SEFAZ pela chave antes de qualquer reenvio: se foi autorizada,
    completa o registro; se não, marca para reemissão com o mesmo número.
    """

    def __init__(self, db_path: str, motor: MotorFiscal):
        super().__init__()
        self._db_path = db_path
        self._motor = motor
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            notas = notas_repo.notas_pendentes_reconciliar(conn)
            if not notas:
                logger.info("Nenhuma nota pendente para reconciliar")
                self.signals.resultado.emit({"reconciliadas": 0})
                return

            reconciliadas = 0
            for nota in notas:
                if not nota.chave_acesso:
                    notas_repo.atualizar_rejeitada(
                        conn,
                        nota.id,
                        cstat="LOCAL",
                        motivo="Nota pendente sem chave de acesso — reemitir",
                    )
                    continue

                resultado = self._motor.consultar(nota.chave_acesso)
                if resultado.status == StatusNota.AUTORIZADA:
                    notas_repo.atualizar_autorizada(
                        conn,
                        nota.id,
                        chave_acesso=nota.chave_acesso,
                        protocolo=resultado.protocolo or "",
                        url_qrcode=resultado.url_qrcode,
                        caminho_xml=nota.caminho_xml,
                        autorizada_em=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    )
                    reconciliadas += 1
                    logger.info(f"Nota {nota.id} reconciliada como autorizada")
                elif resultado.erro_de_rede:
                    logger.info(f"SEFAZ offline, nota {nota.id} permanece pendente")
                else:
                    notas_repo.atualizar_rejeitada(
                        conn,
                        nota.id,
                        cstat=resultado.codigo_status_sefaz or "LOCAL",
                        motivo=resultado.motivo_sefaz or "Não autorizada na SEFAZ",
                    )
                    logger.warning(f"Nota {nota.id} não autorizada: {resultado.motivo_sefaz}")

            self.signals.resultado.emit({"reconciliadas": reconciliadas})
        except Exception as e:
            logger.exception("Erro na reconciliação de pendentes")
            self.signals.erro.emit(str(e))
        finally:
            conn.close()


class ImpressaoWorkerMulti(QRunnable):
    """Processa múltiplos destinos que compartilham a mesma impressora física.

    Fase 2, passo 2: um worker por impressora física (chave tipo+endereço),
    processando todos os destinos que a utilizam em sequência.
    """

    def __init__(
        self,
        db_path: str,
        destinos: list[str],
        transporte: printer_service.Transporte,
        chave: str,
        transporte_fallback=None,
    ):
        super().__init__()
        self._db_path = db_path
        self._destinos = destinos
        self._transporte = transporte
        self._transporte_fallback = transporte_fallback
        self._chave = chave
        self.signals = _WorkerSignals()

    @Slot()
    def run(self):
        conn = database.connect(self._db_path)
        try:
            fila_repo.recuperar_enviando(conn)
            for destino in self._destinos:
                jobs = fila_repo.jobs_prontos(conn, destino, limite=10)
                for job in jobs:
                    if not fila_repo.reservar_job(conn, job.id):
                        continue
                    enviar_fb = self._transporte_fallback.enviar if self._transporte_fallback else None
                    resultado = fila_repo.processar_job(conn, job, self._transporte.enviar, enviar_fb)
                    if resultado in ("impresso", "fallback"):
                        logger.info(f"Impresso job {job.id} em {destino} (via {self._chave}, {resultado})")
                    else:
                        logger.warning(f"Falha ao imprimir job {job.id}")
                        self.signals.erro.emit("Falha ao imprimir job")
        finally:
            conn.close()
        self.signals.resultado.emit({"chave": self._chave, "ok": True})
