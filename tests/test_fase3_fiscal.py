"""Testes da Fase 3 — Fiscal Avançado (NF-e 55, clientes, IBS/CBS)."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import clientes_repo, config_emitente
from src.domain.erros import ValidationError
from src.domain.fiscal_payload import (
    DestinatarioNfe,
    montar_payload_nfe55,
)
from src.domain.totais import ItemCalc


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


# ─────────────────────────────────────────────────────────────────────────────
# Clientes
# ─────────────────────────────────────────────────────────────────────────────


class TestClientesRepo:
    def test_criar_cliente_pf(self, conn):
        cliente = clientes_repo.criar(
            conn,
            tipo="PF",
            cpf_cnpj="12345678909",
            nome_razao_social="João Silva",
        )
        assert cliente.tipo == "PF"
        assert cliente.cpf_cnpj == "12345678909"
        assert cliente.nome_razao_social == "João Silva"
        assert cliente.indicador_ie == 9
        assert cliente.uf == "PB"

    def test_criar_cliente_pj(self, conn):
        cliente = clientes_repo.criar(
            conn,
            tipo="PJ",
            cpf_cnpj="11222333000181",
            nome_razao_social="Empresa XYZ Ltda",
            indicador_ie=1,
            inscricao_estadual="123456789",
            logradouro="Rua A",
            numero="100",
            bairro="Centro",
            municipio="João Pessoa",
            uf="PB",
        )
        assert cliente.tipo == "PJ"
        assert cliente.indicador_ie == 1
        assert cliente.inscricao_estadual == "123456789"

    def test_criar_cliente_doc_invalido(self, conn):
        with pytest.raises(ValidationError, match="CPF deve ter 11"):
            clientes_repo.criar(conn, tipo="PF", cpf_cnpj="123", nome_razao_social="Teste")

    def test_criar_cliente_cnpj_invalido(self, conn):
        with pytest.raises(ValidationError, match="CNPJ deve ter 14"):
            clientes_repo.criar(conn, tipo="PJ", cpf_cnpj="123", nome_razao_social="Teste")

    def test_buscar_por_documento(self, conn):
        clientes_repo.criar(conn, tipo="PF", cpf_cnpj="12345678909", nome_razao_social="João")
        encontrado = clientes_repo.buscar_por_documento(conn, "12345678909")
        assert encontrado is not None
        assert encontrado.nome_razao_social == "João"

    def test_buscar_por_nome(self, conn):
        clientes_repo.criar(conn, tipo="PF", cpf_cnpj="12345678909", nome_razao_social="João Silva")
        clientes_repo.criar(conn, tipo="PF", cpf_cnpj="98765432100", nome_razao_social="Maria Santos")
        resultado = clientes_repo.buscar_por_nome(conn, "Silva")
        assert len(resultado) == 1
        assert resultado[0].nome_razao_social == "João Silva"

    def test_listar_clientes(self, conn):
        clientes_repo.criar(conn, tipo="PF", cpf_cnpj="12345678909", nome_razao_social="João")
        clientes_repo.criar(conn, tipo="PF", cpf_cnpj="98765432100", nome_razao_social="Maria")
        lista = clientes_repo.listar(conn)
        assert len(lista) == 2

    def test_atualizar_cliente(self, conn):
        cliente = clientes_repo.criar(conn, tipo="PF", cpf_cnpj="12345678909", nome_razao_social="João")
        atualizado = clientes_repo.atualizar(conn, cliente.id, telefone="83999998888")
        assert atualizado.telefone == "83999998888"

    def test_remover_cliente(self, conn):
        cliente = clientes_repo.criar(conn, tipo="PF", cpf_cnpj="12345678909", nome_razao_social="João")
        clientes_repo.remover(conn, cliente.id)
        assert clientes_repo.buscar_por_documento(conn, "12345678909") is None


# ─────────────────────────────────────────────────────────────────────────────
# Config Emitente — campos NF-e
# ─────────────────────────────────────────────────────────────────────────────


class TestConfigEmitenteNfe:
    def test_campos_nfe_padrao(self, conn):
        cfg = config_emitente.obter(conn)
        assert cfg.serie_nfe == 1
        assert cfg.proximo_numero_nfe == 1
        assert cfg.nfe_habilitada == 0

    def test_reservar_numero_nfe(self, conn):
        config_emitente.obter(conn)  # garante linha padrão
        serie, numero = config_emitente.reservar_proximo_numero_nfe(conn)
        assert serie == 1
        assert numero == 1
        # Segunda reserva incrementa
        _serie2, numero2 = config_emitente.reservar_proximo_numero_nfe(conn)
        assert numero2 == 2


# ─────────────────────────────────────────────────────────────────────────────
# Payload NF-e 55
# ─────────────────────────────────────────────────────────────────────────────


def _item_calc(qtd=1.0, preco=1000) -> ItemCalc:
    return ItemCalc(qtd=qtd, preco_unit=preco, adicionais=[], desconto=0)


def _produto() -> dict:
    return {
        "codigo": "PROD001",
        "nome": "Produto Teste",
        "ncm": "12345678",
        "cfop": "5102",
        "csosn_ou_cst": "102",
        "unidade": "UN",
    }


def _emitente() -> dict:
    return {"cnpj": "11222333000181", "razao": "Empresa Emitente Ltda"}


def _destinatario_valido() -> DestinatarioNfe:
    return DestinatarioNfe(
        cpf_cnpj="11222333000181",
        nome="Empresa Destinatária Ltda",
        indicador_ie=1,
        inscricao_estadual="123456789",
        logradouro="Rua das Flores",
        numero="100",
        bairro="Centro",
        municipio="João Pessoa",
        uf="PB",
        cep="58000-000",
    )


class TestPayloadNfe55:
    def test_montar_payload_basico(self):
        payload = montar_payload_nfe55(
            emitente=_emitente(),
            destinatario=_destinatario_valido(),
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[_item_calc()],
            produtos=[_produto()],
        )
        assert payload.modelo == 55
        assert payload.numero == 1
        assert payload.serie == 1
        assert payload.destinatario.cpf_cnpj == "11222333000181"
        assert len(payload.itens) == 1
        assert len(payload.pagamentos) == 0

    def test_destinatario_cpf_invalido(self):
        dest = _destinatario_valido()
        dest.cpf_cnpj = "12345678900"  # CPF inválido
        with pytest.raises(ValidationError, match="CPF do destinatário inválido"):
            montar_payload_nfe55(
                emitente=_emitente(),
                destinatario=dest,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[_item_calc()],
                produtos=[_produto()],
            )

    def test_destinatario_sem_ie_e_sem_endereco(self):
        dest = DestinatarioNfe(
            cpf_cnpj="12345678909",
            nome="João",
            indicador_ie=1,
            # sem IE, sem endereço
        )
        with pytest.raises(ValidationError, match="Inscrição Estadual"):
            montar_payload_nfe55(
                emitente=_emitente(),
                destinatario=dest,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[_item_calc()],
                produtos=[_produto()],
            )

    def test_destinatario_sem_endereco(self):
        dest = DestinatarioNfe(
            cpf_cnpj="12345678909",
            nome="João",
            indicador_ie=9,
            # sem endereço
        )
        with pytest.raises(ValidationError, match="endereço completo"):
            montar_payload_nfe55(
                emitente=_emitente(),
                destinatario=dest,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[_item_calc()],
                produtos=[_produto()],
            )

    def test_destinatario_nao_contribuinte_ok(self):
        dest = DestinatarioNfe(
            cpf_cnpj="12345678909",
            nome="João",
            indicador_ie=9,
            logradouro="Rua A",
            numero="10",
            bairro="Centro",
            municipio="João Pessoa",
            uf="PB",
        )
        payload = montar_payload_nfe55(
            emitente=_emitente(),
            destinatario=dest,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[_item_calc()],
            produtos=[_produto()],
        )
        assert payload.destinatario.indicador_ie == 9

    def test_to_dict(self):
        payload = montar_payload_nfe55(
            emitente=_emitente(),
            destinatario=_destinatario_valido(),
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[_item_calc()],
            produtos=[_produto()],
        )
        d = payload.to_dict()
        assert d["modelo"] == 55
        assert d["destinatario"]["cpfCnpj"] == "11222333000181"
        assert d["destinatario"]["indIEDest"] == 1
        assert len(d["itens"]) == 1
