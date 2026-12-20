"""ErroGlobalController — janela de erro global com diagnóstico copiável. Fase M0, S-5.

Exceções não tratadas (thread principal ou threads de worker) são logadas,
formatadas como diagnóstico e emitidas via sinal ``erroCritico``; o QML abre
um diálogo Kirigami com o texto e botão "Copiar diagnóstico" (suporte de
campo cola o texto no chamado). Sem app rodando, ``formatar_diagnostico``
ainda funciona como função pura.
"""

from __future__ import annotations

import logging
import platform
import sqlite3
import sys
import traceback

from PySide6.QtCore import Signal, Slot
from PySide6.QtGui import QGuiApplication

from src.ui.viewmodels.base import BaseViewModel


def formatar_diagnostico(tipo, valor, tb) -> str:
    """Monta o texto de diagnóstico completo de uma exceção não tratada."""
    partes = [
        "kPDV — erro inesperado",
        f"Python: {sys.version.split()[0]}",
        f"Plataforma: {platform.platform()}",
        f"SQLite: {sqlite3.sqlite_version}",
        "",
        "--- Exceção ---",
        "".join(traceback.format_exception(tipo, valor, tb)).rstrip(),
    ]
    try:
        from src import config

        partes.append(f"Dados: {config.data_dir()}")
        partes.append(f"Log: {config.log_dir() / 'kpdv.log'}")
    except Exception:
        logging.getLogger("kpdv").debug("falha ignorada (best-effort)")
    return "\n".join(partes)


class ErroGlobalController(BaseViewModel):
    """Expõe o erro global ao QML e mantém a instância ativa para o hook."""

    erroCritico = Signal(str)

    _instancia: ErroGlobalController | None = None

    def __init__(self, parent=None):
        super().__init__(parent)
        ErroGlobalController._instancia = self
        self._ultimo_diagnostico = ""

    def notificar(self, tipo, valor, tb) -> None:
        """Formata e emite o diagnóstico (chamado pelo excepthook)."""
        self._ultimo_diagnostico = formatar_diagnostico(tipo, valor, tb)
        self.erroCritico.emit(self._ultimo_diagnostico)

    @Slot(str, result=bool)
    def copiarDiagnostico(self, texto: str) -> bool:
        """Copia o diagnóstico para a área de transferência do sistema."""
        app = QGuiApplication.instance()
        if app is None:
            return False
        QGuiApplication.clipboard().setText(texto or self._ultimo_diagnostico)
        return True


def notificar_excecao(tipo, valor, tb) -> None:
    """Hook usado pelo ``logging_config``: avisa a instância ativa, se houver."""
    instancia = ErroGlobalController._instancia
    if instancia is not None:
        instancia.notificar(tipo, valor, tb)
