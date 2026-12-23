"""Total por item (documentos fiscais) bate com o subtotal do pedido, inclusive com adicional grátis."""

from decimal import Decimal

import pytest

from src.db import database, seed
from src.db.repos import caixa as caixa_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "totais.db")
    database.migrate(c)
    yield c
    c.close()


def _turno(conn):
    uid = usuarios_repo.criar(conn, "Operador", "operador", "senha-operador", "caixa")
    return caixa_repo.abrir_turno(conn, uid, 0)


def test_total_por_item_soma_igual_ao_subtotal_com_adicional_gratis(conn):
    seed.seed_cardapio_demo(conn)
    turno_id = _turno(conn)
    refri = next(p for p in produtos_repo.listar_produtos(conn) if "Refrigerante" in p.nome)
    grupo = produtos_repo.criar_grupo_modificador(conn, "Promo", 0, 9, 1)  # 1 grátis (o mais barato)
    advs = []
    for nome, preco in (("Promo barata", 300), ("Promo cara", 400)):
        adv = produtos_repo.criar_adicional(conn, nome, preco)
        produtos_repo.atribuir_adicional_grupo(conn, adv, grupo)
        advs.append({"adicional_id": adv, "nome": nome, "preco_centavos": preco})
    produtos_repo.vincular_grupo_produto(conn, refri.id, grupo)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno_id)
    item_id = pedidos_repo.adicionar_item(conn, pid, refri.id, Decimal(2), refri.preco_centavos, adicionais=advs)
    pedidos_repo.recalcular(conn, pid)

    totais = pedidos_repo.total_por_item(conn, pid)
    pedido = pedidos_repo.obter_pedido(conn, pid)
    assert set(totais) == {item_id}
    assert sum(totais.values()) == pedido.subtotal_centavos
    # 2 unidades: (preço + adicional grátis 300 zerado + adicional cobrado 400) x 2
    assert totais[item_id] == (refri.preco_centavos + 400) * 2
