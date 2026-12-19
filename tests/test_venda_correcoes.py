"""Testes para as correções da tela de venda — lógica de negócio (repos)."""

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
    """Configura usuário, turno, categoria e produto para testes de venda."""
    usuario_id = conn.execute(
        "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('Test', 'test', 'x', 'admin')"
    ).lastrowid
    turno_id = caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=0)
    cat_id = produtos_repo.criar_categoria(conn, nome="Lanches")
    prod_id = produtos_repo.criar_produto(
        conn, categoria_id=cat_id, nome="Hambúrguer", preco_centavos=2500,
        ncm="22029000", cfop="5102", csosn_ou_cst="102",
    )
    return {"usuario_id": usuario_id, "turno_id": turno_id, "produto_id": prod_id}


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — cancelar item com validação
# ─────────────────────────────────────────────────────────────────────────────

class TestCancelarItem:
    def test_cancelar_item_com_motivo_valido(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        item_id = pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)

        pedidos_repo.cancelar_item(conn, item_id, "Cliente desistiu da compra")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        item = next(i for i in pedido.itens if i.id == item_id)
        assert item.cancelado_em is not None

    def test_cancelar_item_pos_envio(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        item_id = pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        # Marca como impresso
        conn.execute("UPDATE itens_pedido SET impresso_cozinha = 1 WHERE id = ?", (item_id,))

        info = pedidos_repo.cancelar_item_pos_envio(
            conn, item_id, setup_venda["usuario_id"], "Erro no preparo"
        )
        assert info["pedido_id"] == pedido_id
        assert info["motivo"] == "Erro no preparo"


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — fechar com desconto
# ─────────────────────────────────────────────────────────────────────────────

class TestFecharComDesconto:
    def test_fechar_com_desconto_total(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id, desconto_total=500)

        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.desconto_centavos == 500
        assert pedido.total_centavos == 4500  # 5000 - 500

        resultado = pedidos_repo.fechar_pedido(
            conn, pedido_id, [pgto.Pagamento(forma="dinheiro", valor=4500)]
        )
        assert resultado.quitado

    def test_desconto_maior_que_subtotal_falha(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 1.0, 2500)
        # Discount maior que subtotal deve ser rejeitado no recalcular
        with pytest.raises(RegraDeNegocioError):
            pedidos_repo.recalcular(conn, pedido_id, desconto_total=3000)


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — taxa de serviço
# ─────────────────────────────────────────────────────────────────────────────

class TestTaxaServico:
    def test_taxa_servico_10_percent(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.adicionar_item(conn, pedido_id, setup_venda["produto_id"], 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id, taxa_servico_pct=10)

        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        # Taxa de 10% sobre 5000 = 500, total = 5500
        assert pedido.total_centavos == 5500


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — CPF/CNPJ
# ─────────────────────────────────────────────────────────────────────────────

class TestCpfCnpj:
    def test_definir_cpf_valido(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.definir_cliente_doc(conn, pedido_id, "12345678909")
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.cliente_cpf_cnpj == "12345678909"

    def test_limpar_cpf(self, conn, setup_venda):
        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=setup_venda["turno_id"])
        pedidos_repo.definir_cliente_doc(conn, pedido_id, "12345678909")
        pedidos_repo.definir_cliente_doc(conn, pedido_id, None)
        pedido = pedidos_repo.obter_pedido(conn, pedido_id)
        assert pedido.cliente_cpf_cnpj is None


# ─────────────────────────────────────────────────────────────────────────────
# Pedidos — cancelar pedido inteiro
# ─────────────────────────────────────────────────────────────────────────────

class TestCancelarPedido:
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

        # Pedido fechado não pode ser cancelado diretamente
        with pytest.raises(RegraDeNegocioError, match="já está fechado"):
            pedidos_repo.cancelar_pedido(conn, pedido_id, "Tentativa", "admin")
