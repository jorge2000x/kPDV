"""Tarefas em segundo plano: I/O lento fora da thread da UI (CLAUDE.md).

``executar`` roda ``fn(conn)`` num QThreadPool com uma conexão SQLite própria
(conexões não são compartilhadas entre threads) e devolve o resultado para a
thread principal pelos callbacks ``sucesso`` e ``falha``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

from src import config
from src.db import database


class _Desfecho(QObject):
    concluido = Signal(object)
    falhou = Signal(str)


# Mantém os objetos vivos até o resultado chegar à thread principal.
_EM_CURSO: set[_Desfecho] = set()


class _Tarefa(QRunnable):
    def __init__(self, fn: Callable[[Any], Any], desfecho: _Desfecho):
        super().__init__()
        self._fn = fn
        self._desfecho = desfecho

    def run(self) -> None:
        conn = None
        try:
            conn = database.connect(config.db_path())
            valor = self._fn(conn)
        except Exception as exc:
            self._desfecho.falhou.emit(str(exc))
        else:
            self._desfecho.concluido.emit(valor)
        finally:
            if conn is not None:
                conn.close()


def executar(
    fn: Callable[[Any], Any],
    sucesso: Callable[[Any], None],
    falha: Callable[[str], None],
) -> None:
    """Agenda ``fn(conn)`` em segundo plano; ``sucesso``/``falha`` rodam na thread da UI."""
    desfecho = _Desfecho()
    _EM_CURSO.add(desfecho)

    def _encerrar(*_args: object) -> None:
        _EM_CURSO.discard(desfecho)

    desfecho.concluido.connect(sucesso)
    desfecho.concluido.connect(_encerrar)
    desfecho.falhou.connect(falha)
    desfecho.falhou.connect(_encerrar)
    QThreadPool.globalInstance().start(_Tarefa(fn, desfecho))
