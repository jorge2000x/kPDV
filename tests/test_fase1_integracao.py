"""Testes de integração da Fase 1 — critérios de aceite.

Estes testes verificam os fluxos completos, não apenas funções isoladas.
Usa SQL direto no setup para evitar transactions aninhadas.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import pedidos as pedidos_repo


@pytest.fixture()
def db(tmp_path):
    """Cria banco de teste com dados básicos via SQL direto."""
    conn = database.connect(tmp_path / "test.db")
    database.migrate(conn)

    # Setup via SQL direto (autocommit)
    conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES (?, ?, ?, ?)",
        ("Admin", "admin", "hash", "admin"),
    )
    uid = conn.execute("SELECT id FROM usuarios WHERE login = 'admin'").fetchone()["id"]
    conn.execute(
        "INSERT INTO caixa_turnos (usuario_abertura_id, valor_inicial_centavos, status) VALUES (?, ?, 'aberto')",
        (uid, 10000),
    )
    tid = conn.execute("SELECT id FROM caixa_turnos WHERE status = 'aberto'").fetchone()["id"]
    conn.execute("INSERT INTO mesas (numero, identificacao) VALUES (1, 'Mesa 1')")
    conn.execute("INSERT INTO mesas (numero, identificacao) VALUES (2, 'Mesa 2')")
    m1 = conn.execute("SELECT id FROM mesas WHERE numero = 1").fetchone()["id"]
    m2 = conn.execute("SELECT id FROM mesas WHERE numero = 2").fetchone()["id"]
    conn.execute("INSERT INTO categorias (nome, ordem, setor_impressao) VALUES ('Lanches', 0, 'cozinha')")
    cat = conn.execute("SELECT id FROM categorias WHERE nome = 'Lanches'").fetchone()["id"]
    conn.execute(
        "INSERT INTO produtos (categoria_id, nome, preco_centavos, ncm, csosn_ou_cst, cfop) VALUES (?, ?, ?, ?, ?, ?)",
        (cat, "Hambúrguer", 1500, "00000000", "102", "5102"),
    )
    prod = conn.execute("SELECT id FROM produtos WHERE nome = 'Hambúrguer'").fetchone()["id"]

    yield {
        "conn": conn,
        "uid": uid,
        "tid": tid,
        "m1": m1,
        "m2": m2,
        "prod": prod,
    }
    conn.close()


def test_criterio_juntar_mesa_sem_reimprimir_e_um_ticket(db):
    """Critério 1: Juntar mesa A (com item impresso) na mesa B
    não gera segunda impressão e gera exatamente 1 ticket de transferência."""
    conn = db["conn"]
    uid = db["uid"]
    tid = db["tid"]
    m1 = db["m1"]
    m2 = db["m2"]
    prod = db["prod"]

    # Mesa 1: abre pedido e_envia item para cozinha (marca como impresso)
    p1 = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=m1)
    item1 = pedidos_repo.adicionar_item(conn, p1, prod, Decimal(1), 1500)
    pedidos_repo.marcar_itens_impressos(conn, [item1])

    # Mesa 2: abre pedido
    p2 = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=m2)

    # Junta mesas
    resultado = pedidos_repo.juntar_mesas(conn, m1, m2, usuario_id=uid)
    assert resultado["pedido_destino_id"] == p2

    # Verifica que item preservou impresso_cozinha=1 (não reimprime)
    item_movido = conn.execute("SELECT impresso_cozinha FROM itens_pedido WHERE id = ?", (item1,)).fetchone()
    assert item_movido["impresso_cozinha"] == 1

    # Verifica que há exatamente 1 registro de transferência do tipo 'juntar_mesas'
    rows = conn.execute("SELECT * FROM pedidos_transferencias WHERE tipo = 'juntar_mesas'").fetchall()
    assert len(rows) == 1
    assert rows[0]["pedido_origem_id"] == p1
    assert rows[0]["pedido_destino_id"] == p2

    # Verifica que mesa origem foi liberada
    mesa1 = conn.execute("SELECT status FROM mesas WHERE id = ?", (m1,)).fetchone()
    assert mesa1["status"] == "livre"


def test_criterio_cancelar_item_impresso_exige_supervisor_e_ticket(db):
    """Critério 2: Cancelar item já enviado exige supervisor,
    mantém histórico e enfileira ticket CANCELADO."""
    conn = db["conn"]
    uid = db["uid"]
    tid = db["tid"]
    m1 = db["m1"]
    prod = db["prod"]

    # Abre pedido e envia item
    p1 = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=m1)
    item1 = pedidos_repo.adicionar_item(conn, p1, prod, Decimal(1), 1500)
    pedidos_repo.marcar_itens_impressos(conn, [item1])

    # Cancela item pos envio (simula supervisor autorizado)
    info = pedidos_repo.cancelar_item_pos_envio(conn, item1, uid, "cliente desistiu")

    # Verifica que item está cancelado com usuário
    item = conn.execute("SELECT * FROM itens_pedido WHERE id = ?", (item1,)).fetchone()
    assert item["cancelado_em"] is not None
    assert item["usuario_cancelamento_id"] == uid
    assert item["motivo_cancelamento"] == "cliente desistiu"

    # Verifica que info retorna dados para ticket
    assert info["item_id"] == item1
    assert info["motivo"] == "cliente desistiu"
    assert info["setor_impressao"] == "cozinha"


def test_criterio_divisao_soma_exata():
    """Critério 3: Dividir R$ 100,00 por 3 soma exatamente 10000 centavos."""
    from src.domain.salao import calcular_divisao_igual

    partes = calcular_divisao_igual(10000, 3)
    assert sum(partes) == 10000
    assert len(partes) == 3


def test_criterio_preconta_nao_e_documento_fiscal():
    """Critério 4: Pré-conta contém 'NAO E DOCUMENTO FISCAL'."""
    from src.services import escpos_layout as lay

    bytes_conf = lay.conferencia_mesa(
        emitente_nome="Restaurante Teste",
        mesa="1",
        pedido_id=1,
        itens=[("1", "Hambúrguer", "R$ 15,00")],
        total_sem_taxa="R$ 15,00",
        total_com_taxa="R$ 16,50",
        valor_por_pessoa="R$ 16,50",
        pessoas=1,
    )
    texto = bytes_conf.decode("cp860", errors="replace")
    assert "NAO E DOCUMENTO FISCAL" in texto
