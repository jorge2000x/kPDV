"""Configuração de logs com filtro de segredos. Plano 13."""

from __future__ import annotations

import logging
import logging.handlers
import re
import sys
import threading
from pathlib import Path

from src import config

_Padroes = [
    (re.compile(
        r"(senha\w*|password\w*|pwd|token\w*|csc[_-]?(?:token|id)|secret\w*)([\"\s:=]+)([^\s,\"}\]]+)",
        re.IGNORECASE,
    ), r"\1\2***MASKED***"),
    (re.compile(r"([A-Fa-f0-9]{40,})"), "***CHAVE***"),  # chaves de acesso NF-e
    (re.compile(r"\.pfx\b"), "***.pfx***"),
]


class FiltroSegredos(logging.Filter):
    """Mascará senhas, CSC, tokens e caminhos de certificado nos logs."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        for padrao, repl in _Padroes:
            msg = padrao.sub(repl, msg)
        record.msg = msg
        record.args = ()
        return True


def configurar(diretorio_log: Path | None = None, nivel: str | None = None) -> logging.Logger:
    """Configura logging rotativo com filtro de segredos."""
    diretorio_log = diretorio_log or config.log_dir()
    diretorio_log.mkdir(parents=True, exist_ok=True)
    # Precedência: argumento > variável de ambiente > TOML [log] nivel > INFO.
    nivel = (
        nivel
        or __import__("os").environ.get("KPDV_LOG_LEVEL")
        or config.obter_config("log.nivel")
        or "INFO"
    )

    logger = logging.getLogger("kpdv")
    logger.setLevel(getattr(logging, nivel.upper(), logging.INFO))

    # Evita handlers duplicados
    if logger.handlers:
        return logger

    handler = logging.handlers.RotatingFileHandler(
        diretorio_log / "kpdv.log", maxBytes=5 * 1024 * 1024, backupCount=5,
        encoding="utf-8",
    )
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    handler.setFormatter(formatter)
    handler.addFilter(FiltroSegredos())
    logger.addHandler(handler)

    # Console handler (apenas erros)
    console = logging.StreamHandler(sys.stderr)
    console.setLevel(logging.WARNING)
    console.setFormatter(formatter)
    logger.addHandler(console)

    # Captura exceções não tratadas: loga e avisa o ErroGlobalController,
    # que abre o diálogo Kirigami com o diagnóstico copiável (S-5).
    def _notificar_ui(type_, value, tb):
        try:
            from src.controllers.erro_global import notificar_excecao
            notificar_excecao(type_, value, tb)
        except Exception:  # noqa: BLE001 — hook de erro nunca pode explodir
            pass

    def excepthook(type_, value, traceback):
        logger.critical("Exceção não tratada", exc_info=(type_, value, traceback))
        _notificar_ui(type_, value, traceback)

    sys.excepthook = excepthook

    def thread_excepthook(args):
        logger.critical("Exceção não tratada em thread",
                        exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
        _notificar_ui(args.exc_type, args.exc_value, args.exc_traceback)

    threading.excepthook = thread_excepthook

    return logger


def obter_logger(nome: str = "kpdv") -> logging.Logger:
    return logging.getLogger(nome)
