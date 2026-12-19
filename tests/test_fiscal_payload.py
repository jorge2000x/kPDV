"""Testes do montador de payload fiscal neutro (plano 08)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.domain import pagamento as pgto
from src.domain.erros import ValidationError
from src.domain.fiscal_payload import montar_payload
from src.domain.totais import ItemCalc


def item(preco: int, qtd: str = "1", desconto: int = 0, adicionais: tuple[int, ...] = ()) -> ItemCalc:
    return ItemCalc(qtd=Decimal(qtd), preco_unit=preco, desconto=desconto, adicionais=adicionais)


def produto(
    nome: str = "Produto",
    codigo: str = "P001",
    ean: str = "SEM GTIN",
    ncm: str = "16810100",
    cfop: str = "5102",
    csosn: str = "102",
    unidade: str = "UN",
    **kwargs,
) -> dict:
    return {
        "nome": nome,
        "codigo": codigo,
        "ean": ean,
        "ncm": ncm,
        "cfop": cfop,
        "csosn_ou_cst": csosn,
        "unidade": unidade,
        "aliquota_icms": kwargs.get("icms", 0.0),
        "aliquota_pis": kwargs.get("pis", 0.0),
        "aliquota_cofins": kwargs.get("cofins", 0.0),
        "cest": kwargs.get("cest"),
        "cst_ibs_cbs": kwargs.get("cst_ibs_cbs"),
        "c_class_trib": kwargs.get("c_class_trib"),
        "aliquota_ibs": kwargs.get("ibs"),
        "aliquota_cbs": kwargs.get("cbs"),
    }


EMITENTE = {
    "razao_social": "Restaurante Teste Ltda",
    "cnpj": "12345678000190",
    "ie": "123456789",
    "crt": 1,
    "uf": "PB",
    "codigo_municipio": "2507507",
}


class TestMontarPayload:
    def test_payload_basico(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1990)],
            produtos=[produto("X-Burguer")],
            pagamentos=[pgto.Pagamento("dinheiro", 1990)],
        )
        assert payload.numero == 1
        assert payload.serie == 1
        assert payload.ambiente == 2
        assert len(payload.itens) == 1
        assert payload.itens[0].descricao == "X-Burguer"
        assert payload.totais["vNF"] == Decimal("19.90")
        assert payload.totais["vProd"] == Decimal("19.90")
        assert payload.totais["vDesc"] == Decimal("0.00")
        assert payload.totais["vOutro"] == Decimal("0.00")

    def test_vnf_igual_total_do_pedido(self):
        """Critério crítico: vNF do XML == total do pedido."""
        itens = [item(1000), item(2000, qtd="2")]
        produtos = [produto("A"), produto("B")]
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=itens,
            produtos=produtos,
            desconto_total=500,
            taxa_servico_pct=10,
            # Dinheiro com troco (troco em pix/cartão é inválido por regra)
            pagamentos=[pgto.Pagamento("dinheiro", 5300)],
        )
        # subtotal = 1000 + 4000 = 5000; desconto 500 → base 4500; taxa 10% = 450; total = 4950
        assert payload.totais["vProd"] == Decimal("50.00")
        assert payload.totais["vDesc"] == Decimal("5.00")
        assert payload.totais["vOutro"] == Decimal("4.50")
        assert payload.totais["vNF"] == Decimal("49.50")
        # vNF = vProd - vDesc + vOutro
        assert payload.totais["vNF"] == payload.totais["vProd"] - payload.totais["vDesc"] + payload.totais["vOutro"]

    def test_taxa_servico_vai_em_voutro(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            taxa_servico_pct=10,
            pagamentos=[pgto.Pagamento("dinheiro", 1100)],
        )
        assert payload.totais["vOutro"] == Decimal("1.00")
        assert payload.totais["vNF"] == Decimal("11.00")

    def test_desconto_rateado_por_item(self):
        itens = [item(1000), item(1000), item(1000)]
        produtos = [produto("A"), produto("B"), produto("C")]
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=itens,
            produtos=produtos,
            desconto_total=100,
            pagamentos=[pgto.Pagamento("dinheiro", 2900)],
        )
        # Rateio: 100 / 3000 → cada item ~33 centavos, resto no último
        soma_desc = sum(i.valor_desconto for i in payload.itens)
        assert soma_desc == Decimal("1.00")

    def test_pagamento_dividido_com_troco(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            pagamentos=[
                pgto.Pagamento("pix", 500),
                pgto.Pagamento("dinheiro", 600),  # 100 de troco
            ],
        )
        assert len(payload.pagamentos) == 2
        assert payload.pagamentos[0].t_pag == "17"  # pix
        assert payload.pagamentos[1].t_pag == "01"  # dinheiro
        assert payload.pagamentos[1].troco == Decimal("1.00")

    def test_tpag_mapping(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            pagamentos=[
                pgto.Pagamento("dinheiro", 100),
                pgto.Pagamento("credito", 200),
                pgto.Pagamento("debito", 300),
                pgto.Pagamento("pix", 400),
            ],
        )
        tpags = [p.t_pag for p in payload.pagamentos]
        assert tpags == ["01", "03", "04", "17"]

    def test_consumidor_nao_identificado(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            pagamentos=[pgto.Pagamento("dinheiro", 1000)],
        )
        assert payload.consumidor is None

    def test_consumidor_com_cpf(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            pagamentos=[pgto.Pagamento("dinheiro", 1000)],
            cpf_cnpj="123.456.789-09",
        )
        assert payload.consumidor is not None
        assert payload.consumidor["cpfCnpj"] == "12345678909"

    def test_cpf_obrigatorio_acima_do_limite(self):
        with pytest.raises(ValidationError):
            montar_payload(
                emitente=EMITENTE,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[item(60000)],
                produtos=[produto()],  # R$ 600 > limite R$ 500
                pagamentos=[pgto.Pagamento("dinheiro", 60000)],
                cpf_cnpj="12345678000190",  # CNPJ não serve acima do limite
                limite_cpf_obrigatorio_centavos=50000,
            )

    def test_cpf_invalido_rejeitado(self):
        with pytest.raises(ValidationError):
            montar_payload(
                emitente=EMITENTE,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[item(1000)],
                produtos=[produto()],
                pagamentos=[pgto.Pagamento("dinheiro", 1000)],
                cpf_cnpj="123",  # inválido
            )

    def test_campos_ibs_cbs_so_quando_cadastrados(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto(cst_ibs_cbs="000", c_class_trib="000001", ibs=0.1, cbs=0.09)],
            pagamentos=[pgto.Pagamento("dinheiro", 1000)],
        )
        item_fiscal = payload.itens[0]
        assert item_fiscal.cst_ibs_cbs == "000"
        assert item_fiscal.c_class_trib == "000001"
        assert item_fiscal.aliquota_ibs == 0.1
        assert item_fiscal.aliquota_cbs == 0.09

        # Sem IBS/CBS cadastrado
        payload2 = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1000)],
            produtos=[produto()],
            pagamentos=[pgto.Pagamento("dinheiro", 1000)],
        )
        assert payload2.itens[0].cst_ibs_cbs is None

    def test_pedido_sem_itens_erro(self):
        with pytest.raises(ValidationError):
            montar_payload(
                emitente=EMITENTE,
                numero=1,
                serie=1,
                ambiente=2,
                itens_calc=[],
                produtos=[],
            )

    def test_to_dict_serializa(self):
        payload = montar_payload(
            emitente=EMITENTE,
            numero=1,
            serie=1,
            ambiente=2,
            itens_calc=[item(1990)],
            produtos=[produto("X-Burguer")],
            pagamentos=[pgto.Pagamento("dinheiro", 1990)],
        )
        d = payload.to_dict()
        assert d["numero"] == 1
        assert d["serie"] == 1
        assert len(d["itens"]) == 1
        assert d["itens"][0]["xProd"] == "X-Burguer"
        assert d["totais"]["vNF"] == "19.90"
        assert d["pagamentos"][0]["tPag"] == "01"
        assert d["consumidor"] is None
