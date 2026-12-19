"""Build PyInstaller do kPDV (Linux/Windows) — spike S-3, ver packaging/README.md.

Uso:
    pip install pyinstaller PySide6-Essentials keyring
    python packaging/build.py

Estratégia:
- ``--collect-all PySide6`` para plugins QML/Qt do wheel;
- datas do app: ``src/qml`` e ``src/db/migrations`` (o ``__file__`` dentro do
  bundle resolve para ``_MEIPASS/src/...``, mesmo layout do repo);
- Kirigami do sistema (``org.kde.kirigami``/``kirigamiaddons``), se presente
  nos caminhos QML da distro, é copiado para ``_internal/qml/`` do bundle —
  é a rota (b) do spike. Sem Kirigami no sistema (ex.: runner Windows), o app
  empacotado sobe mas as páginas Kirigami não renderizam: plano B no ADR 0002.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ALVO = RAIZ / "dist" / "kpdv"
# "desktop" = estilo org.kde.desktop (pacote qqc2-desktop-style), usado em QT_QUICK_CONTROLS_STYLE
MODULOS_KDE = ("kirigami", "kirigamiaddons", "kirigamiaddons2", "desktop")


def _dirs_qml_sistema() -> list[Path]:
    candidatos: list[Path] = []
    env = os.environ.get("QT_QML_IMPORT_PATH", "")
    candidatos.extend(Path(p) for p in env.split(os.pathsep) if p)
    candidatos.extend(
        [
            Path("/usr/lib/qt6/qml"),
            Path("/usr/lib64/qt6/qml"),
            Path("/usr/lib/x86_64-linux-gnu/qt6/qml"),
        ]
    )
    return [c for c in candidatos if c.is_dir()]


def _copiar_kirigami() -> None:
    """Cópia best-effort dos módulos QML do Kirigami para dentro do bundle."""
    destino_base = ALVO / "_internal" / "qml" / "org" / "kde"
    copiados: list[str] = []
    for base in _dirs_qml_sistema():
        for modulo in MODULOS_KDE:
            origem = base / "org" / "kde" / modulo
            destino = destino_base / modulo
            if origem.is_dir() and not destino.exists():
                shutil.copytree(origem, destino)
                copiados.append(modulo)
    if copiados:
        print(f"Kirigami copiado para o bundle: {', '.join(sorted(set(copiados)))}")
    else:
        print("AVISO: módulos Kirigami não encontrados no sistema — bundle sem Kirigami (ver ADR 0002, plano B).")


def main_build() -> int:
    try:
        from PyInstaller.__main__ import run as pyinstaller_run
    except ImportError:
        print("PyInstaller não instalado: pip install pyinstaller", file=sys.stderr)
        return 2

    separador = os.pathsep
    args = [
        str(RAIZ / "packaging" / "entry.py"),
        "--name",
        "kpdv",
        "--onedir",
        "--noconfirm",
        "--clean",
        "--distpath",
        str(RAIZ / "dist"),
        "--workpath",
        str(RAIZ / "build" / "pyinstaller"),
        "--paths",
        str(RAIZ),
        "--collect-all",
        "PySide6",
        # kPDV não usa WebEngine; excluir evita o hook que procura traduções do qtwebengine
        # (ausentes no pacote pyside6 do Arch).
        "--exclude-module",
        "PySide6.QtWebEngineCore",
        "--exclude-module",
        "PySide6.QtWebEngineQuick",
        "--exclude-module",
        "PySide6.QtWebEngineWidgets",
        "--collect-submodules",
        "keyring",
        "--add-data",
        f"{RAIZ / 'src' / 'qml'}{separador}src/qml",
        "--add-data",
        f"{RAIZ / 'src' / 'db' / 'migrations'}{separador}src/db/migrations",
    ]
    pyinstaller_run(args)
    _copiar_kirigami()
    print(f"Bundle gerado em: {ALVO}")
    return 0


if __name__ == "__main__":
    sys.exit(main_build())
