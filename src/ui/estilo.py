"""Estilo visual do Qt Quick Controls (Breeze via org.kde.desktop).

Função sem Qt, para ser testável sem PySide6. Precisa rodar antes de criar a
QApplication e o engine, porque o Qt lê QT_QUICK_CONTROLS_STYLE nessa hora.
"""

from __future__ import annotations

from collections.abc import Iterable, MutableMapping
from pathlib import Path

ESTILO_PADRAO = "org.kde.desktop"
VARIAVEL = "QT_QUICK_CONTROLS_STYLE"
# Pasta do módulo QML que implementa o estilo (pacote qqc2-desktop-style).
MODULO_ESTILO = Path("org/kde/desktop")


def aplicar_estilo(ambiente: MutableMapping[str, str]) -> str:
    """Força o estilo Breeze, mesmo que o ambiente já exporte outro.

    ``setdefault`` não bastava: uma sessão que exporta ``Fusion`` mantinha o
    Fusion. Quem quiser testar outro estilo usa ``KPDV_ESTILO_QML``.
    """
    escolhido = ambiente.get("KPDV_ESTILO_QML") or ESTILO_PADRAO
    ambiente[VARIAVEL] = escolhido
    return escolhido


def raiz_com_modulo_estilo(raizes: Iterable[str | Path]) -> Path | None:
    """Primeira raiz de import QML que contém org/kde/desktop, ou None.

    Não usar QQuickStyle.name() para isso: ele devolve o estilo *pedido*, mesmo
    quando o módulo não existe e o Qt cai para outro estilo.
    """
    for raiz in raizes:
        candidata = Path(raiz)
        if (candidata / MODULO_ESTILO).is_dir():
            return candidata
    return None
