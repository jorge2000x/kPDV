import sqlite3

import pytest

from src.db import database

TABELAS = {
    "config_emitente",
    "usuarios",
    "categorias",
    "produtos",
    "adicionais",
    "mesas",
    "caixa_turnos",
    "caixa_movimentos",
    "pedidos",
    "itens_pedido",
    "pagamentos",
    "notas_fiscais",
    "fila_impressao",
    "itens_pedido_adicionais",
    "inutilizacoes",
    "parametros",
    "schema_migrations",
}


@pytest.fixture
def conn(tmp_path):
    c = database.connect(tmp_path / "pdv.db")
    database.migrate(c)
    yield c
    c.close()


def _tabelas(c):
    return {r["name"] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_migrate_cria_todas_as_tabelas(conn):
    assert _tabelas(conn) >= TABELAS


def test_migrate_e_idempotente(conn):
    assert database.migrate(conn) == []


def test_pragmas_obrigatorios(conn):
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000


def test_foreign_keys_sao_aplicadas(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO produtos (categoria_id, nome, preco_centavos, ncm, csosn_ou_cst)"
            " VALUES (999, 'X', 100, '21069090', '102')"
        )


def test_transaction_faz_rollback_em_erro(conn):
    with pytest.raises(RuntimeError), database.transaction(conn):
        conn.execute("INSERT INTO categorias (nome) VALUES ('Bebidas')")
        raise RuntimeError("falha")
    assert conn.execute("SELECT COUNT(*) FROM categorias").fetchone()[0] == 0


def test_numero_nfce_unico_por_serie_ambiente(conn):
    conn.execute("INSERT INTO mesas (numero, identificacao) VALUES (1, 'Mesa 1')")
    conn.execute("INSERT INTO pedidos (tipo) VALUES ('balcao')")
    sql = "INSERT INTO notas_fiscais (pedido_id, serie, numero, ambiente, status) VALUES (1, 1, 10, 2, 'pendente')"
    conn.execute(sql)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql)


def test_parametros_padrao(conn):
    p = {r["chave"]: r["valor"] for r in conn.execute("SELECT * FROM parametros")}
    assert p["janela_cancelamento_nfce_min"] == "30"
    assert p["taxa_servico_percentual"] == "10"


def test_backup_gera_copia_consistente(conn, tmp_path):
    conn.execute("INSERT INTO categorias (nome) VALUES ('Pratos')")
    destino = database.backup(conn, tmp_path / "bkp" / "copia.db")
    copia = sqlite3.connect(destino)
    assert copia.execute("SELECT nome FROM categorias").fetchone()[0] == "Pratos"
    copia.close()
