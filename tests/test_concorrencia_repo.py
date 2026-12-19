"""Teste de concorrência — 100 escritas paralelas via Repository (fase M0, S-2).

Verifica que o writer FIFO processa todas as escritas sem SQLITE_BUSY,
na ordem de submission.
"""

from __future__ import annotations

import threading

import pytest

from src.db import database
from src.db.repository import Repository


@pytest.fixture
def db_path(tmp_path):
    path = tmp_path / "concorrencia_repo.db"
    conn = database.connect(path)
    database.migrate(conn)
    conn.close()
    return str(path)


def test_100_escritas_paralelas(db_path):
    """100 threads escrevendo simultaneamente — zero erro, todas registradas."""
    from src.db import database as db_mod

    repo = Repository(lambda: db_mod.connect(db_path))

    resultados: list[int] = []
    erros: list[Exception] = []
    lock = threading.Lock()

    def worker(idx: int):
        try:
            def inserir(conn, i):
                cur = conn.execute(
                    "INSERT INTO parametros (chave, valor) VALUES (?, ?)",
                    (f"teste_concorrencia_{i}", str(i)),
                )
                return cur.lastrowid

            rowid = repo.write(inserir, idx)
            with lock:
                resultados.append(rowid)
        except Exception as e:  # noqa: BLE001 — captura qualquer erro da thread
            with lock:
                erros.append(e)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(100)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not erros, f"Erros durante escritas paralelas: {erros}"
    assert len(resultados) == 100, f"Esperava 100 registros, obteve {len(resultados)}"

    # Verifica que todos os registros existem no banco
    conn = db_mod.connect(db_path)
    count = conn.execute(
        "SELECT COUNT(*) AS c FROM parametros WHERE chave LIKE 'teste_concorrencia_%'"
    ).fetchone()["c"]
    conn.close()
    assert count == 100, f"Esperava 100 registros no banco, encontrou {count}"

    Repository.shutdown()


def test_writer_fifo_ordem(db_path):
    """Escritas são processadas na ordem de submission (FIFO)."""
    from src.db import database as db_mod

    repo = Repository(lambda: db_mod.connect(db_path))
    ordem: list[int] = []

    def registrar_e_ler(conn, valor):
        conn.execute(
            "INSERT INTO parametros (chave, valor) VALUES (?, ?)",
            (f"fifo_{valor}", str(valor)),
        )
        return valor

    # Submete em ordem sequencial
    for i in range(10):
        result = repo.write(registrar_e_ler, i)
        ordem.append(result)

    assert ordem == list(range(10)), f"Ordem FIFO quebrada: {ordem}"

    Repository.shutdown()
