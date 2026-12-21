"""Estilo visual do Qt Quick Controls (Breeze via org.kde.desktop).

Função sem Qt, para ser testável sem PySide6. Precisa rodar antes de criar a
QApplication e o engine, porque o Qt lê QT_QUICK_CONTROLS_STYLE nessa hora.
"""

from __future__ import annotations

from collections.abc import MutableMapping

ESTILO_PADRAO = "org.kde.desktop"
VARIAVEL = "QT_QUICK_CONTROLS_STYLE"


def aplicar_estilo(ambiente: MutableMapping[str, str]) -> str:
    """Força o estilo Breeze, mesmo que o ambiente já exporte outro.

    ``setdefault`` não bastava: uma sessão que exporta ``Fusion`` mantinha o
    Fusion. Quem quiser testar outro estilo usa ``KPDV_ESTILO_QML``.
    """
    escolhido = ambiente.get("KPDV_ESTILO_QML") or ESTILO_PADRAO
    ambiente[VARIAVEL] = escolhido
    return escolhido


def estilo_ok(estilo_ativo: str, esperado: str = ESTILO_PADRAO) -> bool:
    """True se o estilo que o Qt usou é o esperado (sem fallback para Fusion etc.)."""
    return estilo_ativo.strip().lower() == esperado.lower()
