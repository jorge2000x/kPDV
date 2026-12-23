"""Restauração em duas fases: preparar com o app aberto, aplicar antes de abrir o banco."""

import sqlite3

import pytest

from src.db import database
from src.domain.erros import RegraDeNegocioError
from src.services import restauracao


def _banco(caminho, valor):
    c = sqlite3.connect(caminho)
    c.execute("CREATE TABLE t (v TEXT)")
    c.execute("INSERT INTO t VALUES (?)", (valor,))
    c.commit()
    c.close()


def _valor(caminho):
    c = sqlite3.connect(caminho)
    try:
        return c.execute("SELECT v FROM t").fetchone()[0]
    finally:
        c.close()


def test_preparar_nao_toca_o_banco_vivo(tmp_path):
    _banco(tmp_path / "pdv.db", "atual")
    _banco(tmp_path / "backup.db", "antigo")
    restauracao.preparar(tmp_path / "backup.db", tmp_path)
    assert _valor(tmp_path / "pdv.db") == "atual"
    assert (tmp_path / restauracao.PENDENTE).exists()


def test_aplicar_pendente_troca_banco_e_remove_wal_orfao(tmp_path):
    _banco(tmp_path / "pdv.db", "atual")
    (tmp_path / "pdv.db-wal").write_bytes(b"wal-do-banco-antigo")
    (tmp_path / "pdv.db-shm").write_bytes(b"shm")
    _banco(tmp_path / "backup.db", "antigo")
    restauracao.preparar(tmp_path / "backup.db", tmp_path)

    msg = restauracao.aplicar_pendente(tmp_path)

    assert msg is not None
    assert _valor(tmp_path / "pdv.db") == "antigo"
    assert not (tmp_path / "pdv.db-wal").exists()
    assert not (tmp_path / "pdv.db-shm").exists()
    assert not (tmp_path / restauracao.PENDENTE).exists()
    # e o banco restaurado abre normalmente com as migrações
    c = database.connect(tmp_path / "pdv.db")
    c.close()


def test_sem_pendencia_nao_faz_nada(tmp_path):
    _banco(tmp_path / "pdv.db", "atual")
    assert restauracao.aplicar_pendente(tmp_path) is None
    assert _valor(tmp_path / "pdv.db") == "atual"


def test_backup_invalido_nao_prepara(tmp_path):
    (tmp_path / "lixo.db").write_bytes(b"isto nao e sqlite" * 50)
    with pytest.raises(RegraDeNegocioError):
        restauracao.preparar(tmp_path / "lixo.db", tmp_path)
    assert not (tmp_path / restauracao.PENDENTE).exists()


def test_snapshot_pre_restauracao_copia_o_conteudo(tmp_path):
    _banco(tmp_path / "pdv.db", "atual")
    conn = sqlite3.connect(tmp_path / "pdv.db")
    try:
        destino = restauracao.snapshot_pre_restauracao(conn, tmp_path)
    finally:
        conn.close()
    assert _valor(destino) == "atual"
