"""Bootstrap do kPDV: estilo KDE, SQLite, engine QML, autenticação.

Execute na raiz do repositório:  python -m src.main
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Precisa estar definido ANTES de criar a aplicação/engine.
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")

from PySide6.QtCore import QUrl  # noqa: E402
from PySide6.QtQml import QQmlApplicationEngine  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402  (qqc2-desktop-style exige QApplication)

from src import config  # noqa: E402
from src import controllers, models  # noqa: E402,F401  (importar registra os @QmlElement)
from src.db import database  # noqa: E402

QML_DIR = Path(__file__).parent / "qml"


def main() -> int:
    config.ensure_dirs()
    conn = database.connect(config.db_path())
    database.migrate(conn)

    app = QApplication(sys.argv)
    app.setApplicationName("kPDV")
    app.setOrganizationName("kPDV")

    engine = QQmlApplicationEngine()
    extra_qml = os.environ.get("KPDV_QML_IMPORT_PATH")
    if extra_qml:
        engine.addImportPath(extra_qml)

    # Instanciar controllers e models
    from src.controllers.pdv_controller import PdvController
    from src.controllers.caixa_controller import CaixaController
    from src.controllers.config_controller import ConfigController
    from src.controllers.auth_controller import AuthController
    from src.models.produtos_model import ProdutosModel
    from src.models.mesas_model import MesasModel
    from src.models.carrinho_model import CarrinhoModel

    auth = AuthController(conn)
    pdv = PdvController(conn)
    caixa = CaixaController(conn)
    config_ctrl = ConfigController(conn)
    produtos_model = ProdutosModel(conn)
    mesas_model = MesasModel(conn)
    carrinho_model = CarrinhoModel(conn)

    # Motor fiscal (PyNFe como fallback se ACBrLib não disponível)
    motor = None
    try:
        from src.services.motores.acbr import AcbrMotor
        acbr = AcbrMotor()
        if acbr.disponivel:
            acbr.carregar()
            motor = acbr
    except Exception:
        pass
    if motor is None:
        # Fallback: motor dummy que retorna erro de rede (contingência)
        from src.services.fiscal_service import MotorFiscal, ResultadoFiscal, StatusNota
        class MotorDummy(MotorFiscal):
            def emitir(self, payload, *, contingencia=False):
                return ResultadoFiscal(status=StatusNota.CONTINGENCIA, erro_de_rede=True,
                                       motivo_sefaz="Motor fiscal não configurado")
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

    # Conecta autenticação aos controllers
    def on_usuario_alterado():
        user = auth.usuarioAtual
        if user:
            pdv.set_usuario(user["id"], user["papel"])
        else:
            pdv.set_usuario(0, "garcom")
    auth.usuarioAlterado.connect(on_usuario_alterado)

    # Backup agendado diário (04:00) — plano 13
    from PySide6.QtCore import QTimer
    from src.services import backup_service
    backup_timer = QTimer()
    backup_timer.setInterval(24 * 60 * 60 * 1000)  # 24h
    def fazer_backup_diario():
        try:
            conn_backup = database.connect(config.db_path())
            path = backup_service.backup_db(conn_backup)
            conn_backup.close()
            if backup_service.verificar_integridade(path):
                import logging
                logging.getLogger("kpdv").info(f"Backup diário OK: {path}")
        except Exception as e:
            import logging
            logging.getLogger("kpdv").error(f"Falha no backup diário: {e}")
    backup_timer.timeout.connect(fazer_backup_diario)
    backup_timer.start()

    # Injeta motor no ConfigController para testes
    config_ctrl.set_motor(motor)

    ctx = engine.rootContext()
    ctx.setContextProperty("authController", auth)
    ctx.setContextProperty("pdvController", pdv)
    ctx.setContextProperty("caixaController", caixa)
    ctx.setContextProperty("configController", config_ctrl)
    ctx.setContextProperty("produtosModel", produtos_model)
    ctx.setContextProperty("mesasModel", mesas_model)
    ctx.setContextProperty("carrinhoModel", carrinho_model)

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
