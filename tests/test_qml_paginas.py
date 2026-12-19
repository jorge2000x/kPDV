"""Compila e instancia todas as páginas QML (src/qml/*.qml) com Qt e Kirigami reais.

Roda em processo separado: o conftest mocka PySide6 nos testes sem Qt, e aqui precisamos
do Qt de verdade. Pula se Kirigami não estiver instalado (ex.: Ubuntu do CI de testes);
no job `qml` do workflow appimage.yml (Arch, com Kirigami 6) ele é obrigatório.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent

SCRIPT = r"""
import json, os, sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "org.kde.desktop")
raiz = Path(sys.argv[1])
qml_dir = raiz / "src" / "qml"

try:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
except ImportError as e:
    print(json.dumps({"__skip__": str(e)}))
    sys.exit(0)

app = QGuiApplication(["kpdv-teste"])
sys.path.insert(0, str(raiz))
from src import controllers, models  # noqa: E402,F401  (registra os @QmlElement)

engine = QQmlEngine()
engine.addImportPath(str(qml_dir))
for p in ("/usr/lib/qt6/qml", "/usr/lib64/qt6/qml", "/usr/lib/x86_64-linux-gnu/qml"):
    if Path(p).exists():
        engine.addImportPath(p)

resultado = {}
for arq in sorted(qml_dir.glob("*.qml")):
    erros = []
    comp = QQmlComponent(engine, QUrl.fromLocalFile(str(arq)))
    if comp.isError():
        erros += [e.toString() for e in comp.errors()]
    else:
        obj = comp.create()
        if obj is None:
            erros += [e.toString() for e in comp.errors()] or ["create() devolveu None"]
    resultado[arq.name] = erros
print(json.dumps(resultado))
"""


def test_todas_as_paginas_qml_compilam():
    proc = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(RAIZ)],
        capture_output=True,
        text=True,
        timeout=240,
    )
    linhas = [ln for ln in proc.stdout.splitlines() if ln.startswith("{")]
    assert linhas, f"script QML não imprimiu resultado.\nstderr:\n{proc.stderr[-3000:]}"
    resultado = json.loads(linhas[-1])

    if "__skip__" in resultado:
        pytest.skip(f"PySide6 indisponível: {resultado['__skip__']}")

    if any("org.kde.kirigami" in e and "not installed" in e for erros in resultado.values() for e in erros):
        pytest.skip("Kirigami não instalado neste ambiente")

    falhas = {arq: erros for arq, erros in resultado.items() if erros}
    if falhas:
        relatorio = "\n".join(
            f"\n{arq}:\n  " + "\n  ".join(erros) for arq, erros in falhas.items()
        )
        pytest.fail(f"{len(falhas)} página(s) QML com erro:{relatorio}")
