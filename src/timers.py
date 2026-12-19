"""Timers da aplicação kPDV — backup, contingência e impressão.

Fase 2, passo 12: tira a lógica de timers do main.py.
"""

from __future__ import annotations

import sqlite3

from src import config
from src.db import database
from src.db.repos import config_emitente as config_repo
from src.services import backup_service, printer_service


class ApplicationTimers:
    """Gerencia os timers periódicos da aplicação."""

    def __init__(self, motor):
        self._motor = motor
        self._backup_timer = None
        self._contingencia_timer = None
        self._impressao_timer = None
        self._reenviando_ativo = False
        self._workers_impressao_ativos: dict[str, bool] = {}

    def iniciar_todos(self):
        """Inicia todos os timers."""
        self._iniciar_backup()
        self._iniciar_contingencia()
        self._iniciar_impressao()

    def _iniciar_backup(self):
        """Timer de backup diário (24h) — fase 2, passo 9."""
        from PySide6.QtCore import QTimer
        self._backup_timer = QTimer()
        self._backup_timer.setInterval(24 * 60 * 60 * 1000)
        self._backup_timer.timeout.connect(self._fazer_backup_diario)
        self._backup_timer.start()

    def _fazer_backup_diario(self):
        try:
            conn = database.connect(config.db_path())
            resultado = backup_service.backup_completo(conn)
            conn.close()
            import logging
            if resultado["integridade"]:
                logging.getLogger("kpdv").info(f"Backup diário OK: {resultado['backup_db']}")
            else:
                logging.getLogger("kpdv").warning("Backup diário com integridade inválida!")
        except (OSError, sqlite3.Error) as e:
            import logging
            logging.getLogger("kpdv").error(f"Falha no backup diário: {e}")

    def _iniciar_contingencia(self):
        """Timer de reenvio de contingência (5 min) — fase 2, passo 5."""
        from PySide6.QtCore import QTimer
        self._contingencia_timer = QTimer()
        self._contingencia_timer.setInterval(5 * 60 * 1000)
        self._contingencia_timer.timeout.connect(self._reenviar_contingencia)
        self._contingencia_timer.start()

    def _reenviar_contingencia(self):
        from PySide6.QtCore import QThreadPool

        from src.services.fiscal_worker import ReenviarContingenciaWorker
        if self._reenviando_ativo:
            return
        if self._motor is None:
            return
        self._reenviando_ativo = True
        worker = ReenviarContingenciaWorker(str(config.db_path()), self._motor)

        def _on_done(_):
            self._reenviando_ativo = False

        worker.signals.resultado.connect(_on_done)
        worker.signals.erro.connect(lambda _: _on_done(None))
        QThreadPool.globalInstance().start(worker)

    def _iniciar_impressao(self):
        """Timer de fila de impressão (15s) — fase 2, passos 2 e 4."""
        from PySide6.QtCore import QTimer
        self._impressao_timer = QTimer()
        self._impressao_timer.setInterval(15 * 1000)
        self._impressao_timer.timeout.connect(self._processar_fila_impressao)
        self._impressao_timer.start()

    def _processar_fila_impressao(self):
        from PySide6.QtCore import QThreadPool

        from src.services.fiscal_worker import ImpressaoWorkerMulti
        try:
            conn = database.connect(config.db_path())
            cfg = config_repo.obter(conn)
            conn.close()

            destinos = {
                "caixa": (cfg.impressora_caixa_tipo, cfg.impressora_caixa_destino),
                "cozinha": (cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino),
                "bar": (cfg.impressora_cozinha_tipo, cfg.impressora_cozinha_destino),
            }

            # Agrupa por impressora física (chave tipo+endereço)
            por_impressora: dict[str, list[str]] = {}
            for destino, (tipo, address) in destinos.items():
                if not address:
                    continue
                chave = f"{tipo}://{address}"
                por_impressora.setdefault(chave, []).append(destino)

            for chave, dests in por_impressora.items():
                if self._workers_impressao_ativos.get(chave):
                    continue
                tipo, address = destinos[dests[0]]
                self._workers_impressao_ativos[chave] = True
                transporte = printer_service.transporte_por_config(tipo, address)
                worker = ImpressaoWorkerMulti(str(config.db_path()), dests, transporte, chave)

                def _on_done(_, k=chave):
                    self._workers_impressao_ativos[k] = False

                worker.signals.resultado.connect(_on_done)
                worker.signals.erro.connect(lambda _: _on_done(None))
                QThreadPool.globalInstance().start(worker)
        except Exception as e:  # noqa: BLE001
            import logging
            logging.getLogger("kpdv").warning(f"Falha no timer de impressão: {e}")

    def parar_todos(self):
        """Para todos os timers."""
        for timer in (self._backup_timer, self._contingencia_timer, self._impressao_timer):
            if timer:
                timer.stop()
