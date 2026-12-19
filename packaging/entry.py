"""Ponto de entrada do executável empacotado (PyInstaller).

Fora do pacote ``src`` de propósito: o PyInstaller analisa a partir daqui e
encontra ``src.main`` via ``--paths`` (raiz do repo) passado pelo build.
"""

from __future__ import annotations

import sys

from src.main import main

if __name__ == "__main__":
    sys.exit(main())
