"""Filtros de período e modelo da listagem de notas (repositório)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import notas
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "filtros.db")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture()
def pedido(conn):
    uid = usuarios_repo.criar(conn, "Operador", "op", "senha123", "caixa")
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    cid = produtos_repo.criar_categoria(conn, "Lanches")
    pid = produtos_repo.criar_produto(conn, cid, "X-Burguer", 1990, "16810100", "102")
    pedido_id = pedidos_repo.abrir_pedido(conn, "balcao", tid)
    pedidos_repo.adicionar_item(conn, pedido_id, pid, Decimal(1), 1990)
    pedidos_repo.recalcular(conn, pedido_id)
    return pedido_id


def _nota(conn, pedido_id, numero, modelo, emitida_em):
    nid = notas.criar_pendente(conn, pedido_id, serie=1, numero=numero, ambiente=2)
    conn.execute(
        "UPDATE notas_fiscais SET modelo = ?, emitida_em = ? WHERE id = ?",
        (modelo, emitida_em, nid),
    )
    return nid


def test_sem_filtro_lista_todas(conn, pedido):
    a = _nota(conn, pedido, 1, 65, "2026-12-18 09:00:00")
    b = _nota(conn, pedido, 2, 55, "2026-11-01 10:00:00")
    ids = {n.id for n in notas.listar_notas(conn)}
    assert ids == {a, b}


def test_filtra_por_modelo(conn, pedido):
    _nota(conn, pedido, 1, 65, "2026-12-18 09:00:00")
    b = _nota(conn, pedido, 2, 55, "2026-11-01 10:00:00")
    assert [n.id for n in notas.listar_notas(conn, modelo=55)] == [b]


def test_filtra_por_periodo_com_fim_exclusivo(conn, pedido):
    a = _nota(conn, pedido, 1, 65, "2026-12-20 23:59:59")
    _nota(conn, pedido, 2, 65, "2026-12-21 00:00:00")  # dia seguinte: fora
    _nota(conn, pedido, 3, 65, "2026-12-13 23:59:59")  # antes do início: fora
    ids = [n.id for n in notas.listar_notas(conn, periodo=("2026-12-14", "2026-12-21"))]
    assert ids == [a]


def test_modelo_e_periodo_combinam(conn, pedido):
    _nota(conn, pedido, 1, 65, "2026-12-18 09:00:00")
    b = _nota(conn, pedido, 2, 55, "2026-12-18 10:00:00")
    _nota(conn, pedido, 3, 55, "2026-11-01 10:00:00")
    ids = [n.id for n in notas.listar_notas(conn, modelo=55, periodo=("2026-12-01", "2027-01-01"))]
    assert ids == [b]


def test_filtro_e_aplicado_antes_do_limite(conn, pedido):
    # Regressão: com LIMIT, um filtro feito depois podia esconder a nota.
    b = _nota(conn, pedido, 1, 55, "2026-10-01 10:00:00")
    for numero in range(2, 6):
        _nota(conn, pedido, numero, 65, "2026-12-18 09:00:00")
    ids = [n.id for n in notas.listar_notas(conn, modelo=55, limite=1)]
    assert ids == [b]
