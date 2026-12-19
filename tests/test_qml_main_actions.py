"""Regressão: a lista `actions:` do Main.qml aceita só Kirigami.Action.

Kirigami.Separator dentro de `actions:` quebra o carregamento da tela principal
("Cannot assign object ... to list property actions"), e isso só aparecia depois do login.
"""

import re
from pathlib import Path

MAIN_QML = Path(__file__).resolve().parent.parent / "src" / "qml" / "Main.qml"


def test_actions_sem_separator_de_layout():
    texto = MAIN_QML.read_text(encoding="utf-8")
    bloco = re.search(r"actions:\s*\[(.*?)\n\s*\]", texto, re.S)
    assert bloco, "bloco actions: não encontrado em Main.qml"
    assert "Kirigami.Separator" not in bloco.group(1)
    assert "separator: true" in bloco.group(1)
