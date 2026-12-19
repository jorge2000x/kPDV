"""Repository base com escrita serializada (fase M0, S-2, AD-3).

Implementa o padrão de escrita serializada via fila FIFO:
um worker único processa transações de escrita sequencialmente,
eliminando erros SQLITE_BUSY por construção.

Leituras podem ser paralelas (WAL permite).
"""

from __future__ import annotations

import queue
import sqlite3
import threading
from collections.abc import Callable
from typing import Any, TypeVar

from src.db.database import transaction

T = TypeVar("T")


class WriterWorker(threading.Thread):
    """Worker único que executa transações de escrita sequencialmente."""

    def __init__(self, conn_factory: Callable[[], sqlite3.Connection]):
        super().__init__(daemon=True)
        self._conn_factory = conn_factory
        self._queue: queue.Queue[tuple[Callable, tuple, dict, queue.Queue]] = queue.Queue()
        self._running = True
        self.start()

    def run(self):
        conn = self._conn_factory()
        while self._running:
            try:
                fn, args, kwargs, result_queue = self._queue.get(timeout=1.0)
            except queue.Empty:
                continue
            try:
                with transaction(conn):
                    result = fn(conn, *args, **kwargs)
                result_queue.put((True, result))
            except Exception as e:  # noqa: BLE001 — worker captura qualquer erro
                result_queue.put((False, e))
            finally:
                self._queue.task_done()

    def submit(self, fn: Callable, *args, **kwargs) -> Any:
        """Enfileira uma escrita e aguarda o resultado."""
        result_queue: queue.Queue = queue.Queue(maxsize=1)
        self._queue.put((fn, args, kwargs, result_queue))
        ok, result = result_queue.get()
        if ok:
            return result
        raise result

    def stop(self):
        self._running = False
        self.join(timeout=2.0)


class Repository:
    """Repository base com escrita serializada via writer worker.

    Uso:
        repo = Repository(lambda: database.connect(db_path))
        id = repo.write(lambda conn: conn.execute("INSERT ...").lastrowid)
        rows = repo.read("SELECT * FROM tabela")
    """

    _instancias: set[Repository] = set()
    _instancias_lock = threading.Lock()

    def __init__(self, conn_factory: Callable[[], sqlite3.Connection]):
        self._conn_factory = conn_factory
        # Writer por instância: nada de estado global preso ao primeiro factory.
        self._writer = WriterWorker(conn_factory)
        with Repository._instancias_lock:
            Repository._instancias.add(self)

    def write(self, fn: Callable[..., T], *args, **kwargs) -> T:
        """Enfileira uma escrita em transação única, FIFO. Retorna o resultado."""
        return self._writer.submit(fn, *args, **kwargs)

    def read(self, sql: str, params: tuple | list = ()) -> list[sqlite3.Row]:
        """Executa uma consulta de leitura (conexão livre, WAL permite paralela)."""
        conn = self._conn_factory()
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()

    def read_one(self, sql: str, params: tuple | list = ()) -> sqlite3.Row | None:
        """Executa uma consulta de leitura e retorna a primeira linha."""
        rows = self.read(sql, params)
        return rows[0] if rows else None

    @classmethod
    def shutdown(cls):
        """Encerra todos os writer workers (chamado no shutdown do app)."""
        with cls._instancias_lock:
            instancias = list(cls._instancias)
            cls._instancias.clear()
        for repo in instancias:
            repo._writer.stop()
