"""ConfigController — emitente, certificado, CSC, impressoras. Plano 12/11."""

from __future__ import annotations

import dataclasses
import sqlite3

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtQml import QmlElement

from src.db.repos import auditoria as auditoria_repo
from src.db.repos import config_emitente as config_repo
from src.db.repos import parametros as parametros_repo
from src.domain import csc as csc_dominio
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
    relatoriosPronto = Signal("QVariantMap")
    exportacaoPronta = Signal(str)
    infoPronta = Signal("QVariantMap")
    logPronto = Signal("QVariantList")
    pacotePronto = Signal(str)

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

    def _iniciar_tarefa(self, funcao) -> None:
        """Roda I/O lento em worker (nunca na thread da UI) com busy indicativo."""

        def _concluir(msg, erro):
            if erro:
                self.erro.emit(erro)
            elif isinstance(msg, str) and msg:
                self.sucesso.emit(msg)

        self.iniciar_tarefa(funcao, _concluir)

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
    def salvarEmitente(
        self,
        razao: str,
        fantasia: str,
        cnpj: str,
        ie: str,
        crt: int,
        uf: str,
        municipio: str,
        logradouro: str,
        numero: str,
        bairro: str,
        cep: str,
        ambiente: int,
        serie: int,
    ):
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

            # Parte da config atual e troca só os campos editados aqui; os demais
            # (NF-e, CSC, certificado, impressoras, município) continuam como estão.
            cfg = dataclasses.replace(
                atual,
                razao_social=razao,
                nome_fantasia=fantasia,
                cnpj=cnpj,
                inscricao_estadual=ie,
                crt=crt,
                uf=uf.strip().upper(),
                codigo_municipio_ibge=municipio,
                logradouro=logradouro,
                numero=numero,
                bairro=bairro,
                cep=cep,
                ambiente=ambiente,
                serie_nfce=serie,
            )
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
            try:
                gravar_token = csc_dominio.validar_csc(csc_id, csc_token, bool(cfg.csc_token))
            except ValueError as e:
                raise RegraDeNegocioError(str(e)) from e
            cfg.csc_id = csc_id.strip()
            if gravar_token:
                # Fase 2, passo 10: token no keyring/arquivo, marcador no banco
                cfg.csc_token = segredos.salvar_csc_token(csc_token.strip())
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
            tem_token = bool(parametros_repo.obter(self._conn, f"csc_token_{sufixo}"))
            try:
                gravar_token = csc_dominio.validar_csc(csc_id, csc_token, tem_token)
            except ValueError as e:
                raise RegraDeNegocioError(str(e)) from e
            parametros_repo.definir(self._conn, f"csc_id_{sufixo}", csc_id.strip())
            if gravar_token:
                marcador = segredos.salvar_csc_token(csc_token.strip())
                parametros_repo.definir(self._conn, f"csc_token_{sufixo}", marcador)
            self.sucesso.emit("CSC do ambiente salvo")
            self.configAlterada.emit()
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))

    @Slot(str, str)
    def importarCertificado(self, caminho_arquivo: str, senha: str):
        """Importa o A1 (cópia 0600 + senha no keyring) e atualiza o banner.

        openssl e leitura do certificado rodam em worker com conexão própria; o banner
        é atualizado de volta na thread da UI.
        """
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_fiscal", "importar certificado A1")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return
        caminho = caminho_arquivo.removeprefix("file://")

        def _tarefa():
            from src import config
            from src.db import database
            from src.services import certificate_store

            conn = database.connect(config.db_path())
            try:
                destino = certificate_store.importar_certificado_a1(conn, caminho, senha)
                info = certificate_store.analisar_certificado(destino, senha)
                return certificate_store.dias_para_vencer(info["vencimento"])
            finally:
                conn.close()

        def _concluido(dias, erro):
            if erro:
                self.erro.emit(erro)
                return
            self.set_certificado_dias(dias)
            self.carregar()
            self.sucesso.emit("Certificado A1 importado")

        self.iniciar_tarefa(_tarefa, _concluido)

    @Slot(str, str, str, str, str, str)
    def salvarImpressoras(
        self,
        caixa_tipo: str,
        caixa_destino: str,
        cozinha_tipo: str,
        cozinha_destino: str,
        bar_tipo: str = "tcp",
        bar_destino: str = "",
    ):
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
            if chave in ("taxa_servico_percentual", "troco_redondo_centavos"):
                try:
                    inteiro = int(valor)
                except (TypeError, ValueError):
                    raise RegraDeNegocioError(f"valor inválido para {chave}: {valor!r}") from None
                if inteiro < 0:
                    raise RegraDeNegocioError(f"valor de {chave} não pode ser negativo")
                valor = str(inteiro)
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
        """Testa a conectividade com a SEFAZ via motor fiscal (em worker)."""
        if self._motor is None:
            self.erro.emit("Motor fiscal não configurado")
            return
        motor = self._motor

        def tarefa() -> str:
            resultado = motor.status_servico()
            if resultado.erro_de_rede:
                raise RegraDeNegocioError(f"SEFAZ indisponível: {resultado.motivo_sefaz}")
            if resultado.status.value == "autorizada":
                return "SEFAZ online e operando"
            raise RegraDeNegocioError(f"SEFAZ: {resultado.motivo_sefaz}")

        self._iniciar_tarefa(tarefa)

    @Slot(str)
    def testarImpressoraSetor(self, setor: str):
        """Teste na hora da impressora do setor (caixa/cozinha/bar, em worker)."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("config_impressoras", setor)
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return

        def tarefa() -> str:
            from src import config as app_config
            from src.db import database
            from src.services import printer_service

            conn = database.connect(app_config.db_path())
            try:
                transporte = printer_service.transporte_por_setor(conn, setor)
                printer_service.teste_impressao(transporte)
            finally:
                conn.close()
            return f"Página de teste enviada à impressora {setor}"

        self._iniciar_tarefa(tarefa)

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
        """Restaura um backup .db a partir de um arquivo (em worker).

        Exige permissão de admin e confirmação digitando 'RESTAURAR'.
        Cria snapshot pre-restore e troca atômica. A conexão aberta ainda
        aponta para o arquivo antigo: só vale após reiniciar o app.
        """
        if self._conn is None:
            return
        try:
            self._exigir_permissao("restaurar_backup", caminho_arquivo)
            if confirmacao != "RESTAURAR":
                raise RegraDeNegocioError("Confirmação inválida. Digite 'RESTAURAR' para confirmar.")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return

        def tarefa() -> str:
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
            snapshot_path = None
            if db_atual.exists():
                timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
                snapshot_path = db_atual.parent / f"pdv-pre-restore-{timestamp}.db"
                shutil.copy2(db_atual, snapshot_path)

            tmp_path = db_atual.with_suffix(".db.tmp")
            shutil.copy2(arquivo, tmp_path)
            if not backup_service.verificar_integridade(tmp_path):
                tmp_path.unlink(missing_ok=True)
                raise RegraDeNegocioError("Backup temporário corrompido — integridade falhou")
            os.replace(tmp_path, db_atual)
            sufixo = f" (snapshot: {snapshot_path.name})" if snapshot_path else ""
            return f"Backup restaurado de {arquivo}{sufixo}. Reinicie o kPDV antes de continuar."

        self._iniciar_tarefa(tarefa)

    @Slot(result="QVariant")
    def listarBackups(self):
        """Lista backups disponíveis com info de integridade."""
        if self._conn is None:
            return []
        from src.services import backup_service

        return backup_service.listar_backups()

    @Slot(int)
    def carregarRelatorios(self, dias: int = 7):
        """Lê os blocos da tela de relatórios em segundo plano; o resultado vai em relatoriosPronto."""
        if self._conn is None:
            return
        from src.services import relatorios_service, tarefas

        tarefas.executar(
            lambda conn: relatorios_service.relatorios_dashboard(conn, dias),
            self.relatoriosPronto.emit,
            self.erro.emit,
        )

    @Slot()
    def exportarRelatorioCsv(self):
        """Exporta o faturamento para CSV em segundo plano; o caminho vai em exportacaoPronta."""
        if self._conn is None:
            return
        try:
            self._exigir_permissao("exportar_relatorios")
        except RegraDeNegocioError as e:
            self.erro.emit(str(e))
            return
        from src.services import relatorios_service, tarefas

        def ao_concluir(caminho: str) -> None:
            self.sucesso.emit(f"Relatório exportado para {caminho}")
            self.exportacaoPronta.emit(caminho)

        tarefas.executar(relatorios_service.exportar_csv_faturamento, ao_concluir, self.erro.emit)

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
        except Exception as e:
            self.erro.emit(f"Falha ao gerar fechamento: {e}")
            return None

    @Slot()
    def carregarInfo(self):
        """Informações do sistema para o diagnóstico (segundo plano; resultado em infoPronta)."""
        from src.services import relatorios_service, tarefas

        tarefas.executar(relatorios_service.info_sistema, self.infoPronta.emit, self.erro.emit)

    @Slot()
    def carregarLog(self):
        """Últimas linhas do log (segundo plano; resultado em logPronto)."""
        from src.services import relatorios_service, tarefas

        tarefas.executar(relatorios_service.ler_log, self.logPronto.emit, self.erro.emit)

    @Slot()
    def gerarPacoteSuporte(self):
        """Zip para suporte em segundo plano; o caminho vai em pacotePronto."""
        if self._conn is None:
            return
        from src.services import tarefas
        from src.services.exportacao_xml import gerar_pacote_suporte

        def ao_concluir(path) -> None:
            self.sucesso.emit(f"Pacote de suporte gerado: {path}")
            self.pacotePronto.emit(str(path))

        tarefas.executar(gerar_pacote_suporte, ao_concluir, lambda msg: self.erro.emit(f"Falha ao gerar pacote: {msg}"))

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
