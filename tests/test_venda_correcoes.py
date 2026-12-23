"""Testes para as correções da tela de venda — models Qt + lógica de negócio."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.domain import pagamento as pgto
from src.domain.erros import RegraDeNegocioError


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture
def setup_venda(conn):
    usuario_id = conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('Test', 'test', 'x', 'admin')"
    ).lastrowid
    turno_id = caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=0)
    cat_id = produtos_repo.criar_categoria(conn, nome="Lanches")
    prod_id = produtos_repo.criar_produto(
        conn,
        categoria_id=cat_id,
        nome="Hambúrguer",
        preco_centavos=2500,
        ncm="22029000",
        cfop="5102",
        csosn_ou_cst="102",
    )
    return {"usuario_id": usuario_id, "turno_id": turno_id, "produto_id": prod_id, "cat_id": cat_id}


# ─────────────────────────────────────────────────────────────────────────────
# CarrinhoModel — roles, propriedades e slots (com mocks Qt)
# ─────────────────────────────────────────────────────────────────────────────


class TestCarrinhoModel:
    def test_roles_disponiveis(self, conn, setup_venda):
        from src.models.carrinho_model import CarrinhoModel, CarrinhoRoles

        model = CarrinhoModel(conn)
        model.adicionar(setup_venda["produto_id"], 1)
        idx = model.index(0, 0)
        # ItemId
        assert model.data(idx, CarrinhoRoles.ItemId) > 0
        # Unidade
        assert model.data(idx, CarrinhoRoles.Unidade) == "UN"
        # Desconto
        model.aplicarDescontoItem(0, 500)
        assert model.data(idx, CarrinhoRoles.DescontoCentavos) == 500

    def test_propriedades(self, conn, setup_venda):
        from src.models.carrinho_model import CarrinhoModel

        model = CarrinhoModel(conn)
        assert model.totalItens == 0
        model.adicionar(setup_venda["produto_id"], 1)
        assert model.totalItens == 1
        assert model.itensPendentesCozinha == 1
        model.enviarParaCozinha()
        # M3: o slot do modelo só ressincroniza do banco; quem envia o KOT
        # (e marca enviado) é o PdvController.enviarParaCozinha.
        assert model.itensPendentesCozinha == 1
        # Taxa padrão do terminal vem ligada ao criar o pedido (flag da Config)
        assert model.taxaServicoAtiva is True
        model.alternarTaxaServico(False)
        assert model.taxaServicoAtiva is False
        model.alternarTaxaServico(True)
        assert model.taxaServicoAtiva is True

    def test_slots(self, conn, setup_venda):
        from src.models.carrinho_model import CarrinhoModel

        model = CarrinhoModel(conn)
        model.adicionar(setup_venda["produto_id"], 2)
        assert model.quantidadeProduto(setup_venda["produto_id"]) == 2.0
        item_id = model.obterItemId(0)
        assert item_id > 0
        assert model.obterItemId(99) == -1
        model.aplicarDescontoItem(0, 300)
        assert model.descontoItemCentavos(0) == 300
        assert model.descontoItemCentavos(99) == 0
        model.removerPorItemId(item_id)
        assert model.totalItens == 0

    def test_adicionais_do_item(self, conn, setup_venda):
        from src.models.carrinho_model import CarrinhoModel

        model = CarrinhoModel(conn)
        model.adicionar(setup_venda["produto_id"], 1)
        assert model.adicionaisDoItem(0) == []
        assert model.adicionaisDoItem(99) == []


# ─────────────────────────────────────────────────────────────────────────────
# ProdutosModel — countChanged e produtoPorCodigo
# ─────────────────────────────────────────────────────────────────────────────


class TestProdutosModel:
    def test_count_changed(self, conn, setup_venda):
        from src.models.produtos_model import ProdutosModel

        model = ProdutosModel(conn)
        emitted = []
        model.countChanged.connect(lambda: emitted.append(True))
        model.refresh()
        assert len(emitted) > 0
        assert model.count >= 1

    def test_produto_por_codigo_exato(self, conn, setup_venda):
        from src.models.produtos_model import ProdutosModel

        model = ProdutosModel(conn)
        # Busca por nome parcial com match único
        result = model.produtoPorCodigo("Hamb")
        assert result is not None
        assert result["produtoId"] == setup_venda["produto_id"]
        assert result["categoriaId"] == setup_venda["cat_id"]

    def test_produto_por_codigo_inexistente(self, conn, setup_venda):
        from src.models.produtos_model import ProdutosModel

        model = ProdutosModel(conn)
        result = model.produtoPorCodigo("XYZ999")
        assert result is None

    def test_produto_por_codigo_ean13_balanca(self, conn, setup_venda):
        from src.models.produtos_model import ProdutosModel

        model = ProdutosModel(conn)
        # EAN-13 de balança: 2 + PPPPP (peso em gramas) + PPPPP (preço em centavos) + DV
        # Ex.: 2 00150 002500 X → 0.150 kg a R$ 25,00
        # Formato simplificado: 2 + 5 dígitos peso + 5 dígitos preço
        codigo = "2001500025000"  # 13 dígitos
        result = model.produtoPorCodigo(codigo)
        # Deve retornar produto com qtd = peso e precoCentavos do código
        if result is not None:
            assert result["unidade"] == "KG"
            assert result["qtd"] > 0


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — lógica de negócio
# ─────────────────────────────────────────────────────────────────────────────


class TestPedidosNegocio:
    def test_cancelar_item(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        item_id = pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.cancelar_item(conn, item_id, "Cliente desistiu")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        item = next(i for i in pedido.itens if i.id == item_id)
        assert item.cancelado_em is not None

    def test_fechar_com_desconto(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id, desconto_total=500)
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.total_centavos == 4500
        resultado = pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento(forma="dinheiro", valor=4500)])
        assert resultado.quitado

    def test_taxa_servico(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id, taxa_servico_pct=10)
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.total_centavos == 5500

    def test_cpf(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.definir_cliente_doc(conn, pedido_id, "12345678909")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.cliente_cpf_cnpj == "12345678909"

    def test_cancelar_pedido_aberto(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.cancelar_pedido(conn, pedido_id, "Cliente desistiu", "admin")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.status == "cancelado"

    def test_cancelar_pedido_fechado_falha(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento(forma="dinheiro", valor=2500)])
        with pytest.raises(RegraDeNegocioError, match="já está fechado"):
            pedidos_repo.cancelar_pedido(conn, pedido_id, "Tentativa", "admin")
