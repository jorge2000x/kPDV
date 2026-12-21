"""Bootstrap do kPDV: estilo KDE, SQLite, engine QML, autenticação.

Execute na raiz do repositório:  python -m src.main

Fase 2, passo 12: main.py contém apenas bootstrap. A lógica de negócio
está em app_context.py (conexão, motor, controllers) e timers.py (timers).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtWidgets import QApplication

from src import (  # noqa: F401  (importar registra os @QmlElement)
    controllers,
    models,
)
from src.ui.estilo import aplicar_estilo, raiz_com_modulo_estilo

QML_DIR = Path(__file__).parent / "qml"

QML_SYSTEM_PATHS = [
    "/usr/lib/qt6/qml",
    "/usr/lib64/qt6/qml",
    "/usr/lib/x86_64-linux-gnu/qml",
]


def _verificar_estilo(engine: QQmlApplicationEngine) -> None:
    """Avisa no log se o módulo org.kde.desktop não existe em nenhum caminho de import.

    Sem ele, o Qt usa outro estilo em silêncio (o QQuickStyle.name() não serve
    para checar: devolve o estilo pedido).
    """
    import logging

    from PySide6.QtCore import QLibraryInfo

    caminhos = [
        *engine.importPathList(),
        QLibraryInfo.path(QLibraryInfo.LibraryPath.QmlImportsPath),
        *QML_SYSTEM_PATHS,
    ]
    if raiz_com_modulo_estilo(caminhos) is None:
        logging.getLogger("kpdv").warning(
            "Módulo QML org.kde.desktop não encontrado em %s: o Qt vai usar outro estilo. "
            "Instale o pacote qqc2-desktop-style.",
            caminhos,
        )


def main() -> int:
    # Antes de criar a QApplication/engine (o Qt lê a variável nesse momento).
    # Força o Breeze: setdefault mantinha o Fusion se a sessão já exportasse outro.
    aplicar_estilo(os.environ)

    from src.app_context import criar_contexto
    from src.timers import ApplicationTimers

    # QApplication PRIMEIRO: controllers (ex.: ScreenLock) criam QTimer no __init__,
    # e QObject::startTimer sem event dispatcher falha silenciosamente.
    app = QApplication(sys.argv)

    # Contexto da aplicação (conexão, motor, controllers, models) — depois do app
    ctx = criar_contexto()

    # i18n (S-1): carrega a tradução compilada se existir; sem ela, os
    # textos qsTr() usam o português do código-fonte como padrão.
    from PySide6.QtCore import QTranslator

    _tradutor = QTranslator(app)
    _qm = QML_DIR.parent / "translations" / "kpdv_pt_BR.qm"
    if _qm.exists() and _tradutor.load(str(_qm)):
        app.installTranslator(_tradutor)
    app.setApplicationName("kPDV")
    app.setApplicationDisplayName("kPDV — Ponto de Venda")
    app.setOrganizationName("kPDV")
    app.setDesktopFileName("br.com.kpdv")

    from PySide6.QtGui import QIcon

    if not QIcon.themeName():
        QIcon.setThemeName("breeze")

    engine = QQmlApplicationEngine()
    # Bundle PyInstaller: módulos QML copiados para <_MEIPASS>/qml (Kirigami etc.)
    _bundle_qml = QML_DIR.parent.parent / "qml"
    if _bundle_qml.exists():
        engine.addImportPath(str(_bundle_qml))
    extra_qml = os.environ.get("KPDV_QML_IMPORT_PATH")
    if extra_qml:
        engine.addImportPath(extra_qml)
    else:
        for path in QML_SYSTEM_PATHS:
            if Path(path).exists():
                engine.addImportPath(path)
                break

    # Inicia timers da aplicação
    timers = ApplicationTimers(motor=ctx.motor)
    timers.iniciar_todos()

    # Injeta context properties no QML
    ctx_qml = engine.rootContext()
    for nome, obj in ctx.context_properties().items():
        ctx_qml.setContextProperty(nome, obj)

    # Começa na tela de login. LoginWindow hospeda LoginPage numa janela: a página
    # sozinha como raiz não aparece (Kirigami.Page não é Window).
    _verificar_estilo(engine)
    engine.load(QUrl.fromLocalFile(str(QML_DIR / "LoginWindow.qml")))
    if not engine.rootObjects():
        ctx.close()
        timers.parar_todos()
        return 1

    # Quando login bem-sucedido, carrega Main.qml
    def on_login_sucesso():
        # Carrega a principal ANTES de fechar o login: se ela falhar, a janela de
        # login continua aberta em vez de o app ficar sem nenhuma janela.
        antigas = list(engine.rootObjects())
        engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
        if len(engine.rootObjects()) <= len(antigas):
            import logging

            logging.getLogger("kpdv").critical("Falha ao carregar Main.qml após login")
            return
        for raiz in antigas:
            raiz.close()

    ctx.auth.sucesso.connect(on_login_sucesso)

    code = app.exec()
    timers.parar_todos()
    ctx.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
