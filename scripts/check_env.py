#!/usr/bin/env python3
"""Diagnóstico rápido do ambiente de desenvolvimento do kPDV."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

QML_DIRS = [
    Path("/usr/lib/qt6/qml"),
    Path("/usr/lib64/qt6/qml"),
    Path("/usr/lib/x86_64-linux-gnu/qt6/qml"),
]
MODULOS_QML = ["org/kde/kirigami", "org/kde/kirigamiaddons/formcard", "org/kde/desktop"]


def sonda_estilo_qt() -> None:
    """Confere se o módulo QML do estilo Breeze (org.kde.desktop) é encontrado pelo Qt.

    Não usa QQuickStyle.name(): ele devolve o estilo pedido, mesmo quando o módulo
    não existe e o Qt cai para o Fusion. Pergunta ao Qt os caminhos de import reais.
    """
    import os

    print(f"[--] QT_QUICK_CONTROLS_STYLE exportado pela sessão: {os.environ.get('QT_QUICK_CONTROLS_STYLE')!r}")
    try:
        from PySide6.QtCore import QLibraryInfo

        caminhos = [QLibraryInfo.path(QLibraryInfo.LibraryPath.QmlImportsPath), *QML_DIRS]
    except ImportError as e:
        print(f"[FALTA] sonda de estilo: {e}")
        return
    achado = next((Path(c) for c in caminhos if (Path(c) / "org/kde/desktop").is_dir()), None)
    if achado is None:
        print("[FALTA] módulo QML org.kde.desktop não encontrado em nenhum caminho de import do Qt:")
        for c in caminhos:
            print(f"       - {c}")
        print("       Sem ele o app cai no Fusion. Instale o pacote qqc2-desktop-style.")
    else:
        print(f"[OK] módulo org.kde.desktop encontrado em {achado / 'org/kde/desktop'}")


def main() -> int:
    ok = True

    def linha(nome: str, bom: bool, detalhe: str = "") -> None:
        nonlocal ok
        ok = ok and bom
        print(f"[{'OK' if bom else 'FALTA'}] {nome} {detalhe}".rstrip())

    linha("Python >= 3.11", sys.version_info >= (3, 11), sys.version.split()[0])
    linha("SQLite >= 3.35", sqlite3.sqlite_version_info >= (3, 35), sqlite3.sqlite_version)

    try:
        import PySide6
        from PySide6.QtCore import qVersion

        linha("PySide6", True, f"{PySide6.__version__} (Qt {qVersion()})")
    except ImportError:
        linha("PySide6", False, "instale pelo gerenciador da distro")

    raiz = next((d for d in QML_DIRS if d.is_dir()), None)
    if raiz is None:
        linha("Módulos QML do sistema", False, "pasta qt6/qml não encontrada")
    else:
        for mod in MODULOS_QML:
            linha(f"QML {mod.replace('/', '.')}", (raiz / mod).is_dir(), str(raiz / mod))

    sonda_estilo_qt()

    for opcional in ("keyring", "escpos"):
        try:
            __import__(opcional)
            linha(f"{opcional} (opcional)", True)
        except ImportError:
            print(f"[--] {opcional} (opcional) não instalado")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
