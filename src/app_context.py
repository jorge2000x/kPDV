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
    supervisor_auth: object = None
    screen_lock: object = None
    cadastros_ctrl: object = None
    usuarios_ctrl: object = None
    notas_ctrl: object = None
    pdv: object = None
    caixa: object = None
    config_ctrl: object = None
    client_ctrl: object = None
    estoque_ctrl: object = None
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
        from src.controllers.client_controller import ClientController
        from src.controllers.config_controller import ConfigController
        from src.controllers.estoque_controller import EstoqueController
        from src.controllers.notas_controller import NotasController
        from src.controllers.pdv_controller import PdvController
        from src.controllers.screen_lock import ScreenLock
        from src.controllers.supervisor_auth import SupervisorAuth
        from src.controllers.usuarios_controller import UsuariosController
        from src.models.auditoria_model import AuditoriaModel
        from src.models.carrinho_model import CarrinhoModel
        from src.models.mesas_model import MesasModel
        from src.models.notas_model import NotasModel
        from src.models.produtos_model import ProdutosModel

        self.auth = AuthController(self.conn)
        self.supervisor_auth = SupervisorAuth(self.conn)
        self.screen_lock = ScreenLock()
        self.cadastros_ctrl = CadastrosController(self.conn)
        self.usuarios_ctrl = UsuariosController(self.conn)
        self.notas_ctrl = NotasController(self.conn)
        self.pdv = PdvController(self.conn)
        self.caixa = CaixaController(self.conn)
        self.config_ctrl = ConfigController(self.conn)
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

        # Propagação de usuário
        self.auth.usuarioAlterado.connect(self._on_usuario_alterado)

    def _criar_motor(self):
        """Cria o motor fiscal disponível ou MotorIndisponivel."""
        try:
            from src.services.motores.acbr import AcbrMotor
            acbr = AcbrMotor()
            if acbr.disponivel:
                acbr.carregar()
                return acbr
        except (OSError, ImportError):
            pass
        from src.services.motores import MotorIndisponivel
        return MotorIndisponivel()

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

    def reconciliar_pendentes(self):
        """Reconcilia notas pendentes ao iniciar (fase 1, passo 7)."""
        if self.motor is None:
            return
        from PySide6.QtCore import QThreadPool

        from src.services.fiscal_worker import ReconciliarPendentesWorker
        worker = ReconciliarPendentesWorker(str(config.db_path()), self.motor)
        QThreadPool.globalInstance().start(worker)

    def verificar_certificado(self):
        """Valida certificado A1 e alerta sobre vencimento (fase 1, passo 10)."""
        import logging
        import subprocess
        from datetime import datetime

        logger = logging.getLogger("kpdv")
        try:
            from src.db.repos import config_emitente as config_repo
            cfg = config_repo.obter(self.conn)
            cert_path = cfg.caminho_certificado_a1
            if not cert_path:
                return
            cert_file = Path(cert_path)
            if not cert_file.exists():
                return
            try:
                result = subprocess.run(
                    ["openssl", "pkcs12", "-in", str(cert_file), "-nokeys", "-passin", "pass:"],
                    capture_output=True, text=True, timeout=5, check=False,
                )
                if result.returncode != 0:
                    result = subprocess.run(
                        ["openssl", "pkcs12", "-in", str(cert_file), "-nokeys"],
                        capture_output=True, text=True, timeout=5, check=False,
                    )
                if result.returncode == 0:
                    for line in result.stdout.split("\n"):
                        if "notAfter" in line:
                            date_str = line.split("=", 1)[1].strip()
                            venc = datetime.strptime(date_str, "%b %d %H:%M:%S %Y %Z")
                            dias = (venc - datetime.now()).days
                            if dias <= 7:
                                logger.warning(f"CERTIFICADO A1 VENCE EM {dias} DIAS!")
                            elif dias <= 15:
                                logger.warning(f"Certificado A1 vence em {dias} dias.")
                            elif dias <= 30:
                                logger.info(f"Certificado A1 vence em {dias} dias.")
                            break
            except (subprocess.SubprocessError, FileNotFoundError, ValueError) as e:
                logger.debug(f"Não foi possível validar certificado: {e}")
        except Exception as e:  # noqa: BLE001
            logger.debug(f"Erro na validação de certificado: {e}")

    def context_properties(self) -> dict:
        """Retorna dict de context properties para injeção no QML."""
        return {
            "authController": self.auth,
            "supervisorAuth": self.supervisor_auth,
            "screenLock": self.screen_lock,
            "cadastrosController": self.cadastros_ctrl,
            "usuariosController": self.usuarios_ctrl,
            "notasController": self.notas_ctrl,
            "pdvController": self.pdv,
            "caixaController": self.caixa,
            "configController": self.config_ctrl,
            "clientController": self.client_ctrl,
            "estoqueController": self.estoque_ctrl,
            "produtosModel": self.produtos_model,
            "mesasModel": self.mesas_model,
            "carrinhoModel": self.carrinho_model,
            "notasModel": self.notas_model,
            "auditoriaModel": self.auditoria_model,
        }

    def close(self):
        if self.conn:
            self.conn.close()


def criar_contexto() -> AppContext:
    """Cria e inicializa o contexto da aplicação."""
    config.ensure_dirs()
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

    def excepthook(type_, value, traceback):
        logger.critical(
            "Exceção não tratada",
            exc_info=(type_, value, traceback),
        )
        # Em uma aplicação Qt real, aqui abriríamos um diálogo Kirigami
        # com botão "copiar diagnóstico". Por ora, apenas logamos.

    sys.excepthook = excepthook
