"""Contexto da aplicação kPDV — conexão, motor fiscal, controllers e models.

Fase 2, passo 12: tira a lógica de negócio do main.py. O main.py fica só
com bootstrap (estilo KDE, engine QML, registro de context properties).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src import config
from src.db import database


@dataclass
class AppContext:
    """Contém todos os objetos compartilhados da aplicação."""

    conn: sqlite3.Connection
    motor: object = None
    # Controllers
    auth: object = None
    setup: object = None
    supervisor_auth: object = None
    screen_lock: object = None
    cadastros_ctrl: object = None
    usuarios_ctrl: object = None
    notas_ctrl: object = None
    pdv: object = None
    caixa: object = None
    config_ctrl: object = None
    calculos: object = None
    client_ctrl: object = None
    estoque_ctrl: object = None
    erro_global: object = None
    # Models
    produtos_model: object = None
    mesas_model: object = None
    carrinho_model: object = None
    notas_model: object = None
    auditoria_model: object = None

    def __post_init__(self):
        self._inicializar()

    def _inicializar(self):
        """Instancia controllers, models e motor fiscal."""
        from src.controllers.auth_controller import AuthController
        from src.controllers.cadastros_controller import CadastrosController
        from src.controllers.caixa_controller import CaixaController
        from src.controllers.calculos_controller import CalculosController
        from src.controllers.client_controller import ClientController
        from src.controllers.config_controller import ConfigController
        from src.controllers.erro_global import ErroGlobalController
        from src.controllers.estoque_controller import EstoqueController
        from src.controllers.notas_controller import NotasController
        from src.controllers.pdv_controller import PdvController
        from src.controllers.screen_lock import ScreenLock
        from src.controllers.setup_controller import SetupController
        from src.controllers.supervisor_auth import SupervisorAuth
        from src.controllers.usuarios_controller import UsuariosController
        from src.models.auditoria_model import AuditoriaModel
        from src.models.carrinho_model import CarrinhoModel
        from src.models.mesas_model import MesasModel
        from src.models.notas_model import NotasModel
        from src.models.produtos_model import ProdutosModel

        self.auth = AuthController(self.conn)
        self.setup = SetupController(self.conn)
        self.supervisor_auth = SupervisorAuth(self.conn)
        self.screen_lock = ScreenLock()
        self.erro_global = ErroGlobalController()
        self.cadastros_ctrl = CadastrosController(self.conn)
        self.usuarios_ctrl = UsuariosController(self.conn)
        self.notas_ctrl = NotasController(self.conn)
        self.pdv = PdvController(self.conn)
        self.caixa = CaixaController(self.conn)
        self.config_ctrl = ConfigController(self.conn)
        self.calculos = CalculosController(self.conn)
        self.client_ctrl = ClientController()
        self.client_ctrl.set_conexao(self.conn)
        self.estoque_ctrl = EstoqueController()
        self.estoque_ctrl.set_conexao(self.conn)
        self.produtos_model = ProdutosModel(self.conn)
        self.mesas_model = MesasModel(self.conn)
        self.carrinho_model = CarrinhoModel(self.conn)
        self.notas_model = NotasModel(self.conn)
        self.auditoria_model = AuditoriaModel(self.conn)

        # Motor fiscal (ACBrLib se disponível, senão MotorIndisponivel)
        self.motor = self._criar_motor()
        self.pdv.set_motor(self.motor)
        self.config_ctrl.set_motor(self.motor)
        self.notas_ctrl.set_motor(self.motor)

        # Supervisor auth
        self.pdv.set_supervisor_auth(self.supervisor_auth)
        self.caixa.set_supervisor_auth(self.supervisor_auth)
        self.notas_ctrl.set_supervisor_auth(self.supervisor_auth)

        # Mesas: qualquer mudança no PDV (abrir, transferir, fechar, juntar)
        # recarrega o grid, mesmo que a tela de mesas não esteja visível.
        self.pdv.mesaAlterada.connect(self.mesas_model.refresh)

        # Propagação de usuário
        self.auth.usuarioAlterado.connect(self._on_usuario_alterado)

    def _criar_motor(self):
        """Cria o motor fiscal disponível ou MotorIndisponivel."""
        import logging

        logger = logging.getLogger("kpdv")
        try:
            from src.services.motores.acbr import AcbrMotor

            acbr = AcbrMotor()
            if acbr.disponivel:
                acbr.carregar()
                self._configurar_motor(acbr)
                return acbr
        except Exception as e:
            logger.warning(f"Motor fiscal ACBr indisponível ({e}); usando MotorIndisponivel")
        from src.services.motores import MotorIndisponivel

        return MotorIndisponivel()

    def _configurar_motor(self, motor) -> None:
        """Passa emitente, CSC (keyring) e certificado A1 ao motor fiscal.

        Sem esta chamada o motor emite com sessão vazia (certificado/CSC
        nunca chegam à ACBrLib). Segredos são resolvidos dos marcadores do
        banco via ``segredos`` e nunca logados.
        """
        if not hasattr(motor, "configurar"):
            return
        from src.db.repos import config_emitente as config_repo
        from src.services import segredos

        cfg = config_repo.obter(self.conn)
        # CSC por ambiente (F-059): homologação/produção têm pares próprios
        from src.services.certificate_store import resolver_csc

        csc_id, csc_token = resolver_csc(self.conn, cfg.ambiente)
        motor.configurar(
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
            csc_id=csc_id,
            csc_token=csc_token,
            caminho_pfx=cfg.caminho_certificado_a1 or "",
            senha_pfx=segredos.obter_senha_certificado(cfg.senha_certificado_a1) or "",
            ambiente=cfg.ambiente,
            uf=cfg.uf or "PB",
        )

    def _on_usuario_alterado(self):
        user = self.auth.usuarioAtual
        if user:
            uid, papel = user["id"], user["papel"]
        else:
            uid, papel = 0, "garcom"
        self.pdv.set_usuario(uid, papel)
        self.caixa.set_usuario(uid, papel)
        self.usuarios_ctrl.set_usuario(uid, papel)
        self.cadastros_ctrl.set_usuario(uid, papel)
        self.config_ctrl.set_usuario(uid, papel)
        self.notas_ctrl.set_usuario(uid, papel)
        self.client_ctrl.set_usuario(uid, papel)
        self.estoque_ctrl.set_usuario(uid, papel)

    def reconciliar_pendentes(self):
        """Reconcilia notas pendentes ao iniciar (fase 1, passo 7)."""
        if self.motor is None:
            return
        from PySide6.QtCore import QThreadPool

        from src.services.fiscal_worker import ReconciliarPendentesWorker

        worker = ReconciliarPendentesWorker(str(config.db_path()), self.motor)
        QThreadPool.globalInstance().start(worker)

    def verificar_certificado(self) -> int | None:
        """Valida o A1 (validade + CNPJ x emitente) e alimenta o banner de expiração.

        Retorna os dias até vencer (None = sem certificado/ilegível) e avisa
        o ConfigController via ``set_certificado_dias`` (banner 30 dias, F-2).
        """
        import logging

        logger = logging.getLogger("kpdv")
        dias: int | None = None
        try:
            from src.db.repos import config_emitente as config_repo
            from src.domain import seguranca as seg
            from src.services import certificate_store

            cfg = config_repo.obter(self.conn)
            if not cfg.caminho_certificado_a1 or not Path(cfg.caminho_certificado_a1).exists():
                return None
            info = certificate_store.analisar_certificado(cfg.caminho_certificado_a1)
            alertas = seg.validar_certificado(
                seg.InfoCertificado(cnpj=info["cnpj"], validade_ate=info["vencimento"], alias=info["alias"]),
                cfg.cnpj,
            )
            for alerta in alertas:
                logger.warning(f"Certificado A1: {alerta}")
            dias = certificate_store.dias_para_vencer(info["vencimento"])
        except Exception as e:
            logger.debug(f"Erro na validação de certificado: {e}")
        if hasattr(self.config_ctrl, "set_certificado_dias"):
            self.config_ctrl.set_certificado_dias(dias)
        return dias

    def context_properties(self) -> dict:
        """Retorna dict de context properties para injeção no QML."""
        return {
            "authController": self.auth,
            "setupController": self.setup,
            "supervisorAuth": self.supervisor_auth,
            "screenLock": self.screen_lock,
            "cadastrosController": self.cadastros_ctrl,
            "usuariosController": self.usuarios_ctrl,
            "notasController": self.notas_ctrl,
            "pdvController": self.pdv,
            "caixaController": self.caixa,
            "configController": self.config_ctrl,
            "calculosController": self.calculos,
            "clientController": self.client_ctrl,
            "estoqueController": self.estoque_ctrl,
            "erroGlobalController": self.erro_global,
            "produtosModel": self.produtos_model,
            "mesasModel": self.mesas_model,
            "carrinhoModel": self.carrinho_model,
            "notasModel": self.notas_model,
            "auditoriaModel": self.auditoria_model,
        }

    def close(self):
        # Remove o filtro global do ScreenLock antes de soltar a referência.
        if self.screen_lock is not None:
            self.screen_lock.fechar()
        if self.conn:
            self.conn.close()


def criar_contexto() -> AppContext:
    """Cria e inicializa o contexto da aplicação."""
    config.ensure_dirs()
    # Logging em arquivo (rotativo, com filtro de segredos) ANTES de qualquer
    # log de startup/migração — sem isto o logger "kpdv" não tem handler.
    from src.services.logging_config import configurar as configurar_logs

    configurar_logs()
    # Restauração de backup pendente: aplicada ANTES de abrir o banco
    from src.services import restauracao

    restauracao.aplicar_pendente(config.data_dir())
    conn = database.connect(config.db_path())
    database.migrate(conn)
    ctx = AppContext(conn=conn)
    ctx.verificar_certificado()
    ctx.reconciliar_pendentes()
    _instalar_handler_erro_global()
    return ctx


def _instalar_handler_erro_global():
    """Instala handler de exceções não tratadas (fase M0, S-5).

    Loga a exceção e permite que a UI exiba um diálogo de erro.
    """
    import logging
    import sys

    logger = logging.getLogger("kpdv")
    if logger.handlers:
        # logging_config.configurar() já instalou handlers e excepthook.
        return

    def excepthook(type_, value, traceback):
        logger.critical(
            "Exceção não tratada",
            exc_info=(type_, value, traceback),
        )
        # Em uma aplicação Qt real, aqui abriríamos um diálogo Kirigami
        # com botão "copiar diagnóstico". Por ora, apenas logamos.

    sys.excepthook = excepthook
