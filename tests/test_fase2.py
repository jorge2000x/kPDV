"""Testes dos critérios de aceite da Fase 2 — Caixa Cego, X/Z, Relatórios, Restauração."""

from __future__ import annotations

import csv

import pytest

from src.db import database
from src.db.repos import relatorios_repo


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


# ---------- Critério 1: Caixa cego oculta valores para papel caixa ----------

def test_caixa_cego_parametro_default(conn):
    """Parâmetro caixa_cego_ativo deve existir e ser '1' por padrão."""
    row = conn.execute(
        "SELECT valor FROM parametros WHERE chave = 'caixa_cego_ativo'"
    ).fetchone()
    assert row is not None
    assert row["valor"] == "1"


def test_caixa_cego_alerta_diferenca_parametro(conn):
    """Parâmetro alerta_diferenca_caixa_centavos deve existir."""
    row = conn.execute(
        "SELECT valor FROM parametros WHERE chave = 'alerta_diferenca_caixa_centavos'"
    ).fetchone()
    assert row is not None
    assert row["valor"] == "500"


# ---------- Critério 2: Tabela caixa_fechamento_formas ----------

def test_caixa_fechamento_formas_cria(conn):
    """Tabela caixa_fechamento_formas deve existir e aceitar registros."""
    conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('A', 'a', 'h', 'admin')"
    )
    uid = conn.execute("SELECT id FROM usuarios").fetchone()["id"]
    conn.execute(
        "INSERT INTO caixa_turnos (usuario_abertura_id, valor_inicial_centavos, status) VALUES (?, 10000, 'aberto')",
        (uid,),
    )
    tid = conn.execute("SELECT id FROM caixa_turnos").fetchone()["id"]
    conn.execute(
        """INSERT INTO caixa_fechamento_formas
           (turno_id, forma, esperado_centavos, informado_centavos, diferenca_centavos)
           VALUES (?, 'dinheiro', 10000, 9500, -500)""",
        (tid,),
    )
    row = conn.execute(
        "SELECT * FROM caixa_fechamento_formas WHERE turno_id = ? AND forma = 'dinheiro'",
        (tid,),
    ).fetchone()
    assert row is not None
    assert row["diferenca_centavos"] == -500


# ---------- Critério 3: Tabela despesas_caixa ----------

def test_despesas_caixa_cria(conn):
    """Tabela despesas_caixa deve existir e aceitar registros."""
    conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('A', 'a', 'h', 'admin')"
    )
    uid = conn.execute("SELECT id FROM usuarios").fetchone()["id"]
    conn.execute(
        """INSERT INTO despesas_caixa
           (categoria, descricao, valor_centavos, usuario_id)
           VALUES ('fornecedor', 'Compra de gelo', 5000, ?)""",
        (uid,),
    )
    row = conn.execute("SELECT * FROM despesas_caixa").fetchone()
    assert row is not None
    assert row["categoria"] == "fornecedor"
    assert row["valor_centavos"] == 5000


# ---------- Critério 4: Exportação CSV com BOM e ; ----------

def test_exportacao_csv_bom_e_separador(conn, tmp_path):
    """CSV exportado deve ter BOM UTF-8 e separador ;."""
    # Insere dados de teste
    conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('A', 'a', 'h', 'admin')"
    )
    uid = conn.execute("SELECT id FROM usuarios").fetchone()["id"]
    conn.execute(
        "INSERT INTO caixa_turnos (usuario_abertura_id, valor_inicial_centavos, status) VALUES (?, 10000, 'fechado')",
        (uid,),
    )
    tid = conn.execute("SELECT id FROM caixa_turnos").fetchone()["id"]
    conn.execute(
        "INSERT INTO mesas (numero, identificacao) VALUES (1, 'M1')"
    )
    mid = conn.execute("SELECT id FROM mesas").fetchone()["id"]
    conn.execute(
        "INSERT INTO pedidos (tipo, mesa_id, turno_id, status, total_centavos, fechado_em) VALUES ('salao', ?, ?, 'fechado', 5000, datetime('now'))",
        (mid, tid),
    )

    caminho = tmp_path / "test.csv"
    relatorios_repo.exportar_csv_faturamento(conn, str(caminho))

    # Verifica BOM
    with open(caminho, "rb") as f:
        content = f.read()
    assert content.startswith(b"\xef\xbb\xbf"), "CSV deve ter BOM UTF-8"

    # Verifica separador ;
    with open(caminho, "r", encoding="utf-8-sig") as f:
        reader = csv.reader(f, delimiter=";")
        rows = list(reader)
    assert len(rows) >= 2  # header + pelo menos 1 dado
    assert rows[0] == ["mes", "total_centavos", "num_pedidos", "ticket_medio_centavos"]


# ---------- Critério 5: Restauração de backup ----------

def test_restauracao_backup_integridade(conn, tmp_path):
    """Backup corrompido deve ser recusado."""
    from src.services import backup_service

    # Cria arquivo corrompido
    corrupted = tmp_path / "corrupted.db"
    corrupted.write_bytes(b"not a valid sqlite database")
    assert not backup_service.verificar_integridade(corrupted)

    # Cria backup válido
    valid = tmp_path / "valid.db"
    database.migrate(database.connect(valid))
    assert backup_service.verificar_integridade(valid)
