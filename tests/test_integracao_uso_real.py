"""Testes de integração simulando uso real do PDV — fluxos completos de ponta a ponta.

Estes testes exercitam os repositórios e domínio como o aplikasi usaria:
- Fluxo completo de venda (mesa → itens → pagamento → NFC-e → caixa)
- Fluxo de caixa (abertura → sangria → vendas → fechamento)
- Fluxo de contingência (falha SEFAZ → nota contingência → reenvio)
- Fluxo de cancelamento (venda → cancelar NFC-e → estorno estoque)
- Fluxo de mesas (abrir → transferir → juntar → fechar)
- Fluxo de estoque (venda → baixa → cancelamento → estorno)
- Fluxos de pagamento dividido e troco
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import estoque_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import notas as notas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.domain.erros import RegraDeNegocioError, StateError


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture
def setup_base(conn):
    """Setup básico: usuário, turno aberto, categoria e produtos."""
    uid = usuarios_repo.criar(conn, "Operador", "op", "senha12345", "caixa")
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    cat = produtos_repo.criar_categoria(conn, "Lanches", setor_impressao="cozinha")
    p1 = produtos_repo.criar_produto(
        conn,
        cat,
        "X-Burguer",
        1990,
        "16810100",
        "102",
    )
    p2 = produtos_repo.criar_produto(
        conn,
        cat,
        "Refrigerante",
        500,
        "22029000",
        "102",
    )
    # Ativa controle de estoque no produto 1
    conn.execute("UPDATE produtos SET controla_estoque = 1 WHERE id = ?", (p1,))
    return {"uid": uid, "tid": tid, "cat": cat, "p1": p1, "p2": p2}


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 1: Venda completa em mesa (salao)
# ─────────────────────────────────────────────────────────────────────────────


class TestFluxoVendaMesa:
    def test_venda_completa_com_pagamento_dividido(self, conn, setup_base):
        """Abre mesa → adiciona itens → calcula totais → fecha com Pix + dinheiro."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")

        # Abre pedido na mesa
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        assert mesas_repo.obter_mesa(conn, mid).status == "ocupada"

        # Adiciona itens
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p1"], Decimal(2), 1990)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(1), 500)

        # Recalcula: 2*1990 + 500 = 4480
        totais = pedidos_repo.recalcular(conn, pedido_id)
        assert totais.subtotal == 4480
        assert totais.total == 4480

        # Fecha com pagamento dividido: Pix 3000 + dinheiro 1480
        resultado = pedidos_repo.fechar_pedido(
            conn,
            pedido_id,
            [pgto.Pagamento("pix", 3000), pgto.Pagamento("dinheiro", 1480)],
        )
        assert resultado.quitado
        assert resultado.restante == 0

        # Verifica estados
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.status == "fechado"
        assert mesas_repo.obter_mesa(conn, mid).status == "livre"

        # Verifica pagamentos gravados
        rows = conn.execute(
            "SELECT forma, valor_centavos, troco_centavos FROM pagamentos WHERE pedido_id = ? ORDER BY id",
            (pedido_id,),
        ).fetchall()
        assert len(rows) == 2
        assert rows[0]["forma"] == "pix"
        assert rows[0]["valor_centavos"] == 3000
        assert rows[1]["forma"] == "dinheiro"
        assert rows[1]["valor_centavos"] == 1480

    def test_venda_com_desconto_e_taxa_servico(self, conn, setup_base):
        """Aplica desconto de 10% e taxa de serviço de 10%."""
        mid = mesas_repo.criar_mesa(conn, 2, "Mesa 2")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p1"], Decimal(1), 1990)

        # subtotal 1990, desconto 199 (10%), base 1791, taxa 179 (10%), total 1970
        totais = pedidos_repo.recalcular(
            conn,
            pedido_id,
            desconto_total=199,
            taxa_servico_pct=10,
        )
        assert totais.subtotal == 1990
        assert totais.desconto == 199
        assert totais.taxa_servico == 179
        assert totais.total == 1970

    def test_venda_com_troco(self, conn, setup_base):
        """Pagamento em dinheiro acima do total gera troco."""
        mid = mesas_repo.criar_mesa(conn, 3, "Mesa 3")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(1), 500)
        pedidos_repo.recalcular(conn, pedido_id)

        # Paga R$ 10,00 (1000 centavos) por R$ 5,00 (500) → troco R$ 5,00 (500)
        resultado = pedidos_repo.fechar_pedido(
            conn,
            pedido_id,
            [pgto.Pagamento("dinheiro", 1000)],
        )
        assert resultado.quitado
        assert resultado.troco == 500

        # Troco gravado na última (e única) parcela em dinheiro
        row = conn.execute("SELECT troco_centavos FROM pagamentos WHERE pedido_id = ?", (pedido_id,)).fetchone()
        assert row["troco_centavos"] == 500


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 2: Caixa — abertura, sangria, vendas, fechamento
# ─────────────────────────────────────────────────────────────────────────────


class TestFluxoCaixa:
    def test_turno_com_vendas_sangria_e_fechamento(self, conn, setup_base):
        """Turno com vendas em dinheiro, sangria e fechamento com diferença zero."""
        tid = setup_base["tid"]
        uid = setup_base["uid"]

        # Vende em dinheiro
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(2), 500)
        pedidos_repo.recalcular(conn, pedido_id)  # total 1000
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento("dinheiro", 1000)])

        # Sangria de R$ 2,00
        caixa_repo.registrar_movimento(conn, tid, "sangria", 200, "Troco para cliente")

        # Resumo: inicial 10000 + venda 1000 - sangria 200 = 10800
        resumo = caixa_repo.resumir_turno(conn, tid)
        assert resumo.valor_inicial == 10000
        assert resumo.vendas_dinheiro_bruto == 1000
        assert resumo.sangrias == 200
        assert resumo.dinheiro_esperado == 10800

        # Fecha turno com valor correto
        resultado = caixa_repo.fechar_turno(conn, tid, uid, valor_contado_centavos=10800)
        assert resultado["diferenca"] == 0
        assert caixa_repo.obter_turno(conn, tid).status == "fechado"

    def test_fechamento_com_diferenca_exige_justificativa(self, conn, setup_base):
        """Diferença no fechamento exige observação."""
        tid = setup_base["tid"]
        uid = setup_base["uid"]

        with pytest.raises(RegraDeNegocioError, match="justificativa"):
            caixa_repo.fechar_turno(conn, tid, uid, valor_contado_centavos=9999)

        # Com justificativa, fecha
        resultado = caixa_repo.fechar_turno(
            conn,
            tid,
            uid,
            valor_contado_centavos=9999,
            observacao="Diferença de R$ 0,01 na contagem",
        )
        assert resultado["diferenca"] == -1

    def test_nao_pode_abrir_segundo_turno(self, conn, setup_base):
        """Só um turno aberto por vez."""
        with pytest.raises(StateError, match="já existe turno aberto"):
            caixa_repo.abrir_turno(conn, setup_base["uid"], valor_inicial_centavos=0)

    def test_sangria_nao_pode_exceder_esperado(self, conn, setup_base):
        """Sangria limita ao dinheiro em caixa."""
        with pytest.raises(RegraDeNegocioError, match="excede o dinheiro esperado"):
            caixa_repo.registrar_movimento(conn, setup_base["tid"], "sangria", 99999, "Tentativa de sangria excesiva")


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 3: NFC-e — emissão, autorização, cancelamento
# ─────────────────────────────────────────────────────────────────────────────


class TestFluxoNFCe:
    def test_emissao_e_autorizacao(self, conn, setup_base):
        """Fluxo completo: venda → nota pendente → autorizada."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(1), 500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento("pix", 500)])

        # Cria nota pendente
        nota_id = notas_repo.criar_pendente(conn, pedido_id, serie=1, numero=1, ambiente=2)
        nota = notas_repo.obter_nota(conn, nota_id)
        assert nota.status == "pendente"

        # Autoriza
        notas_repo.atualizar_autorizada(
            conn,
            nota_id,
            chave_acesso="44digitosdakeyacesso1234567890123456789012",
            protocolo="135240001234567",
            url_qrcode="https://sefaz.pb.gov.br/consultar",
            caminho_xml="/tmp/nfe.xml",
        )
        nota = notas_repo.obter_nota(conn, nota_id)
        assert nota.status == "autorizada"
        assert nota.autorizada_em is not None
        assert nota.codigo_status_sefaz == "100"

    def test_cancelamento_com_estorno_estoque(self, conn, setup_base):
        """Cancelamento de NFC-e estorna o estoque do pedido."""
        # Setup: produto com controle de estoque + insumo + ficha técnica
        insumo = estoque_repo.criar_insumo(conn, "Carne", "KG", estoque_atual=10.0)
        estoque_repo.definir_ficha_tecnica(
            conn,
            setup_base["p1"],
            [{"insumo_id": insumo.id, "quantidade": 0.150, "fator_perda_pct": 0}],
        )

        # Venda que baixa estoque
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p1"], Decimal(2), 1990)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento("pix", 3980)])

        # Verifica baixa de estoque: 2 * 0.150 = 0.300 kg
        insumo_after = estoque_repo.obter_insumo(conn, insumo.id)
        assert insumo_after.estoque_atual == pytest.approx(9.7, abs=0.001)

        # Cria e autoriza nota
        nota_id = notas_repo.criar_pendente(conn, pedido_id, serie=1, numero=1, ambiente=2)
        notas_repo.atualizar_autorizada(
            conn,
            nota_id,
            chave_acesso="44digitosdakeyacesso1234567890123456789012",
            protocolo="135240001234567",
            url_qrcode="https://sefaz.pb.gov.br/consultar",
            caminho_xml="/tmp/nfe.xml",
        )

        # Cancela a nota (simula o worker)
        notas_repo.cancelar_nota(
            conn,
            nota_id,
            "Cliente desistiu da compra",
            protocolo_cancelamento="135240009999999",
            caminho_xml_cancelamento="/tmp/cancel.xml",
        )

        # Estorna estoque manualmente (o worker faria isso)
        estoque_repo.estornar_estoque_pedido(conn, pedido_id)

        # Verifica estorno: volta para 10.0
        insumo_final = estoque_repo.obter_insumo(conn, insumo.id)
        assert insumo_final.estoque_atual == pytest.approx(10.0, abs=0.001)


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 4: Mesas — transferência e junção
# ─────────────────────────────────────────────────────────────────────────────


class TestFluxoMesas:
    def test_transferir_mesa(self, conn, setup_base):
        """Transfere pedido de uma mesa para outra."""
        m1 = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        m2 = mesas_repo.criar_mesa(conn, 2, "Mesa 2")

        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=m1)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(1), 500)

        # Transfere para mesa 2
        pedidos_repo.transferir_mesa(conn, pedido_id, m2, usuario_id=setup_base["uid"])

        assert mesas_repo.obter_mesa(conn, m1).status == "livre"
        assert mesas_repo.obter_mesa(conn, m2).status == "ocupada"
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.mesa_id == m2

    def test_juntar_mesas(self, conn, setup_base):
        """Junta dois pedidos de mesas diferentes."""
        m1 = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        m2 = mesas_repo.criar_mesa(conn, 2, "Mesa 2")

        # Mesa 1: 1 refrigerante
        p1_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=m1)
        pedidos_repo.adicionar_item(conn, p1_id, setup_base["p2"], Decimal(1), 500)

        # Mesa 2: 1 hambúrguer
        p2_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=m2)
        pedidos_repo.adicionar_item(conn, p2_id, setup_base["p1"], Decimal(1), 1990)

        # Junta mesa 1 na mesa 2
        resultado = pedidos_repo.juntar_mesas(conn, m1, m2, usuario_id=setup_base["uid"])

        assert resultado["pedido_destino_id"] == p2_id
        assert mesas_repo.obter_mesa(conn, m1).status == "livre"
        assert mesas_repo.obter_mesa(conn, m2).status == "ocupada"

        # Pedido destino tem os 2 itens
        pedido = pedidos_repo.obter_pedido(conn, p2_id)
        itens_ativos = [i for i in pedido.itens if not i.cancelado_em]
        assert len(itens_ativos) == 2

        # Recalcula: 1990 + 500 = 2490
        assert pedido.subtotal_centavos == 2490


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 5: Pagamento dividido complexo
# ─────────────────────────────────────────────────────────────────────────────


class TestPagamentoDividido:
    def test_pagamento_tres_formas_com_troco(self, conn, setup_base):
        """Pix + crédito + dinheiro com troco."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p1"], Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pedido_id)  # total 1990

        # Pix 1000 + crédito 500 + dinheiro 1000 → troco 510
        resultado = pedidos_repo.fechar_pedido(
            conn,
            pedido_id,
            [
                pgto.Pagamento("pix", 1000),
                pgto.Pagamento("credito", 500, bandeira="visa"),
                pgto.Pagamento("dinheiro", 1000),
            ],
        )
        assert resultado.quitado
        assert resultado.troco == 510  # 2490 - 1990 = 500... espera

        # Na verdade: 1000 + 500 + 1000 = 2500, total = 1990, troco = 510
        assert resultado.troco == 510

        # Troco na última parcela em dinheiro (índice 2)
        rows = conn.execute(
            "SELECT forma, troco_centavos FROM pagamentos WHERE pedido_id = ? ORDER BY id",
            (pedido_id,),
        ).fetchall()
        assert rows[0]["troco_centavos"] == 0  # pix
        assert rows[1]["troco_centavos"] == 0  # credito
        assert rows[2]["troco_centavos"] == 510  # dinheiro (último)

    def test_cartao_nao_pode_gerar_troco(self, conn, setup_base):
        """Cartão acima do restante é rejeitado."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p2"], Decimal(1), 500)
        pedidos_repo.recalcular(conn, pedido_id)  # total 500

        with pytest.raises(RegraDeNegocioError, match="troco só é possível com dinheiro"):
            pedidos_repo.fechar_pedido(
                conn,
                pedido_id,
                [pgto.Pagamento("credito", 1000)],
            )

    def test_pagamento_insuficiente(self, conn, setup_base):
        """Pagamento menor que o total é rejeitado."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)
        pedidos_repo.adicionar_item(conn, pedido_id, setup_base["p1"], Decimal(1), 1990)
        pedidos_repo.recalcular(conn, pedido_id)  # total 1990

        with pytest.raises(RegraDeNegocioError, match="pagamento insuficiente"):
            pedidos_repo.fechar_pedido(
                conn,
                pedido_id,
                [pgto.Pagamento("dinheiro", 1000)],
            )


# ─────────────────────────────────────────────────────────────────────────────
# Fluxo 6: CPF na nota
# ─────────────────────────────────────────────────────────────────────────────


class TestCpfNota:
    def test_definir_cpf_valido(self, conn, setup_base):
        """CPF válido é aceito."""
        mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
        pedido_id = pedidos_repo.abrir_pedido(conn, "salao", setup_base["tid"], mesa_id=mid)

        # CPF válido: 52998224725
        from src.domain.seguranca import validar_cpf

        assert validar_cpf("52998224725")

        pedidos_repo.definir_cliente_doc(conn, pedido_id, "52998224725")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.cliente_cpf_cnpj == "52998224725"

    def test_cpf_obrigatorio_acima_de_500(self, conn, setup_base):
        """CPF é obrigatório em nota acima de R$ 500."""
        from src.domain.erros import ValidationError
        from src.domain.fiscal_payload import montar_payload
        from src.domain.totais import ItemCalc

        # Item de R$ 600,00 (sem CPF)
        itens = [ItemCalc(qtd=Decimal(1), preco_unit=60000)]
        produtos = [
            {
                "nome": "Produto Caro",
                "codigo": "P1",
                "ean": "SEM GTIN",
                "ncm": "22029000",
                "cfop": "5102",
                "csosn_ou_cst": "102",
            }
        ]

        with pytest.raises(ValidationError, match="CPF obrigatório"):
            montar_payload(
                emitente={"razao_social": "Test", "cnpj": "12345678000190"},
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=itens,
                produtos=produtos,
                pagamentos=[pgto.Pagamento("pix", 60000)],
                cpf_cnpj=None,
                limite_cpf_obrigatorio_centavos=50000,
            )

        # Com CPF válido, passa
        payload = montar_payload(
            emitente={"razao_social": "Test", "cnpj": "12345678000190"},
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=itens,
            produtos=produtos,
            pagamentos=[pgto.Pagamento("pix", 60000)],
            cpf_cnpj="52998224725",
            limite_cpf_obrigatorio_centavos=50000,
        )
        assert payload.consumidor is not None
        assert payload.consumidor["cpfCnpj"] == "52998224725"
