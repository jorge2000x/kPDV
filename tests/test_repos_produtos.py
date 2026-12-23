"""Testes de produtos, categorias, adicionais, mesas e validação fiscal."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import mesas, produtos
from src.domain import validacao_fiscal as vf
from src.domain.erros import (
    DuplicateError,
    RegraDeNegocioError,
    ResourceNotFoundError,
    ValidationError,
)


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture()
def categoria_id(conn):
    return produtos.criar_categoria(conn, "Lanches", ordem=1, setor_impressao="cozinha")


class TestValidacaoFiscal:
    def test_ncm_valido(self):
        assert vf.validar_ncm("12345678") == "12345678"
        assert vf.validar_ncm("1234.56.78") == "12345678"

    def test_ncm_invalido(self):
        with pytest.raises(ValidationError):
            vf.validar_ncm("123")
        with pytest.raises(ValidationError):
            vf.validar_ncm("")

    def test_cfop_interno(self):
        assert vf.validar_cfop("5102") == "5102"
        with pytest.raises(ValidationError):
            vf.validar_cfop("6102")  # interestadual em venda interna

    def test_csosn_simples(self):
        assert vf.validar_csosn_cst("102", crt=1) == "102"
        assert vf.validar_csosn_cst("500", crt=2) == "500"
        with pytest.raises(ValidationError):
            vf.validar_csosn_cst("00", crt=1)  # 2 dígitos é CST, não CSOSN

    def test_cst_normal(self):
        assert vf.validar_csosn_cst("00", crt=3) == "00"
        assert vf.validar_csosn_cst("20", crt=3) == "20"
        with pytest.raises(ValidationError):
            vf.validar_csosn_cst("102", crt=3)  # 3 dígitos é CSOSN

    def test_gtin_valido(self):
        assert vf.validar_gtin("SEM GTIN") == "SEM GTIN"
        assert vf.validar_gtin("") == "SEM GTIN"
        # EAN-13 válido: 7891234567895 (DV calculado = 5)
        assert vf.validar_gtin("7891234567895") == "7891234567895"
        # EAN-8 válido: 12345670
        assert vf.validar_gtin("12345670") == "12345670"

    def test_gtin_dv_invalido(self):
        with pytest.raises(ValidationError):
            vf.validar_gtin("7891234567894")  # DV errado (correto é 5)

    def test_cest(self):
        assert vf.validar_cest("1234567") == "1234567"
        assert vf.validar_cest("1234567") == "1234567"
        assert vf.validar_cest(None) is None
        assert vf.validar_cest("") is None
        with pytest.raises(ValidationError):
            vf.validar_cest("123")


class TestCategorias:
    def test_criar_e_listar(self, conn):
        produtos.criar_categoria(conn, "Bebidas", ordem=2, setor_impressao="bar")
        lista = produtos.listar_categorias(conn)
        assert len(lista) == 1
        assert lista[0].nome == "Bebidas"
        assert lista[0].setor_impressao == "bar"

    def test_setor_invalido(self, conn):
        with pytest.raises(RegraDeNegocioError):
            produtos.criar_categoria(conn, "X", setor_impressao="invalid")

    def test_reordenar(self, conn):
        c1 = produtos.criar_categoria(conn, "A", ordem=0)
        c2 = produtos.criar_categoria(conn, "B", ordem=1)
        c3 = produtos.criar_categoria(conn, "C", ordem=2)
        produtos.reordenar_categorias(conn, [c3, c1, c2])
        lista = produtos.listar_categorias(conn)
        assert [c.id for c in lista] == [c3, c1, c2]

    def test_excluir_com_produtos_bloqueia(self, conn, categoria_id):
        produtos.criar_produto(conn, categoria_id, "Hambúrguer", 1990, "16810100", "102")
        with pytest.raises(RegraDeNegocioError):
            produtos.excluir_categoria(conn, categoria_id)

    def test_excluir_sem_produtos(self, conn):
        cid = produtos.criar_categoria(conn, "Vazia")
        produtos.excluir_categoria(conn, cid)
        assert len(produtos.listar_categorias(conn)) == 0


class TestProdutos:
    def test_criar_e_listar(self, conn, categoria_id):
        produtos.criar_produto(
            conn,
            categoria_id,
            "X-Burguer",
            1590,
            "16810100",
            "102",
            codigo_interno="XB01",
            codigo_barras="7891234567894",
        )
        lista = produtos.listar_produtos(conn)
        assert len(lista) == 1
        p = lista[0]
        assert p.nome == "X-Burguer"
        assert p.preco_centavos == 1590
        assert p.codigo_interno == "XB01"
        assert p.ativo is True

    def test_preco_zero_rejeitado(self, conn, categoria_id):
        with pytest.raises(RegraDeNegocioError):
            produtos.criar_produto(conn, categoria_id, "Grátis", 0, "16810100", "102")

    def test_codigo_duplicado(self, conn, categoria_id):
        produtos.criar_produto(conn, categoria_id, "A", 100, "16810100", "102", codigo_interno="COD1")
        with pytest.raises(DuplicateError):
            produtos.criar_produto(conn, categoria_id, "B", 200, "16810100", "102", codigo_interno="COD1")

    def test_busca_por_nome(self, conn, categoria_id):
        produtos.criar_produto(conn, categoria_id, "X-Salada", 1200, "16810100", "102")
        produtos.criar_produto(conn, categoria_id, "X-Bacon", 1500, "16810100", "102")
        produtos.criar_produto(conn, categoria_id, "Refrigerante", 500, "22029000", "102")
        resultados = produtos.buscar_produtos(conn, "X-")
        assert len(resultados) == 2
        resultados = produtos.buscar_produtos(conn, "refriger")
        assert len(resultados) == 1
        assert resultados[0].nome == "Refrigerante"

    def test_busca_por_codigo(self, conn, categoria_id):
        produtos.criar_produto(conn, categoria_id, "Produto", 100, "16810100", "102", codigo_interno="COD123")
        resultados = produtos.buscar_produtos(conn, "COD123")
        assert len(resultados) == 1

    def test_por_codigo_barras(self, conn, categoria_id):
        produtos.criar_produto(conn, categoria_id, "Produto", 100, "16810100", "102", codigo_barras="7891234567894")
        p = produtos.por_codigo_barras(conn, "7891234567894")
        assert p is not None
        assert p.nome == "Produto"
        assert produtos.por_codigo_barras(conn, "0000000000000") is None

    def test_desativar(self, conn, categoria_id):
        pid = produtos.criar_produto(conn, categoria_id, "Item", 100, "16810100", "102")
        produtos.desativar_produto(conn, pid)
        assert len(produtos.listar_produtos(conn)) == 0
        assert len(produtos.listar_produtos(conn, apenas_ativos=False)) == 1
        assert len(produtos.buscar_produtos(conn, "Item")) == 0  # inativo não aparece na busca

    def test_obter_inexistente(self, conn):
        with pytest.raises(ResourceNotFoundError):
            produtos.obter_produto(conn, 999)


class TestAdicionais:
    def test_criar_e_listar(self, conn):
        produtos.criar_adicional(conn, "Bacon extra", 500)
        lista = produtos.listar_adicionais(conn)
        assert len(lista) == 1
        assert lista[0].nome == "Bacon extra"
        assert lista[0].preco_centavos == 500

    def test_adicional_por_categoria(self, conn, categoria_id):
        produtos.criar_adicional(conn, "Global", 100)  # categoria NULL = válido para todos
        produtos.criar_adicional(conn, "Só lanches", 200, categoria_id=categoria_id)
        produtos.criar_categoria(conn, "Bebidas")
        lista = produtos.listar_adicionais(conn, categoria_id=categoria_id)
        nomes = {a.nome for a in lista}
        assert nomes == {"Global", "Só lanches"}

    def test_preco_negativo(self, conn):
        with pytest.raises(RegraDeNegocioError):
            produtos.criar_adicional(conn, "Inválido", -100)

    def test_desativar(self, conn):
        aid = produtos.criar_adicional(conn, "Item", 100)
        produtos.desativar_adicional(conn, aid)
        assert len(produtos.listar_adicionais(conn)) == 0


class TestMesas:
    def test_criar_e_listar(self, conn):
        mesas.criar_mesa(conn, 1, "Mesa 1 - Área externa")
        lista = mesas.listar_mesas(conn)
        assert len(lista) == 1
        assert lista[0].numero == 1
        assert lista[0].status == "livre"

    def test_numero_invalido(self, conn):
        with pytest.raises(ValidationError):
            mesas.criar_mesa(conn, 0, "Mesa zero")
        with pytest.raises(ValidationError):
            mesas.criar_mesa(conn, 1, "  ")

    def test_numero_duplicado(self, conn):
        mesas.criar_mesa(conn, 1, "Mesa 1")
        with pytest.raises(RegraDeNegocioError):
            mesas.criar_mesa(conn, 1, "Mesa 1 duplicada")

    def test_atualizar_status(self, conn):
        mid = mesas.criar_mesa(conn, 1, "Mesa 1")
        mesas.atualizar_status(conn, mid, "ocupada")
        m = mesas.obter_mesa(conn, mid)
        assert m.status == "ocupada"

    def test_status_invalido(self, conn):
        mid = mesas.criar_mesa(conn, 1, "Mesa 1")
        with pytest.raises(RegraDeNegocioError):
            mesas.atualizar_status(conn, mid, "invalid")

    def test_filtrar_por_status(self, conn):
        m1 = mesas.criar_mesa(conn, 1, "Mesa 1")
        m2 = mesas.criar_mesa(conn, 2, "Mesa 2")
        mesas.atualizar_status(conn, m1, "ocupada")
        livres = mesas.listar_mesas(conn, status="livre")
        assert len(livres) == 1
        assert livres[0].id == m2
