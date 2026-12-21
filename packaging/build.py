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
import subprocess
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


# Tema de plataforma do KDE (plasma-integration). Sem ele o Qt cai no tema do portal
# e o Breeze não aparece. O plugin é compilado contra o Qt do Arch, o mesmo que o
# PySide6 do build usa, então ele e as bibliotecas que ele precisa entram no bundle.
# Nome exato varia entre versões do Qt (ex.: KDEPlatformTheme6): busca por padrão
PADRAO_TEMA_KDE = "KDE*PlatformTheme*.so*"  # ex.: KDEPlasmaPlatformTheme6.so
# Bibliotecas da base do sistema: o bundle já usa as do próprio Python/glibc
LIBS_BASE_EXCLUIDAS = (
    "linux-vdso",
    "ld-linux",
    "libc.so",
    "libm.so",
    "libdl.so",
    "libpthread.so",
    "librt.so",
    "libgcc_s.so",
    "libstdc++.so",
)


def _dirs_plugins_tema() -> list[Path]:
    candidatos = [
        Path("/usr/lib/qt6/plugins/platformthemes"),
        Path("/usr/lib64/qt6/plugins/platformthemes"),
        Path("/usr/lib/x86_64-linux-gnu/qt6/plugins/platformthemes"),
    ]
    return [c for c in candidatos if c.is_dir()]


def _dependencias(lib: Path) -> list[Path]:
    """Bibliotecas compartilhadas que ``lib`` usa, segundo o ldd (sem a base excluída)."""
    saida = subprocess.run(["ldd", str(lib)], capture_output=True, text=True, check=False).stdout
    deps: list[Path] = []
    for linha in saida.splitlines():
        if "=>" not in linha:
            continue
        caminho = linha.split("=>", 1)[1].split("(")[0].strip()
        if not caminho or caminho == "not found":
            continue
        dep = Path(caminho)
        if any(dep.name.startswith(base) for base in LIBS_BASE_EXCLUIDAS):
            continue
        deps.append(dep)
    return deps


def _copiar_tema_kde() -> None:
    """Embute o plugin de tema do Plasma e as libs que ele precisa (KF6, QtWidgets...)."""
    plugin = next(
        (achado for d in _dirs_plugins_tema() for achado in sorted(d.glob(PADRAO_TEMA_KDE)) if achado.is_file()),
        None,
    )
    if plugin is None:
        print("AVISO: plugin do tema KDE (plasma-integration) não encontrado — bundle sem Breeze nativo.")
        for d in _dirs_plugins_tema():
            print(f"  conteúdo de {d}: {sorted(x.name for x in d.iterdir())}")
        print(f"  pastas consultadas: {[str(c) for c in _dirs_plugins_tema()]}")
        return

    interno = ALVO / "_internal"
    destino_plugins = interno / "PySide6" / "Qt" / "plugins" / "platformthemes"
    destino_plugins.mkdir(parents=True, exist_ok=True)
    shutil.copy2(plugin, destino_plugins / plugin.name)

    # Libs que o bundle já tem (PySide6/Qt) não são substituídas: são do mesmo Qt
    presentes = {p.name for p in interno.rglob("*.so*")}
    copiadas: list[str] = []
    pendentes = _dependencias(plugin)
    while pendentes:
        lib = pendentes.pop()
        if lib.name in presentes:
            continue
        presentes.add(lib.name)
        shutil.copy2(lib, interno / lib.name)
        copiadas.append(lib.name)
        pendentes.extend(_dependencias(lib))
    print(f"Tema KDE embutido ({plugin.name}); libs extras: {len(copiadas)}")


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
        # PyGObject (gi) vem como dependência do plasma-integration; o kPDV não usa
        # e o hook-gi do PyInstaller quebra quando ele está presente no ambiente.
        "--exclude-module",
        "gi",
        "--collect-submodules",
        "keyring",
        "--add-data",
        f"{RAIZ / 'src' / 'qml'}{separador}src/qml",
        "--add-data",
        f"{RAIZ / 'src' / 'db' / 'migrations'}{separador}src/db/migrations",
    ]
    pyinstaller_run(args)
    _copiar_kirigami()
    _copiar_tema_kde()
    print(f"Bundle gerado em: {ALVO}")
    return 0


if __name__ == "__main__":
    sys.exit(main_build())
