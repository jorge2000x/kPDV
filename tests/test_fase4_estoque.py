"""Testes da Fase 4 — Estoque, Compras XML e Ficha Técnica."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import estoque_repo
from src.db.repos import produtos as produtos_repo
from src.domain.erros import ValidationError


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture
def categoria_id(conn):
    return produtos_repo.criar_categoria(conn, nome="Lanches")


@pytest.fixture
def produto_id(conn, categoria_id):
    return produtos_repo.criar_produto(
        conn, categoria_id=categoria_id, nome="Hambúrguer", preco_centavos=2500,
        ncm="22029000", cfop="5102", csosn_ou_cst="102",
    )


# ─────────────────────────────────────────────────────────────────────────────
# Insumos
# ─────────────────────────────────────────────────────────────────────────────

class TestInsumos:
    def test_criar_insumo(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne Moida", unidade="KG")
        assert insumo.nome == "Carne Moida"
        assert insumo.unidade == "KG"
        assert insumo.estoque_atual == 0
        assert insumo.ativo == 1

    def test_criar_insumo_nome_vazio(self, conn):
        with pytest.raises(ValidationError, match="nome.*obrigatório"):
            estoque_repo.criar_insumo(conn, nome="")

    def test_listar_insumos(self, conn):
        estoque_repo.criar_insumo(conn, nome="Carne")
        estoque_repo.criar_insumo(conn, nome="Pão")
        lista = estoque_repo.listar_insumos(conn)
        assert len(lista) == 2

    def test_insumos_abaixo_minimo(self, conn):
        estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=0.5, estoque_minimo=1.0)
        estoque_repo.criar_insumo(conn, nome="Pão", estoque_atual=10, estoque_minimo=5)
        abaixo = estoque_repo.insumos_abaixo_minimo(conn)
        assert len(abaixo) == 1
        assert abaixo[0].nome == "Carne"

    def test_atualizar_insumo(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne")
        atualizado = estoque_repo.atualizar_insumo(conn, insumo.id, estoque_atual=5.0)
        assert atualizado.estoque_atual == 5.0


# ─────────────────────────────────────────────────────────────────────────────
# Ficha técnica
# ─────────────────────────────────────────────────────────────────────────────

class TestFichaTecnica:
    def test_definir_ficha(self, conn, produto_id):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", unidade="KG")
        estoque_repo.definir_ficha_tecnica(
            conn, produto_id,
            [{"insumo_id": insumo.id, "quantidade": 0.150, "fator_perda_pct": 10}],
        )
        ficha = estoque_repo.obter_ficha_tecnica(conn, produto_id)
        assert len(ficha) == 1
        assert ficha[0].quantidade == 0.150
        assert ficha[0].fator_perda_pct == 10

    def test_substituir_ficha(self, conn, produto_id):
        insumo1 = estoque_repo.criar_insumo(conn, nome="Carne")
        insumo2 = estoque_repo.criar_insumo(conn, nome="Pão")
        estoque_repo.definir_ficha_tecnica(
            conn, produto_id, [{"insumo_id": insumo1.id, "quantidade": 0.150}]
        )
        estoque_repo.definir_ficha_tecnica(
            conn, produto_id, [{"insumo_id": insumo2.id, "quantidade": 0.100}]
        )
        ficha = estoque_repo.obter_ficha_tecnica(conn, produto_id)
        assert len(ficha) == 1
        assert ficha[0].insumo_id == insumo2.id


# ─────────────────────────────────────────────────────────────────────────────
# Movimentações
# ─────────────────────────────────────────────────────────────────────────────

class TestMovimentacoes:
    def test_entrada_compra(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", unidade="KG")
        estoque_repo.registrar_movimentacao(
            conn, insumo.id, "entrada_compra", 10.0, custo_unitario_centavos=5000
        )
        atualizado = estoque_repo.obter_insumo(conn, insumo.id)
        assert atualizado.estoque_atual == 10.0

    def test_saida_venda(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=10.0)
        estoque_repo.registrar_movimentacao(conn, insumo.id, "saida_venda", 2.5)
        atualizado = estoque_repo.obter_insumo(conn, insumo.id)
        assert atualizado.estoque_atual == 7.5

    def test_saida_saldo_insuficiente(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=1.0)
        with pytest.raises(ValidationError, match="Saldo insuficiente"):
            estoque_repo.registrar_movimentacao(conn, insumo.id, "saida_venda", 5.0)

    def test_estorno_cancelamento(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=5.0)
        estoque_repo.registrar_movimentacao(conn, insumo.id, "saida_venda", 2.0)
        estoque_repo.registrar_movimentacao(conn, insumo.id, "estorno_cancelamento", 2.0)
        atualizado = estoque_repo.obter_insumo(conn, insumo.id)
        assert atualizado.estoque_atual == 5.0

    def test_listar_movimentacoes(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=10.0)
        estoque_repo.registrar_movimentacao(conn, insumo.id, "saida_venda", 2.0)
        estoque_repo.registrar_movimentacao(conn, insumo.id, "entrada_compra", 5.0)
        movs = estoque_repo.listar_movimentacoes(conn, insumo.id)
        assert len(movs) == 2


# ─────────────────────────────────────────────────────────────────────────────
# Baixa automática na venda
# ─────────────────────────────────────────────────────────────────────────────

class TestBaixaAutomatica:
    def test_baixa_estoque_pedido(self, conn, produto_id):
        conn.execute("UPDATE produtos SET controla_estoque = 1 WHERE id = ?", (produto_id,))
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", unidade="KG", estoque_atual=10.0)
        estoque_repo.definir_ficha_tecnica(
            conn, produto_id,
            [{"insumo_id": insumo.id, "quantidade": 0.150, "fator_perda_pct": 10}],
        )

        from src.db.repos import caixa as caixa_repo
        from src.db.repos import pedidos as pedidos_repo
        from src.domain import pagamento as pgto

        usuario_id = conn.execute(
            "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('Test', 'test', 'x', 'admin')"
        ).lastrowid
        turno_id = caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=0)

        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=turno_id)
        pedidos_repo.adicionar_item(conn, pedido_id, produto_id, 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento(forma="dinheiro", valor=5000)])

        # Verifica baja: 2 * 0.150 * 1.10 = 0.330 kg
        atualizado = estoque_repo.obter_insumo(conn, insumo.id)
        assert abs(atualizado.estoque_atual - (10.0 - 0.330)) < 0.001

    def test_estorno_estoque_pedido(self, conn, produto_id):
        conn.execute("UPDATE produtos SET controla_estoque = 1 WHERE id = ?", (produto_id,))
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", unidade="KG", estoque_atual=10.0)
        estoque_repo.definir_ficha_tecnica(
            conn, produto_id,
            [{"insumo_id": insumo.id, "quantidade": 0.150, "fator_perda_pct": 10}],
        )

        from src.db.repos import caixa as caixa_repo
        from src.db.repos import pedidos as pedidos_repo
        from src.domain import pagamento as pgto

        usuario_id = conn.execute(
            "INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('Test', 'test', 'x', 'admin')"
        ).lastrowid
        turno_id = caixa_repo.abrir_turno(conn, usuario_id, valor_inicial_centavos=0)

        pedido_id = pedidos_repo.abrir_pedido(conn, tipo="balcao", turno_id=turno_id)
        pedidos_repo.adicionar_item(conn, pedido_id, produto_id, 2.0, 2500)
        pedidos_repo.recalcular(conn, pedido_id)
        pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento(forma="dinheiro", valor=5000)])

        # Estorna
        estoque_repo.estornar_estoque_pedido(conn, pedido_id)
        atualizado = estoque_repo.obter_insumo(conn, insumo.id)
        assert abs(atualizado.estoque_atual - 10.0) < 0.001


# ─────────────────────────────────────────────────────────────────────────────
# Custo médio ponderado (CMP)
# ─────────────────────────────────────────────────────────────────────────────

class TestCustoMedio:
    def test_cmp_primeira_entrada(self, conn):
        insumo = estoque_repo.criar_insumo(conn, nome="Carne", estoque_atual=0)
        novo_custo = estoque_repo.atualizar_custo_medio(conn, insumo.id, 10.0, 5000)
        assert novo_custo == 5000

    def test_cmp_ponderado(self, conn):
        insumo = estoque_repo.criar_insumo(
            conn, nome="Carne", estoque_atual=10.0, custo_medio_centavos=5000
        )
        # Entrada: 10 kg a 8000 centavos
        # CMP = (10*5000 + 10*8000) / 20 = 6500
        novo_custo = estoque_repo.atualizar_custo_medio(conn, insumo.id, 10.0, 8000)
        assert novo_custo == 6500
