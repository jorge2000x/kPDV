"""ConfigController — emitente, certificado, CSC, impressoras. Plano 12/11."""

from __future__ import annotations

import sqlite3

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import auditoria as auditoria_repo
from src.db.repos import config_emitente as config_repo
from src.db.repos import parametros as parametros_repo
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError
from src.ui.viewmodels.base import BaseViewModel

QML_IMPORT_NAME = "KPdv"
QML_IMPORT_MAJOR_VERSION = 1


@QmlElement
class ConfigController(BaseViewModel):
    configAlterada = Signal()
    erro = Signal(str)
    sucesso = Signal(str)

    def __init__(self, conn: sqlite3.Connection | None = None, parent=None):
        super().__init__(parent)
        self._conn = conn
        self._config: dict = {}
        self._motor = None
        self._usuario_atual_id: int | None = None
        self._papel_atual: str = "garcom"
        self._certificado_dias: int = -1  # -1 = desconhecido/sem certificado

    def set_certificado_dias(self, dias: int | None) -> None:
        """Alimenta o banner de expiração do A1 (chamado pelo AppContext)."""
        self._certificado_dias = -1 if dias is None else dias
        self.configAlterada.emit()

    def set_connection(self, conn: sqlite3.Connection):
        self._conn = conn
        self.carregar()

    def set_usuario(self, usuario_id: int, papel: str):
        self._usuario_atual_id = usuario_id
        self._papel_atual = papel

    def _exigir_permissao(self, acao: str, detalhe: str = ""):
        seg.exigir_papel(acao, self._papel_atual, self._conn)
        if self._conn is not None and self._usuario_atual_id is not None:
            auditoria_repo.registrar(self._conn, self._usuario_atual_id, acao, detalhe)

    @Slot()
    def carregar(self):
        if self._conn is None:
            return
        cfg = config_repo.obter(self._conn)
        self._config = {
            "razao_social": cfg.razao_social,
            "nome_fantasia": cfg.nome_fantasia,
            "cnpj": cfg.cnpj,
            "inscricao_estadual": cfg.inscricao_estadual,
            "crt": cfg.crt,
            "uf": cfg.uf,
            "codigo_municipio_ibge": cfg.codigo_municipio_ibge,
            "logradouro": cfg.logradouro,
            "numero": cfg.numero,
            "bairro": cfg.bairro,
            "cep": cfg.cep,
            "ambiente": cfg.ambiente,
            "serie_nfce": cfg.serie_nfce,
            "proximo_numero_nfce": cfg.proximo_numero_nfce,
            "csc_id": cfg.csc_id or "",
            "impressora_caixa_tipo": cfg.impressora_caixa_tipo,
            "impressora_caixa_destino": cfg.impressora_caixa_destino or "",
            "impressora_cozinha_tipo": cfg.impressora_cozinha_tipo,
            "impressora_cozinha_destino": cfg.impressora_cozinha_destino or "",
            "impressora_bar_tipo": getattr(cfg, "impressora_bar_tipo", "tcp"),
            "impressora_bar_destino": getattr(cfg, "impressora_bar_destino", None) or "",
        }
        self.configAlterada.emit()

    @Slot(str, str, str, str, int, str, str, str, str, str, str, int, int)
    def salvarEmitente(self, razao: str, fantasia: str, cnpj: str, ie: str, crt: int,
                        uf: str, municipio: str, logradouro: str, numero: str,
                        bairro: str, cep: str, ambiente: int, serie: int):
        if self._conn is None:
            return
        try:
            atual = config_repo.obter(self._conn)
            self._exigir_permissao("config_fiscal", f"CNPJ={cnpj}")
            if ambiente != atual.ambiente:
                self._exigir_permissao("trocar_ambiente", f"{atual.ambiente} -> {ambiente}")
            # Validações
            if ambiente not in (1, 2):
                raise RegraDeNegocioError("Ambiente inválido (use 1=Produção ou 2=Homologação)")
            if not seg.validar_cnpj(cnpj):
                raise RegraDeNegocioError("CNPJ inválido")
            if len(uf.strip()) != 2 or not uf.strip().isalpha():
                raise RegraDeNegocioError("UF inválida")
            cep_dig = "".join(c for c in cep if c.isdigit())
            if len(cep_dig) != 8:
                raise RegraDeNegocioError("CEP deve ter 8 dígitos")
            ibge_dig = "".join(c for c in municipio if c.isdigit())
            if len(ibge_dig) != 7:
                raise RegraDeNegocioError("Código IBGE do município deve ter 7 dígitos")

            cfg = config_repo.ConfigEmitente(
                razao_social=razao, nome_fantasia=fantasia, cnpj=cnpj,
                inscricao_estadual=ie, crt=crt, uf=uf,
                codigo_municipio_ibge=municipio, logradouro=logradouro,
                numero=numero, bairro=bairro, cep=cep,
                ambiente=ambiente, serie_nfce=serie,
            )
            # Preserva campos que não são editados aqui
            cfg.proximo_numero_nfce = atual.proximo_numero_nfce
            cfg.csc_id = atual.csc_id
            cfg.csc_token = atual.csc_token
            cfg.caminho_certificado_a1 = atual.caminho_certificado_a1
            cfg.senha_certificado_a1 = atual.senha_certificado_a1
            cfg.impressora_caixa_tipo = atual.impressora_caixa_tipo
            cfg.impressora_caixa_destino = atual.impressora_caixa_destino
            cfg.impressora_cozinha_tipo = atual.impressora_cozinha_tipo
            cfg.impressora_cozinha_destino = atual.impressora_cozinha_destino
            cfg.impressora_bar_tipo = getattr(atual, "impressora_bar_tipo", "tcp")
            cfg.impressora_bar_destino = getattr(atual, "impressora_bar_destino", None)
            config_repo.salvar(self._conn, cfg)
            self.carregar()
            self.sucesso.emit("Emitente salvo com sucesso")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, str)
    def salvarCsc(self, csc_id: str, csc_token: str):
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_fiscal", "CSC")
            from src.services import segredos
            cfg = config_repo.obter(self._conn)
            cfg.csc_id = csc_id
            # Fase 2, passo 10: salva token no keyring/arquivo, marcador no banco
            marcador = segredos.salvar_segredo_com_fallback("csc_token", csc_token)
            cfg.csc_token = marcador
            config_repo.salvar(self._conn, cfg)
            self.carregar()
            self.sucesso.emit("CSC salvo")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(int, str, str)
    def salvarCscAmbiente(self, ambiente: int, csc_id: str, csc_token: str):
        """CSC por ambiente (F-059): 2=homologação, 1=produção (token no keyring)."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_fiscal", f"CSC ambiente={ambiente}")
            from src.services import segredos
            sufixo = "homolog" if ambiente == 2 else "prod"
            parametros_repo.definir(self._conn, f"csc_id_{sufixo}", csc_id)
            marcador = segredos.salvar_csc_token(csc_token)
            parametros_repo.definir(self._conn, f"csc_token_{sufixo}", marcador)
            self.sucesso.emit("CSC do ambiente salvo")
            self.configAlterada.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, str)
    def importarCertificado(self, caminho_arquivo: str, senha: str):
        """Importa o A1 (cópia 0600 + senha no keyring) e atualiza o banner."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_fiscal", "importar certificado A1")
            from src.services import certificate_store
            caminho = caminho_arquivo.removeprefix("file://")
            destino = certificate_store.importar_certificado_a1(self._conn, caminho, senha)
            info = certificate_store.analisar_certificado(destino, senha)
            self.set_certificado_dias(certificate_store.dias_para_vencer(info["vencimento"]))
            self.carregar()
            self.sucesso.emit("Certificado A1 importado")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
        except Exception as e:  # noqa: BLE001 — ValidationError/outros viram erro de UI
            self.erro.emit(str(e))

    @Slot(str, str, str, str, str, str)
    def salvarImpressoras(self, caixa_tipo: str, caixa_destino: str,
                           cozinha_tipo: str, cozinha_destino: str,
                           bar_tipo: str = "tcp", bar_destino: str = ""):
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_impressoras")
            cfg = config_repo.obter(self._conn)
            cfg.impressora_caixa_tipo = caixa_tipo
            cfg.impressora_caixa_destino = caixa_destino or None
            cfg.impressora_cozinha_tipo = cozinha_tipo
            cfg.impressora_cozinha_destino = cozinha_destino or None
            cfg.impressora_bar_tipo = bar_tipo or "tcp"
            cfg.impressora_bar_destino = bar_destino or None
            config_repo.salvar(self._conn, cfg)
            self.carregar()
            self.sucesso.emit("Impressoras salvas")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, str)
    def salvarParametro(self, chave: str, valor: str):
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_parametros", chave)
            parametros_repo.definir(self._conn, chave, valor)
            self.sucesso.emit(f"Parâmetro {chave} salvo")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, str, result="QVariant")
    def obterParametro(self, chave: str, padrao: str = ""):
        if self._conn is None:
            return padrao
        return parametros_repo.obter(self._conn, chave, padrao) or padrao

    @Slot()
    def testarSefaz(self):
        """Testa a conectividade com a SEFAZ via motor fiscal."""
        if self._motor is None:
            self.erro.emit("Motor fiscal não configurado")
            return
        resultado = self._motor.status_servico()
        if resultado.erro_de_rede:
            self.erro.emit(f"SEFAZ indisponível: {resultado.motivo_sefaz}")
        elif resultado.status.value == "autorizada":
            self.sucesso.emit("SEFAZ online e operando")
        else:
            self.erro.emit(f"SEFAZ: {resultado.motivo_sefaz}")

    @Slot()
    def testarImpressora(self):
        """Imprime página de teste na impressora do caixa."""
        if self._conn is None:
            return
        cfg = config_repo.obter(self._conn)
        try:
            from src.services import printer_service
            transporte = printer_service.transporte_por_config(
                cfg.impressora_caixa_tipo, cfg.impressora_caixa_destino
            )
            printer_service.teste_impressao(transporte)
            self.sucesso.emit("Página de teste enviada à impressora")
        except (OSError, Exception) as e:  # noqa: BLE001 — qualquer falha de impressora deve ser reportada
            self.erro.emit(f"Falha na impressão: {e}")

    @Slot(str)
    def testarImpressoraSetor(self, setor: str):
        """Teste na hora da impressora do setor (caixa/cozinha/bar, com fallback)."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_impressoras", setor)
            from src.services import printer_service
            transporte = printer_service.transporte_por_setor(self._conn, setor)
            printer_service.teste_impressao(transporte)
            self.sucesso.emit(f"Página de teste enviada à impressora {setor}")
        except Exception as e:  # noqa: BLE001 — qualquer falha deve ser reportada
            self.erro.emit(f"Falha na impressão ({setor}): {e}")

    @Slot(result="QVariant")
    def listarMatrizPermissoes(self):
        """Matriz granular papel×permissão p/ a tela de permissões (admin)."""
        if self._conn is None:
            return []
        try:
            self._exigir_permissao("gerenciar_usuarios", "matriz")
            from src.db.repos import permissoes as permissoes_repo
            return permissoes_repo.listar_matriz(self._conn)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return []

    @Slot(str, str, bool)
    def definirPermissao(self, chave: str, papel: str, permitido: bool):
        """Liga/desliga permissão do catálogo para o papel (auditado)."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("gerenciar_usuarios", f"{chave}={papel}:{permitido}")
            from src.db.repos import permissoes as permissoes_repo
            from src.domain.erros import ValidationError
            permissoes_repo.definir_permissao(self._conn, chave, papel, permitido)
            self.sucesso.emit(f"Permissão {chave} de {papel} atualizada")
            self.configAlterada.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
        except ValidationError as e:
            self.erro.emit(str(e))

    @Slot(str, str)
    def restaurarBackup(self, caminho_arquivo: str, confirmacao: str):
        """Restaura um backup .db a partir de um arquivo.

        Exige permissão de admin e confirmação digitando 'RESTAURAR'.
        Cria snapshot pre-restore e troca atômica.
        """
        if self._conn is None:
            return
        try:
            self._exigir_permissao("restaurar_backup", caminho_arquivo)
            if confirmacao != "RESTAURAR":
                raise RegraDeNegocioError("Confirmação inválida. Digite 'RESTAURAR' para confirmar.")
            import os
            import shutil
            from datetime import datetime
            from pathlib import Path

            from src import config
            from src.services import backup_service

            arquivo = Path(caminho_arquivo)
            if not arquivo.exists():
                raise RegraDeNegocioError(f"Arquivo não encontrado: {caminho_arquivo}")
            if not backup_service.verificar_integridade(arquivo):
                raise RegraDeNegocioError("Backup corrompido — integridade falhou")

            db_atual = config.db_path()
            # Cria snapshot pre-restore com timestamp
            if db_atual.exists():
                timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                snapshot_path = db_atual.parent / f"pdv-pre-restore-{timestamp}.db"
                shutil.copy2(db_atual, snapshot_path)

            # Restaura para arquivo temporário e faz troca atômica
            tmp_path = db_atual.with_suffix(".db.tmp")
            shutil.copy2(arquivo, tmp_path)
            if not backup_service.verificar_integridade(tmp_path):
                tmp_path.unlink(missing_ok=True)
                raise RegraDeNegocioError("Backup temporário corrompido — integridad falhou")
            # Troca atômica
            os.replace(tmp_path, db_atual)
            self.sucesso.emit(f"Backup restaurado de {arquivo} (snapshot: {snapshot_path.name})")
            self.carregar()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
        except Exception as e:  # noqa: BLE001
            self.erro.emit(f"Falha ao restaurar backup: {e}")

    @Slot(result="QVariant")
    def listarBackups(self):
        """Lista backups disponíveis com info de integridade."""
        if self._conn is None:
            return []
        from src.services import backup_service
        return backup_service.listar_backups()

    @Slot(result="QVariant")
    def relatorioFaturamento(self):
        """Retorna faturamento dos últimos 12 meses."""
        if self._conn is None:
            return []
        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        dados = relatorios_repo.faturamento_por_mes(self._conn)
        return [
            {
                "periodo": d.periodo,
                "total": formatar_brl(d.total_centavos),
                "num_pedidos": d.num_pedidos,
                "ticket_medio": formatar_brl(d.ticket_medio_centavos),
            }
            for d in dados
        ]

    @Slot(result="QVariant")
    def relatorioCurvaAbc(self):
        """Retorna os 10 produtos mais vendidos."""
        if self._conn is None:
            return []
        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        dados = relatorios_repo.curva_abc(self._conn, limite=10)
        return [
            {
                "nome": d.nome,
                "quantidade": d.quantidade,
                "total": formatar_brl(d.total_centavos),
            }
            for d in dados
        ]

    @Slot(result="QVariant")
    def relatorioTicketMedio(self):
        """Retorna ticket médio dos últimos 30 dias."""
        if self._conn is None:
            return []
        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        dados = relatorios_repo.ticket_medio_por_dia(self._conn, dias=30)
        return [
            {
                "dia": d["dia"],
                "total": formatar_brl(d["total_centavos"]),
                "num_pedidos": d["num_pedidos"],
                "ticket_medio": formatar_brl(d["ticket_medio"]),
            }
            for d in dados
        ]

    @Slot(result="QVariant")
    def exportarRelatorioCsv(self):
        """Exporta relatório de faturamento para CSV."""
        if self._conn is None:
            return None
        try:
            self._exigir_permissao("exportar_relatorios")
            from src import config
            from src.db.repos import relatorios_repo
            caminho = config.data_dir() / "relatorios" / "faturamento.csv"
            caminho.parent.mkdir(parents=True, exist_ok=True)
            relatorios_repo.exportar_csv_faturamento(self._conn, str(caminho))
            self.sucesso.emit(f"Relatório exportado para {caminho}")
            return str(caminho)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return None

    @Slot(int, result="QVariant")
    def relatorioVendasPeriodo(self, dias: int = 7):
        """Retorna vendas agregadas dos últimos N dias."""
        if self._conn is None:
            return {}
        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        dados = relatorios_repo.vendas_por_periodo(self._conn, dias=dias)
        return {
            "periodo": dados.periodo,
            "data_inicio": dados.data_inicio,
            "data_fim": dados.data_fim,
            "total": formatar_brl(dados.total_centavos),
            "num_pedidos": dados.num_pedidos,
            "ticket_medio": formatar_brl(dados.ticket_medio_centavos),
            "descontos": formatar_brl(dados.discounts_centavos),
        }

    @Slot(int, result="QVariant")
    def relatorioVendasForma(self, dias: int = 7):
        """Retorna vendas agrupadas por forma de pagamento dos últimos N dias."""
        if self._conn is None:
            return []
        from datetime import datetime, timedelta

        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        data_fim = datetime.now().strftime("%Y-%m-%d")
        data_inicio = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
        dados = relatorios_repo.vendas_por_forma_pagamento(
            self._conn, data_inicio=data_inicio, data_fim=data_fim
        )
        return [
            {
                "forma": d.forma,
                "total": formatar_brl(d.total_centavos),
                "num_transacoes": d.num_transacoes,
            }
            for d in dados
        ]

    @Slot(int, result="QVariant")
    def relatorioVendasOperador(self, dias: int = 7):
        """Retorna vendas agrupadas por operador dos últimos N dias."""
        if self._conn is None:
            return []
        from datetime import datetime, timedelta

        from src.db.repos import relatorios_repo
        from src.domain.dinheiro import formatar_brl
        data_fim = datetime.now().strftime("%Y-%m-%d")
        data_inicio = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
        dados = relatorios_repo.vendas_por_operador(
            self._conn, data_inicio=data_inicio, data_fim=data_fim
        )
        return [
            {
                "operador": d.operador_nome,
                "total": formatar_brl(d.total_centavos),
                "num_pedidos": d.num_pedidos,
            }
            for d in dados
        ]

    @Slot(int, result="QVariant")
    def relatorioAuditoria(self, dias: int = 7):
        """Retorna auditoria de cancelamentos e descontos dos últimos N dias."""
        if self._conn is None:
            return []
        from datetime import datetime, timedelta

        from src.db.repos import relatorios_repo
        data_fim = datetime.now().strftime("%Y-%m-%d")
        data_inicio = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
        dados = relatorios_repo.auditoria_cancelamentos_descontos(
            self._conn, data_inicio=data_inicio, data_fim=data_fim, limite=50
        )
        return [
            {
                "data": d.data,
                "acao": d.acao,
                "usuario": d.usuario_nome,
                "detalhes": d.detalhes,
            }
            for d in dados
        ]

    @Slot(str, result="QVariant")
    def fechamentoContador(self, ano_mes: str):
        """Gera ZIP do fechamento mensal para o contador (Fase 3).

        `ano_mes` no formato 'AAAA-MM' (ex.: '2026-12').
        """
        if self._conn is None:
            return None
        try:
            self._exigir_permissao("exportar_relatorios")
            from src.services import exportacao_xml
            zip_path = exportacao_xml.fechamento_contador(self._conn, ano_mes)
            self.sucesso.emit(f"Fechamento do contador gerado: {zip_path}")
            return str(zip_path)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return None
        except Exception as e:  # noqa: BLE001
            self.erro.emit(f"Falha ao gerar fechamento: {e}")
            return None

    @Slot(result="QVariant")
    def obterInfoSistema(self):
        """Retorna informações reais do sistema para a tela de diagnóstico."""
        import platform
        import sqlite3
        import sys

        from PySide6 import __version__ as pyside_version
        from PySide6.QtCore import qVersion

        from src import config

        info = {
            "versao_app": "0.1.0",
            "python": sys.version.split()[0],
            "pyside6": pyside_version,
            "qt": qVersion(),
            "sqlite": sqlite3.sqlite_version,
            "platform": platform.platform(),
        }
        db_path = config.db_path()
        if db_path.exists():
            info["db_mb"] = round(db_path.stat().st_size / (1024 * 1024), 2)
        else:
            info["db_mb"] = 0
        if self._conn is not None:
            try:
                info["notas_contingencia"] = self._conn.execute(
                    "SELECT COUNT(*) FROM notas_fiscais WHERE status = 'contingencia'"
                ).fetchone()[0]
                info["fila_pendente"] = self._conn.execute(
                    "SELECT COUNT(*) FROM fila_impressao WHERE status = 'pendente'"
                ).fetchone()[0]
            except sqlite3.Error:
                info["notas_contingencia"] = 0
                info["fila_pendente"] = 0
        return info

    @Slot(result="QVariant")
    def lerLog(self):
        """Retorna as últimas 200 linhas do log do sistema."""
        from src import config
        log_file = config.log_dir() / "kpdv.log"
        if not log_file.exists():
            return []
        with open(log_file, encoding="utf-8") as f:
            return f.readlines()[-200:]

    @Slot(result="QVariant")
    def gerarPacoteSuporte(self):
        """Gera zip com logs, versões e diagnosis para suporte."""
        if self._conn is None:
            return None
        from src.services.exportacao_xml import gerar_pacote_suporte
        try:
            path = gerar_pacote_suporte(self._conn)
            self.sucesso.emit(f"Pacote de suporte gerado: {path}")
            return str(path)
        except Exception as e:  # noqa: BLE001
            self.erro.emit(f"Falha ao gerar pacote: {e}")
            return None

    def set_motor(self, motor):
        self._motor = motor

    # ---------- Properties ----------

    @Property("QVariantMap", notify=configAlterada)
    def config(self) -> dict:
        return self._config

    @Property(int, notify=configAlterada)
    def proximoNumeroNfce(self) -> int:
        return self._config.get("proximo_numero_nfce", 1)

    @Property(int, notify=configAlterada)
    def serieNfce(self) -> int:
        return self._config.get("serie_nfce", 1)

    @Property(int, notify=configAlterada)
    def ambiente(self) -> int:
        return self._config.get("ambiente", 2)

    @Property(int, notify=configAlterada)
    def certificadoVenceEmDias(self) -> int:
        """Dias até vencer o A1 (-1 desconhecido); banner aparece <= 30 (F-2)."""
        return self._certificado_dias
