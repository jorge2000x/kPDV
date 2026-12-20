"""Integridade do schema: todas as migrações aplicam em banco vazio, sem FK quebrada."""

from pathlib import Path

from src.db import database

MIGRACOES = Path(__file__).resolve().parent.parent / "src" / "db" / "migrations"


def _versoes_em_disco() -> list[int]:
    return sorted(int(p.name.split("_", 1)[0]) for p in MIGRACOES.glob("*.sql"))


def test_migracoes_sem_lacunas_de_numeracao():
    versoes = _versoes_em_disco()
    assert versoes, "nenhuma migração encontrada"
    assert versoes == list(range(versoes[0], versoes[-1] + 1)), f"lacuna na numeração: {versoes}"


def test_todas_as_migracoes_aplicam_em_banco_vazio(tmp_path):
    conn = database.connect(tmp_path / "vazio.db")
    try:
        aplicadas = database.migrate(conn)
        assert aplicadas == _versoes_em_disco()
    finally:
        conn.close()


def test_schema_integro_e_sem_fk_quebrada(tmp_path):
    conn = database.connect(tmp_path / "integro.db")
    try:
        database.migrate(conn)
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
