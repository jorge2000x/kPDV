"""Bootstrap do kPDV: estilo KDE, SQLite, engine QML, autenticação.

Execute na raiz do repositório:  python -m src.main
"""

from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

# Precisa estar definido ANTES de criar a aplicação/engine.
# Usa o estilo nativo do KDE Plasma (org.kde.desktop) com fallback para breeze.
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from src import (  # noqa: F401  (importar registra os @QmlElement)
    config,
    controllers,
    models,
)
from src.db import database

QML_DIR = Path(__file__).parent / "qml"

# Fallback de import path QML do sistema
QML_SYSTEM_PATHS = [
    "/usr/lib/qt6/qml",
    "/usr/lib64/qt6/qml",
    "/usr/lib/x86_64-linux-gnu/qt6/qml",
]


def main() -> int:
    config.ensure_dirs()
    conn = database.connect(config.db_path())
    database.migrate(conn)

    app = QApplication(sys.argv)
    app.setApplicationName("kPDV")
    app.setApplicationDisplayName("kPDV — Ponto de Venda")
    app.setOrganizationName("kPDV")
    app.setDesktopFileName("br.com.kpdv")

    # Fallback de ícone: define tema Breeze se nenhum tema estiver ativo
    from PySide6.QtGui import QIcon
    if not QIcon.themeName():
        QIcon.setThemeName("breeze")

    engine = QQmlApplicationEngine()
    # Import paths QML: env var ou fallback automático
    extra_qml = os.environ.get("KPDV_QML_IMPORT_PATH")
    if extra_qml:
        engine.addImportPath(extra_qml)
    else:
        for path in QML_SYSTEM_PATHS:
            if Path(path).exists():
                engine.addImportPath(path)
                break

    # Instanciar controllers e models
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

    auth = AuthController(conn)
    supervisor_auth = SupervisorAuth(conn)
    screen_lock = ScreenLock()
    cadastros_ctrl = CadastrosController(conn)
    usuarios_ctrl = UsuariosController(conn)
    notas_ctrl = NotasController(conn)
    pdv = PdvController(conn)
    caixa = CaixaController(conn)
    config_ctrl = ConfigController(conn)
    client_ctrl = ClientController()
    client_ctrl.set_conexao(conn)
    estoque_ctrl = EstoqueController()
    estoque_ctrl.set_conexao(conn)
    produtos_model = ProdutosModel(conn)
    mesas_model = MesasModel(conn)
    carrinho_model = CarrinhoModel(conn)
    notas_model = NotasModel(conn)
    auditoria_model = AuditoriaModel(conn)

    # Motor fiscal (ACBrLib se disponível, senão dummy)
    motor = None
    try:
        from src.services.motores.acbr import AcbrMotor
        acbr = AcbrMotor()
        if acbr.disponivel:
            acbr.carregar()
            motor = acbr
    except (OSError, ImportError):
        pass
    if motor is None:
        from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota
        class MotorDummy(MotorFiscal):
            def emitir(self, payload, *, contingencia=False):
                return ResultadoFiscal(status=StatusNota.CONTINGENCIA, erro_de_rede=True,
                                       motivo_sefaz="Motor fiscal não configurado — instale ACBrLib")
            def transmitir_contingencia(self, xml):
                return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz="Não configurado")
            def cancelar(self, chave, protocolo, justificativa):
                return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz="Não configurado")
            def inutilizar(self, serie, ni, nf, justificativa):
                return ResultadoFiscal(status=StatusNota.REJEITADA, motivo_sefaz="Não configurado")
            def status_servico(self):
                return ResultadoFiscal(status=StatusNota.REJEITADA, erro_de_rede=True)
        motor = MotorDummy()
    pdv.set_motor(motor)
    config_ctrl.set_motor(motor)

    # Validação de certificado A1 — Fase 3: alerta 30/15/7 dias antes do vencimento
    def _verificar_certificado():
        import logging
        logger = logging.getLogger("kpdv")
        try:
            from datetime import datetime
            from pathlib import Path

            from src.db.repos import config_emitente as config_repo

            cfg = config_repo.obter(conn)
            cert_path = cfg.caminho_certificado_a1
            if not cert_path:
                return
            cert_file = Path(cert_path)
            if not cert_file.exists():
                return

            import subprocess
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
                                logger.warning(f"CERTIFICADO A1 VENCE EM {dias} DIAS! Renove urgentemente.")
                            elif dias <= 15:
                                logger.warning(f"Certificado A1 vence em {dias} dias.")
                            elif dias <= 30:
                                logger.info(f"Certificado A1 vence em {dias} dias.")
                            break
            except (subprocess.SubprocessError, FileNotFoundError, ValueError) as e:
                logger.debug(f"Não foi possível validar certificado A1: {e}")
        except Exception as e:  # noqa: BLE001 — validação não pode crashar o boot
            logger.debug(f"Erro na validação de certificado: {e}")

    _verificar_certificado()
    notas_ctrl.set_motor(motor)
    pdv.set_supervisor_auth(supervisor_auth)
    caixa.set_supervisor_auth(supervisor_auth)
    notas_ctrl.set_supervisor_auth(supervisor_auth)

    # Propagação de usuário para controllers
    def on_usuario_alterado():
        user = auth.usuarioAtual
        if user:
            pdv.set_usuario(user["id"], user["papel"])
            caixa.set_usuario(user["id"], user["papel"])
            usuarios_ctrl.set_usuario(user["id"], user["papel"])
            cadastros_ctrl.set_usuario(user["id"], user["papel"])
            config_ctrl.set_usuario(user["id"], user["papel"])
        else:
            pdv.set_usuario(0, "garcom")
            caixa.set_usuario(0, "garcom")
            usuarios_ctrl.set_usuario(0, "garcom")
            cadastros_ctrl.set_usuario(0, "garcom")
            config_ctrl.set_usuario(0, "garcom")
    auth.usuarioAlterado.connect(on_usuario_alterado)

    # Timer de backup diário (24h)
    from src.services import backup_service
    backup_timer = QTimer()
    backup_timer.setInterval(24 * 60 * 60 * 1000)
    def fazer_backup_diario():
        try:
            conn_backup = database.connect(config.db_path())
            path = backup_service.backup_db(conn_backup)
            conn_backup.close()
            if backup_service.verificar_integridade(path):
                import logging
                logging.getLogger("kpdv").info(f"Backup diário OK: {path}")
        except (OSError, sqlite3.Error) as e:
            import logging
            logging.getLogger("kpdv").error(f"Falha no backup diário: {e}")
    backup_timer.timeout.connect(fazer_backup_diario)
    backup_timer.start()

    # Timer de reenvio de contingência (5 min)
    from src.services.fiscal_worker import ReenviarContingenciaWorker
    contingencia_timer = QTimer()
    contingencia_timer.setInterval(5 * 60 * 1000)  # 5 min
    def reenviar_contingencia():
        if motor is not None and not (motor is None):
            from PySide6.QtCore import QThreadPool
            worker = ReenviarContingenciaWorker(str(config.db_path()), motor)
            QThreadPool.globalInstance().start(worker)
    contingencia_timer.timeout.connect(reenviar_contingencia)
    contingencia_timer.start()

    # Timer de fila de impressão (15s)
    from src.db.repos import config_emitente as config_repo
    from src.services import printer_service
    from src.services.fiscal_worker import ImpressaoWorker
    impressao_timer = QTimer()
    impressao_timer.setInterval(15 * 1000)  # 15s
    def processar_fila_impressao():
        try:
            cfg = config_repo.obter(conn)
            for destino, (tipo, address) in {
                "caixa": (cfg.impressora_caixa_tipo, cfg.impressora_caixa_destino),
                "cozinha": (cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino),
                "bar": (cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino),
            }.items():
                if not address:
                    continue
                transporte = printer_service.transporte_por_config(tipo, address)
                worker = ImpressaoWorker(str(config.db_path()), destino, transporte)
                from PySide6.QtCore import QThreadPool
                QThreadPool.globalInstance().start(worker)
        except Exception as e:  # noqa: BLE001 — timer não pode crashar o app
            import logging
            logging.getLogger("kpdv").warning(f"Falha no timer de impresión: {e}")
    impressao_timer.timeout.connect(processar_fila_impressao)
    impressao_timer.start()

    # Injeta no contexto QML
    ctx = engine.rootContext()
    ctx.setContextProperty("authController", auth)
    ctx.setContextProperty("supervisorAuth", supervisor_auth)
    ctx.setContextProperty("screenLock", screen_lock)
    ctx.setContextProperty("cadastrosController", cadastros_ctrl)
    ctx.setContextProperty("usuariosController", usuarios_ctrl)
    ctx.setContextProperty("notasController", notas_ctrl)
    ctx.setContextProperty("pdvController", pdv)
    ctx.setContextProperty("caixaController", caixa)
    ctx.setContextProperty("configController", config_ctrl)
    ctx.setContextProperty("clientController", client_ctrl)
    ctx.setContextProperty("estoqueController", estoque_ctrl)
    ctx.setContextProperty("produtosModel", produtos_model)
    ctx.setContextProperty("mesasModel", mesas_model)
    ctx.setContextProperty("carrinhoModel", carrinho_model)
    ctx.setContextProperty("notasModel", notas_model)
    ctx.setContextProperty("auditoriaModel", auditoria_model)

    # Começa na tela de login
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "LoginPage.qml")))
    if not engine.rootObjects():
        conn.close()
        return 1

    # Quando login bem-sucedido, carrega Main.qml
    def on_login_sucesso():
        engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    auth.sucesso.connect(on_login_sucesso)

    code = app.exec()
    conn.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
