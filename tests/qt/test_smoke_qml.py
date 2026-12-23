"""Smoke test QML com Qt real (fase 0, item 4). Ver também tests/test_qml_paginas.py.

Sobe o contexto real do app (banco temporário), carrega Main.qml e cada página
(src/qml/**/*.qml) e falha se o Qt emitir aviso que não seja ruído conhecido
(ReferenceError, TypeError, binding loop, propriedade inexistente...).

Roda só com PySide6 real. Para rodar:
    QT_QPA_PLATFORM=offscreen pytest tests/qt/test_smoke_qml.py -m qt
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tests.qml_utils import RUIDO_ESPERADO

QML_DIR = Path(__file__).resolve().parent.parent.parent / "src" / "qml"


# Pula todos os testes deste módulo se PySide6 real não estiver disponível.
# Verificamos antes dos mocks do conftest serem instalados.
def _pyside6_real_disponivel() -> bool:
    try:
        import PySide6

        # Se chegou aqui sem mock, é o PySide6 real
        return hasattr(PySide6, "__version__")
    except (ImportError, AttributeError):
        return False


pyside6_disponivel = _pyside6_real_disponivel()
pytestmark = [
    pytest.mark.qt,
    pytest.mark.skipif(not pyside6_disponivel, reason="PySide6 não instalado"),
]


def _reais(avisos: list[str]) -> list[str]:
    return [m for m in avisos if not any(r in m for r in RUIDO_ESPERADO)]


@pytest.fixture
def qapp():
    """Cria uma QApplication offscreen para os testes."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def contexto_qml(qapp, tmp_path, monkeypatch):
    """Engine com os context properties reais do app e captura de avisos do Qt."""
    from PySide6.QtCore import QtMsgType, qInstallMessageHandler
    from PySide6.QtQml import QQmlApplicationEngine

    from src.app_context import criar_contexto

    monkeypatch.setenv("KPDV_DATA_DIR", str(tmp_path / "dados"))
    ctx = criar_contexto()
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(QML_DIR))
    for nome, obj in ctx.context_properties().items():
        engine.rootContext().setContextProperty(nome, obj)

    avisos: list[str] = []

    def _captura(tipo, _contexto, msg):
        if tipo in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
            avisos.append(msg)

    qInstallMessageHandler(_captura)
    yield engine, avisos
    qInstallMessageHandler(None)
    ctx.close()


class TestSmokeQml:
    def test_main_qml_carrega_sem_avisos(self, contexto_qml):
        from PySide6.QtCore import QUrl

        engine, avisos = contexto_qml
        engine.load(QUrl.fromLocalFile(str(QML_DIR / "Main.qml")))
        assert engine.rootObjects(), "Main.qml não produziu root object"
        assert not _reais(avisos), f"avisos do Qt ao carregar Main.qml: {_reais(avisos)}"

    def test_todas_paginas_sem_avisos(self, contexto_qml):
        from PySide6.QtCore import QCoreApplication, QUrl

        engine, avisos = contexto_qml
        problemas: dict[str, list[str]] = {}
        # Só páginas de topo: componentes precisam dos dados do pai e rodam dentro delas
        for arq in sorted(QML_DIR.glob("*.qml")):
            if arq.name == "Main.qml":
                continue  # já testado acima
            avisos.clear()
            engine.load(QUrl.fromLocalFile(str(arq)))
            for _ in range(5):
                QCoreApplication.processEvents()
            if _reais(avisos):
                problemas[str(arq.relative_to(QML_DIR))] = _reais(avisos)
        assert not problemas, f"avisos do Qt em {len(problemas)} arquivo(s): {problemas}"
