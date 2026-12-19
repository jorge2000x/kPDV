"""Teste de migração com dados (fase 3, passo 8).

Cria um banco na versão 001, povoa com dados, sobe até a última migração
e confere que nada se perde.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.db import database

MIGRATIONS_DIR = Path(__file__).parent.parent / "src" / "db" / "migrations"


def _aplicar_migracao_ate(conn: sqlite3.Connection, versao_alvo: int):
    """Aplica migrações até uma versão específica."""
    conn.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        " versao INTEGER PRIMARY KEY,"
        " nome TEXT NOT NULL,"
        " aplicada_em TEXT NOT NULL DEFAULT (datetime('now', 'localtime')))"
    )
    for arq in sorted(MIGRATIONS_DIR.glob("*.sql")):
        versao = int(arq.name.split("_")[0])
        if versao > versao_alvo:
            continue
        ja = conn.execute(
            "SELECT 1 FROM schema_migrations WHERE versao = ?", (versao,)
        ).fetchone()
        if ja:
            continue
        sql = arq.read_text(encoding="utf-8")
        conn.executescript(sql)
        conn.execute(
            "INSERT INTO schema_migrations (versao, nome) VALUES (?, ?)",
            (versao, arq.stem),
        )


class TestMigracaoComDados:
    def test_migracao_001_a_ultima_preserva_dados(self, tmp_path):
        """Dados criados na versão 001 sobrevivem a todas as migrações."""
        db_path = tmp_path / "migracao.db"
        conn = database.connect(db_path)

        # Aplica apenas a migration 001
        _aplicar_migracao_ate(conn, 1)

        # Popula dados na versão 001
        uid = conn.execute(
            "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('Test', 'test', 'hash', 'admin')"
        ).lastrowid
        tid = conn.execute(
            "INSERT INTO caixa_turnos (usuario_abertura_id, valor_inicial_centavos) VALUES (?, 10000)",
            (uid,),
        ).lastrowid
        cat = conn.execute(
            "INSERT INTO categorias (nome, setor_impressao) VALUES ('Test', 'cozinha')"
        ).lastrowid
        prod = conn.execute(
            """INSERT INTO produtos (categoria_id, nome, preco_centavos, ncm, csosn_ou_cst)
               VALUES (?, 'Produto', 1000, '12345678', '102')""",
            (cat,),
        ).lastrowid
        mid = conn.execute(
            "INSERT INTO mesas (numero, identificacao) VALUES (1, 'Mesa 1')"
        ).lastrowid
        pid = conn.execute(
            "INSERT INTO pedidos (tipo, mesa_id, turno_id) VALUES ('salao', ?, ?)",
            (mid, tid),
        ).lastrowid
        conn.execute(
            """INSERT INTO itens_pedido (pedido_id, produto_id, quantidade, preco_unitario_centavos)
               VALUES (?, ?, 1, 1000)""",
            (pid, prod),
        )
        conn.commit()

        # Aplica todas as migrações restantes
        database.migrate(conn)

        # Verifica que os dados sobrevivem
        user = conn.execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()
        assert user is not None
        assert user["nome"] == "Test"

        turno = conn.execute("SELECT * FROM caixa_turnos WHERE id = ?", (tid,)).fetchone()
        assert turno is not None
        assert turno["valor_inicial_centavos"] == 10000

        produto = conn.execute("SELECT * FROM produtos WHERE id = ?", (prod,)).fetchone()
        assert produto is not None
        assert produto["nome"] == "Produto"
        assert produto["preco_centavos"] == 1000

        pedido = conn.execute("SELECT * FROM pedidos WHERE id = ?", (pid,)).fetchone()
        assert pedido is not None
        assert pedido["tipo"] == "salao"

        item = conn.execute("SELECT * FROM itens_pedido WHERE pedido_id = ?", (pid,)).fetchone()
        assert item is not None
        assert item["quantidade"] == 1.0

        # Verifica que as migrações foram registradas
        versoes = [r["versao"] for r in conn.execute("SELECT versao FROM schema_migrations ORDER BY versao")]
        assert len(versoes) >= 13  # 001 a 013
        assert versoes == sorted(versoes)

        conn.close()

    def test_migracao_idempotente(self, tmp_path):
        """Executar migrate() duas vezes não duplica nada."""
        db_path = tmp_path / "idempotente.db"
        conn = database.connect(db_path)
        database.migrate(conn)
        versoes1 = conn.execute("SELECT COUNT(*) AS c FROM schema_migrations").fetchone()["c"]
        database.migrate(conn)  # segunda vez
        versoes2 = conn.execute("SELECT COUNT(*) AS c FROM schema_migrations").fetchone()["c"]
        assert versoes1 == versoes2
        conn.close()
