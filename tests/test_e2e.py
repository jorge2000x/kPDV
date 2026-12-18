"""Teste de integração de ponta a ponta — fluxo completo de venda. Plano 15."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import notas as notas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.domain.totais import ItemCalc


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "e2e.db")
    database.migrate(c)
    yield c
    c.close()


def test_fluxo_completo_venda(conn):
    """E2E: criar usuário → abrir turno → abrir mesa → adicionar itens
    → recalcular → fechar com pagamento → criar nota pendente → autorizar."""
    # 1. Setup
    uid = usuarios_repo.criar(conn, "Operador", "op", "senha123", "caixa")
    assert uid > 0

    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    assert caixa_repo.turno_aberto(conn).id == tid

    mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
    cid = produtos_repo.criar_categoria(conn, "Lanches", setor_impressao="cozinha")
    pid1 = produtos_repo.criar_produto(conn, cid, "X-Burguer", 1990, "16810100", "102")
    pid2 = produtos_repo.criar_produto(conn, cid, "Refrigerante", 500, "22029000", "102")

    # 2. Abrir pedido na mesa
    pedido_id = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mid)
    mesa = mesas_repo.obter_mesa(conn, mid)
    assert mesa.status == "ocupada"

    # 3. Adicionar itens
    pedidos_repo.adicionar_item(conn, pedido_id, pid1, Decimal("2"), 1990)
    pedidos_repo.adicionar_item(conn, pedido_id, pid2, Decimal("1"), 500)

    # 4. Recalcular com desconto e taxa
    totais = pedidos_repo.recalcular(
        conn, pedido_id, desconto_total=200, taxa_servico_pct=10
    )
    # subtotal = 2*1990 + 500 = 4480; desconto 200 → base 4280; taxa 10% = 428; total = 4708
    assert totais.subtotal == 4480
    assert totais.desconto == 200
    assert totais.taxa_servico == 428
    assert totais.total == 4708

    # 5. Fechar com pagamento dividido
    resultado = pedidos_repo.fechar_pedido(
        conn, pedido_id,
        [
            pgto.Pagamento("pix", 3000),
            pgto.Pagamento("dinheiro", 1708),
        ],
    )
    assert resultado.quitado
    assert resultado.restante == 0

    pedido = pedidos_repo.obter_pedido(conn, pedido_id)
    assert pedido.status == "fechado"
    mesa = mesas_repo.obter_mesa(conn, mid)
    assert mesa.status == "livre"

    # 6. Criar nota fiscal pendente
    nota_id = notas_repo.criar_pendente(conn, pedido_id, serie=1, numero=1, ambiente=2)
    nota = notas_repo.obter_nota(conn, nota_id)
    assert nota.status == "pendente"

    # 7. Autorizar nota
    notas_repo.atualizar_autorizada(
        conn, nota_id,
        chave_acesso="12345678901234567890123456789012345678901234",
        protocolo="123456789012345",
        url_qrcode="https://sefaz.pb.gov.br/qrcode",
        caminho_xml="/tmp/nfe.xml",
    )
    nota = notas_repo.obter_nota(conn, nota_id)
    assert nota.status == "autorizada"
    assert nota.codigo_status_sefaz == "100"

    # 8. Verificar resumo do caixa
    resumo = caixa_repo.resumir_turno(conn, tid)
    assert resumo.vendas_pix == 3000
    assert resumo.vendas_dinheiro_bruto == 1708
    assert resumo.notas_emitidas == 1

    # 9. Fechar turno
    resultado_fechamento = caixa_repo.fechar_turno(
        conn, tid, uid, valor_contado_centavos=resumo.dinheiro_esperado
    )
    assert resultado_fechamento["diferenca"] == 0
    turno = caixa_repo.obter_turno(conn, tid)
    assert turno.status == "fechado"
