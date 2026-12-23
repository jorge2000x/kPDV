"""Teste E2E: fluxo completo de um usuário usando o PDV do login ao fechamento de turno.

Simula um operador de caixa real:
1. Login
2. Abre o caixa (fundo de troco)
3. Abre uma mesa
4. Adiciona produtos
5. Envia para cozinha
6. Aplica desconto
7. Vai para fechamento
8. Adiciona pagamentos divididos
9. Fecha e emite NFC-e
10. Verifica resumo do caixa
11. Fecha o turno
"""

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


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


def test_fluxo_completo_usuario_operador(conn):
    """E2E completo: login → caixa → mesa → venda → NFC-e → fechamento."""
    # ─── 1. LOGIN ───
    uid = usuarios_repo.criar(conn, "João Operador", "joao", "senha123", "caixa")
    user = usuarios_repo.autenticar(conn, "joao", "senha123")
    assert user is not None
    assert user.id == uid
    assert user.papel == "caixa"

    # Login com senha errada falha
    assert usuarios_repo.autenticar(conn, "joao", "senha_errada") is None

    # ─── 2. ABRE O CAIXA (fundo de troco R$ 100,00) ───
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    turno = caixa_repo.turno_aberto(conn)
    assert turno is not None
    assert turno.id == tid
    assert turno.valor_inicial_centavos == 10000

    # ─── 3. CONFIGURA CAD Astros ───
    cat_lanches = produtos_repo.criar_categoria(conn, "Lanches", setor_impressao="cozinha")
    cat_bebidas = produtos_repo.criar_categoria(conn, "Bebidas", setor_impressao="bar")

    prod_xburg = produtos_repo.criar_produto(
        conn,
        cat_lanches,
        "X-Burguer",
        1990,
        "16810100",
        "102",
        codigo_interno="XB01",
        codigo_barras="7891234567890",
    )
    prod_xsalada = produtos_repo.criar_produto(
        conn,
        cat_lanches,
        "X-Salada",
        2490,
        "16810100",
        "102",
        codigo_interno="XS01",
    )
    prod_refrig = produtos_repo.criar_produto(
        conn,
        cat_bebidas,
        "Refrigerante Lata",
        500,
        "22029000",
        "102",
        codigo_interno="RF01",
        codigo_barras="7891234567891",
    )
    prod_agua = produtos_repo.criar_produto(
        conn,
        cat_bebidas,
        "Água Mineral",
        200,
        "22029000",
        "102",
        codigo_interno="AG01",
    )

    # Cria mesas
    mesa1 = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
    mesas_repo.criar_mesa(conn, 2, "Mesa 2")
    mesas_repo.criar_mesa(conn, 3, "Mesa 3")

    # ─── 4. ABRIR MESA 1 ───
    pedido_id = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mesa1)
    assert mesas_repo.obter_mesa(conn, mesa1).status == "ocupada"

    # ─── 5. ADICIONAR PRODUTOS ───
    # 2x X-Burguer
    pedidos_repo.adicionar_item(conn, pedido_id, prod_xburg, Decimal(2), 1990)
    # 1x X-Salada
    pedidos_repo.adicionar_item(conn, pedido_id, prod_xsalada, Decimal(1), 2490)
    # 2x Refrigerante
    pedidos_repo.adicionar_item(conn, pedido_id, prod_refrig, Decimal(2), 500)
    # 1x Água
    pedidos_repo.adicionar_item(conn, pedido_id, prod_agua, Decimal(1), 200)

    # ─── 6. ENVIAR PARA COZINHA ───
    grupos = pedidos_repo.listar_itens_nao_impressos(conn, pedido_id)
    # Deve haver itens nas categorias cozinha e bar
    setores = {g["setor"] for g in grupos}
    assert "cozinha" in setores
    assert "bar" in setores

    # Marca como impressos
    todos_ids = [it["item_id"] for g in grupos for it in g["itens"]]
    pedidos_repo.marcar_itens_impressos(conn, todos_ids)

    # ─── 7. RECALCULAR COM DESCONTO E TAXA ───
    # subtotal: 2*1990 + 2490 + 2*500 + 200 = 3980 + 2490 + 1000 + 200 = 7670
    # desconto 10% = 767
    # base = 7670 - 767 = 6903
    # taxa 10% = 690
    # total = 6903 + 690 = 7593
    totais = pedidos_repo.recalcular(
        conn,
        pedido_id,
        desconto_total=767,
        taxa_servico_pct=10,
    )
    assert totais.subtotal == 7670
    assert totais.desconto == 767
    assert totais.taxa_servico == 690
    assert totais.total == 7593

    # ─── 8. DEFINIR CPF DO CLIENTE ───
    pedidos_repo.definir_cliente_doc(conn, pedido_id, "52998224725")

    # ─── 9. IR PARA FECHAMENTO COM PAGAMENTOS DIVIDIDOS ───
    # Pix R$ 30,00 (3000) + Crédito R$ 20,00 (2000) + Dinheiro R$ 30,93 (3093)
    # Total pago: 3000 + 2000 + 3093 = 8093
    # Total devido: 7593
    # Troco: 8093 - 7593 = 500 (R$ 5,00)
    resultado = pedidos_repo.fechar_pedido(
        conn,
        pedido_id,
        [
            pgto.Pagamento("pix", 3000),
            pgto.Pagamento("credito", 2000, bandeira="mastercard", autorizacao="AUTH123"),
            pgto.Pagamento("dinheiro", 3093),
        ],
    )
    assert resultado.quitado
    assert resultado.restante == 0
    assert resultado.troco == 500

    # Verifica estados pós-fechamento
    pedido = pedidos_repo.obter_pedido(conn, pedido_id)
    assert pedido.status == "fechado"
    assert mesas_repo.obter_mesa(conn, mesa1).status == "livre"

    # Verifica troco gravado na última parcela em dinheiro
    rows = conn.execute(
        "SELECT forma, valor_centavos, troco_centavos FROM pagamentos WHERE pedido_id = ? ORDER BY id",
        (pedido_id,),
    ).fetchall()
    assert len(rows) == 3
    assert rows[0]["forma"] == "pix"
    assert rows[0]["troco_centavos"] == 0
    assert rows[1]["forma"] == "credito"
    assert rows[1]["troco_centavos"] == 0
    assert rows[2]["forma"] == "dinheiro"
    assert rows[2]["troco_centavos"] == 500

    # ─── 10. EMITIR NFC-E ───
    nota_id = notas_repo.criar_pendente(conn, pedido_id, serie=1, numero=1, ambiente=2)
    nota = notas_repo.obter_nota(conn, nota_id)
    assert nota.status == "pendente"

    # Simula autorização SEFAZ
    notas_repo.atualizar_autorizada(
        conn,
        nota_id,
        chave_acesso="41240112345678000190650010000000011234567890",
        protocolo="141240001234567",
        url_qrcode="https://sefaz.pb.gov.br/consultar?nfe",
        caminho_xml="/tmp/nfe-1-1.xml",
    )
    nota = notas_repo.obter_nota(conn, nota_id)
    assert nota.status == "autorizada"
    assert nota.autorizada_em is not None
    assert nota.chave_acesso == "41240112345678000190650010000000011234567890"

    # ─── 11. VERIFICAR RESUMO DO CAIXA ───
    resumo = caixa_repo.resumir_turno(conn, tid)
    assert resumo.valor_inicial == 10000
    assert resumo.vendas_pix == 3000
    assert resumo.vendas_cartao == 2000
    assert resumo.vendas_dinheiro_bruto == 3093
    assert resumo.troco_dado == 500
    assert resumo.vendas_dinheiro_liquido == 2593  # 3093 - 500
    assert resumo.notas_emitidas == 1
    assert resumo.descontos == 767
    assert resumo.acrescimo_centavos == 690

    # dinheiro_esperado = 10000 + 2593 = 12593
    assert resumo.dinheiro_esperado == 12593

    # ─── 12. SANGria de R$ 20,00 ───
    caixa_repo.registrar_movimento(conn, tid, "sangria", 2000, "Troco para outro caixa")

    resumo2 = caixa_repo.resumir_turno(conn, tid)
    assert resumo2.sangrias == 2000
    # dinheiro_esperado = 10000 + 2593 - 2000 = 10593
    assert resumo2.dinheiro_esperado == 10593

    # ─── 13. FECHAR TURNO ───
    # Operador conta R$ 105,93 em dinheiro
    resultado_fech = caixa_repo.fechar_turno(
        conn,
        tid,
        uid,
        valor_contado_centavos=10593,
        observacao="Fechamento sem divergências",
    )
    assert resultado_fech["diferenca"] == 0

    turno_final = caixa_repo.obter_turno(conn, tid)
    assert turno_final.status == "fechado"
    assert turno_final.valor_fechamento_informado_centavos == 10593
    assert turno_final.usuario_fechamento_id == uid

    # ─── 14. VERIFICA HISTÓRICO ───
    turnos_fechados = caixa_repo.listar_turnos_fechados(conn)
    assert len(turnos_fechados) == 1
    assert turnos_fechados[0]["id"] == tid
    assert turnos_fechados[0]["diferenca_centavos"] == 0
    assert turnos_fechados[0]["operador"] == "João Operador"

    # ─── 15. VERIFICA NOTAS ───
    notas = notas_repo.listar_notas(conn)
    assert len(notas) == 1
    assert notas[0].status == "autorizada"
    assert notas[0].numero == 1
    assert notas[0].serie == 1
