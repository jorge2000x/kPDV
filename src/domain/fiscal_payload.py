"""Payload fiscal neutro — estrutura que AMBOS os motores (ACBrLib, PyNFe) traduzem.

Funções puras, sem dependencia de motor ou Qt. Tudo em centavos (int) na entrada;
a saída usa Decimal para valores em reais (2 casas), como exige o XML da NFC-e.

Referência: docs/plans/08-motor-fiscal-nfce.md, seção 1.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from src.domain import pagamento as pgto
from src.domain import totais as totais_mod
from src.domain.erros import ValidationError
from src.domain.totais import ItemCalc, Totais, ratear_desconto


def _reais(centavos: int) -> Decimal:
    """Converte centavos para Decimal em reais com 2 casas (sem float)."""
    return Decimal(centavos) / Decimal(100)


@dataclass
class ItemFiscal:
    n_item: int
    codigo: str
    ean: str
    descricao: str
    ncm: str
    cest: str | None
    cfop: str
    unidade: str
    quantidade: Decimal
    valor_unitario: Decimal  # em reais (preço + adicionais)
    valor_total: Decimal     # em reais (líquido, após descontos)
    valor_desconto: Decimal  # em reais
    csosn_ou_cst: str
    aliquota_icms: float
    aliquota_pis: float
    aliquota_cofins: float
    cst_ibs_cbs: str | None = None
    c_class_trib: str | None = None
    aliquota_ibs: float | None = None
    aliquota_cbs: float | None = None


@dataclass
class PagamentoFiscal:
    t_pag: str
    valor: Decimal
    troco: Decimal = Decimal(0)
    bandeira: str | None = None
    autorizacao: str | None = None
    tp_integra: int = 2  # 2 = não integrado (padrão)


@dataclass
class PayloadNfce:
    numero: int
    serie: int
    ambiente: int
    emitente: dict
    itens: list[ItemFiscal]
    pagamentos: list[PagamentoFiscal]
    totais: dict  # vProd, vDesc, vOutro, vNF em Decimal
    consumidor: dict | None  # None = CONSUMIDOR NÃO IDENTIFICADO
    contingencia: bool = False

    def to_dict(self) -> dict:
        """Serializa para dict neutro (motores traduzem para INI/XML).
        Valores monetários formatados com 2 casas decimais (como no XML)."""
        def fmt(d: Decimal) -> str:
            return f"{d:.2f}"
        return {
            "numero": self.numero,
            "serie": self.serie,
            "ambiente": self.ambiente,
            "emitente": self.emitente,
            "itens": [
                {
                    "nItem": i.n_item,
                    "cProd": i.codigo,
                    "cEAN": i.ean,
                    "xProd": i.descricao,
                    "NCM": i.ncm,
                    "CEST": i.cest,
                    "CFOP": i.cfop,
                    "uCom": i.unidade,
                    "qCom": str(i.quantidade),
                    "vUnCom": fmt(i.valor_unitario),
                    "vProd": fmt(i.valor_total + i.valor_desconto),
                    "vDesc": fmt(i.valor_desconto),
                    "CSOSN/CST": i.csosn_ou_cst,
                    "aliquota_icms": i.aliquota_icms,
                    "aliquota_pis": i.aliquota_pis,
                    "aliquota_cofins": i.aliquota_cofins,
                    **({"cst_ibs_cbs": i.cst_ibs_cbs, "c_class_trib": i.c_class_trib,
                        "aliquota_ibs": i.aliquota_ibs, "aliquota_cbs": i.aliquota_cbs}
                       if i.cst_ibs_cbs else {}),
                }
                for i in self.itens
            ],
            "pagamentos": [
                {
                    "tPag": p.t_pag,
                    "vPag": fmt(p.valor),
                    "vTroco": fmt(p.troco),
                    "bandeira": p.bandeira,
                    "autorizacao": p.autorizacao,
                    "tpIntegra": p.tp_integra,
                }
                for p in self.pagamentos
            ],
            "totais": {k: fmt(v) for k, v in self.totais.items()},
            "consumidor": self.consumidor,
            "contingencia": self.contingencia,
        }


def montar_payload(
    emitente: dict,
    numero: int,
    serie: int,
    ambiente: int,
    itens_calc: list[ItemCalc],
    produtos: list[dict],
    desconto_total: int = 0,
    taxa_servico_pct: Decimal | int | float | str | None = None,
    pagamentos: list[pgto.Pagamento] | None = None,
    cpf_cnpj: str | None = None,
    limite_cpf_obrigatorio_centavos: int = 50000,
    contingencia: bool = False,
) -> PayloadNfce:
    """Monta o payload fiscal neutro.

    `produtos`: lista de dicts com dados fiscais de cada item, na mesma ordem de `itens_calc`.
    Cada dict deve ter: nome, codigo, ean, ncm, cfop, csosn_ou_cst, unidade,
    aliquota_icms, aliquota_pis, aliquota_cofins, e opcionalmente cest, cst_ibs_cbs, etc.

    Todos os valores monetários de entrada são em centavos (int).
    A saída usa Decimal em reais (2 casas), como exige o XML.
    """
    if not itens_calc:
        raise ValidationError("pedido sem itens")
    if len(produtos) != len(itens_calc):
        raise ValidationError("lista de produtos deve ter o mesmo tamanho dos itens")

    totales: Totais = totais_mod.calcular(
        itens_calc, desconto_total=desconto_total, taxa_servico_pct=taxa_servico_pct
    )
    rateios = ratear_desconto(itens_calc, desconto_total)

    itens_fiscais: list[ItemFiscal] = []
    for idx, (item, prod) in enumerate(zip(itens_calc, produtos)):
        adicional_unit = sum(item.adicionais)
        preco_com_adicionais = item.preco_unit + adicional_unit
        valor_bruto = int(preco_com_adicionais * item.qtd)
        desc_total_item = rateios[idx] + item.desconto
        valor_liquido = max(0, valor_bruto - desc_total_item)
        itens_fiscais.append(ItemFiscal(
            n_item=idx + 1,
            codigo=prod["codigo"],
            ean=prod.get("ean", "SEM GTIN"),
            descricao=prod["nome"],
            ncm=prod["ncm"],
            cest=prod.get("cest"),
            cfop=prod["cfop"],
            unidade=prod.get("unidade", "UN"),
            quantidade=item.qtd,
            valor_unitario=_reais(preco_com_adicionais),
            valor_total=_reais(valor_liquido),
            valor_desconto=_reais(desc_total_item),
            csosn_ou_cst=prod["csosn_ou_cst"],
            aliquota_icms=prod.get("aliquota_icms", 0.0),
            aliquota_pis=prod.get("aliquota_pis", 0.0),
            aliquota_cofins=prod.get("aliquota_cofins", 0.0),
            cst_ibs_cbs=prod.get("cst_ibs_cbs"),
            c_class_trib=prod.get("c_class_trib"),
            aliquota_ibs=prod.get("aliquota_ibs"),
            aliquota_cbs=prod.get("aliquota_cbs"),
        ))

    # Pagamentos
    pagamentos_fiscais: list[PagamentoFiscal] = []
    resultado_pgto = pgto.validar(pagamentos or [], totales.total)
    for p in pagamentos or []:
        pagamentos_fiscais.append(PagamentoFiscal(
            t_pag=pgto.TPAG[p.forma],
            valor=_reais(p.valor),
            troco=_reais(resultado_pgto.troco) if p.forma == "dinheiro" else Decimal(0),
            bandeira=p.bandeira,
            autorizacao=p.autorizacao,
        ))

    totais_dict = {
        "vProd": _reais(totales.subtotal),
        "vDesc": _reais(totales.desconto),
        "vOutro": _reais(totales.taxa_servico),
        "vNF": _reais(totales.total),
    }

    # Consumidor
    consumidor = None
    if cpf_cnpj:
        digitos = "".join(c for c in cpf_cnpj if c.isdigit())
        if len(digitos) not in (11, 14):
            raise ValidationError(f"CPF/CNPJ inválido: {cpf_cnpj!r}")
        if totales.total > limite_cpf_obrigatorio_centavos and len(digitos) != 11:
            raise ValidationError(
                f"CPF obrigatório acima de R$ {limite_cpf_obrigatorio_centavos/100:.2f}"
            )
        consumidor = {"cpfCnpj": digitos, "indIEDest": 9}

    return PayloadNfce(
        numero=numero,
        serie=serie,
        ambiente=ambiente,
        emitente=emitente,
        itens=itens_fiscais,
        pagamentos=pagamentos_fiscais,
        totais=totais_dict,
        consumidor=consumidor,
        contingencia=contingencia,
    )
