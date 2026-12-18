"""Bootstrap do kPDV: estilo KDE, SQLite, engine QML.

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
    # Só necessário em venv fora do sistema (ver docs/plans/01-fundacao-bootstrap.md).
    extra_qml = os.environ.get("KPDV_QML_IMPORT_PATH")
    if extra_qml:
        engine.addImportPath(extra_qml)

    # Instanciar controllers e expô-los ao QML como context properties
    from src.controllers.pdv_controller import PdvController
    from src.controllers.caixa_controller import CaixaController
    from src.controllers.config_controller import ConfigController
    from src.models.produtos_model import ProdutosModel
    from src.models.mesas_model import MesasModel
    from src.models.carrinho_model import CarrinhoModel

    pdv = PdvController(conn)
    caixa = CaixaController(conn)
    config_ctrl = ConfigController(conn)
    produtos_model = ProdutosModel(conn)
    mesas_model = MesasModel(conn)
    carrinho_model = CarrinhoModel(conn)

    ctx = engine.rootContext()
    ctx.setContextProperty("pdvController", pdv)
    ctx.setContextProperty("caixaController", caixa)
    ctx.setContextProperty("configController", config_ctrl)
    ctx.setContextProperty("produtosModel", produtos_model)
    ctx.setContextProperty("mesasModel", mesas_model)
    ctx.setContextProperty("carrinhoModel", carrinho_model)

    engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
    if not engine.rootObjects():
        conn.close()
        return 1

    code = app.exec()
    conn.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
