"""Payload fiscal neutro — estrutura que AMBOS os motores (ACBrLib, PyNFe) traduzem.

Funções puras, sem dependencia de motor ou Qt. Tudo em centavos (int) na entrada;
a saída usa Decimal para valores em reais (2 casas), como exige o XML da NFC-e.

Referência: docs/plans/08-motor-fiscal-nfce.md, seção 1.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal

from src.domain import pagamento as pgto
from src.domain import totais as totais_mod
from src.domain.dinheiro import multiplicar_centavos
from src.domain.erros import ValidationError
from src.domain.totais import ItemCalc, Totais, ratear_desconto


def _reais(centavos: int) -> Decimal:
    """Converte centavos para Decimal em reais com 2 casas (sem float)."""
    return Decimal(centavos) / Decimal(100)


def _validar_cpf(cpf: str) -> bool:
    if len(cpf) != 11 or cpf == cpf[0] * 11:
        return False
    for peso in (9, 10):
        soma = sum(int(cpf[i]) * (peso + 1 - i) for i in range(peso))
        digito = (soma * 10) % 11
        if digito == 10:
            digito = 0
        if digito != int(cpf[peso]):
            return False
    return True


def _validar_cnpj(cnpj: str) -> bool:
    if len(cnpj) != 14 or cnpj == cnpj[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, *pesos1]
    for pesos, idx in ((pesos1, 12), (pesos2, 13)):
        soma = sum(int(cnpj[i]) * pesos[i] for i in range(len(pesos)))
        resto = soma % 11
        digito = 0 if resto < 2 else 11 - resto
        if digito != int(cnpj[idx]):
            return False
    return True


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
    valor_unitario: Decimal
    valor_total: Decimal
    valor_desconto: Decimal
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
    tp_integra: int = 2
    # Grupo <card> (NT 2025.001/YA04-10): CNPJ da instituição, autorização/e2e, bandeira
    card_cnpj: str | None = None
    card_autorizacao: str | None = None
    card_bandeira: str | None = None


def _card_dict(p: PagamentoFiscal) -> dict | None:
    """Grupo <card> só quando há dados de integração (tpIntegra=1)."""
    card: dict = {}
    if p.card_cnpj:
        card["CNPJ"] = p.card_cnpj
    if p.card_bandeira:
        card["tBand"] = p.card_bandeira
    if p.card_autorizacao:
        card["cAut"] = p.card_autorizacao
    return card or None


@dataclass
class PayloadNfce:
    numero: int
    serie: int
    ambiente: int
    emitente: dict
    itens: list[ItemFiscal]
    pagamentos: list[PagamentoFiscal]
    totais: dict
    consumidor: dict | None
    contingencia: bool = False

    def to_dict(self) -> dict:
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
                    **(
                        {
                            "cst_ibs_cbs": i.cst_ibs_cbs,
                            "c_class_trib": i.c_class_trib,
                            "aliquota_ibs": i.aliquota_ibs,
                            "aliquota_cbs": i.aliquota_cbs,
                        }
                        if i.cst_ibs_cbs
                        else {}
                    ),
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
                    **({"card": _card_dict(p)} if _card_dict(p) else {}),
                }
                for p in self.pagamentos
            ],
            "totais": {k: fmt(v) for k, v in self.totais.items()},
            "consumidor": self.consumidor,
            "contingencia": self.contingencia,
        }


def _montar_pagamentos_fiscais(
    pagamentos: list[pgto.Pagamento],
    total: int,
) -> list[PagamentoFiscal]:
    """Monta pagamentos fiscais com troco concentrado na ÚLTIMA parcela em dinheiro.

    Pagamento informado inválido/insuficiente levanta ValidationError —
    payload fiscal nunca sai com soma divergente do total (a SEFAZ
    rejeitaria ou, pior, o motor aceitaria um vPag errado). Sem pagamentos
    (pré-visualização/cotação), retorna lista vazia — quem emite de verdade
    sempre informa os pagamentos do fechamento.
    """
    if not pagamentos:
        return []
    resultado_pgto = pgto.validar(pagamentos, total)
    if resultado_pgto.erros:
        raise ValidationError("; ".join(resultado_pgto.erros))
    if resultado_pgto.restante > 0:
        raise ValidationError(f"pagamento insuficiente: faltam {resultado_pgto.restante} centavos")
    ultimo_idx_dinheiro = max(
        (i for i, p in enumerate(pagamentos) if p.forma == "dinheiro"),
        default=-1,
    )
    resultado = []
    for i, p in enumerate(pagamentos):
        troco_deste = _reais(resultado_pgto.troco) if i == ultimo_idx_dinheiro else Decimal(0)
        # Integrado quando há autorização/instituição EM FORMA QUE USA <card>
        # (cartão/PIX dinâmico/VR): dinheiro e PIX estático nunca levam o grupo
        integrado = p.forma in ("credito", "debito", "pix", "vr") and bool(
            p.autorizacao or p.instituicao_cnpj
        )
        t_band = None
        if p.bandeira:
            t_band = pgto.TBAND_POR_NOME.get(p.bandeira.strip().lower())
            if t_band is None and p.bandeira.strip().isdigit():
                t_band = p.bandeira.strip()
        resultado.append(
            PagamentoFiscal(
                t_pag=pgto.TPAG[p.forma],
                valor=_reais(p.valor),
                troco=troco_deste,
                bandeira=p.bandeira,
                autorizacao=p.autorizacao,
                tp_integra=1 if integrado else 2,
                card_cnpj="".join(c for c in (p.instituicao_cnpj or "") if c.isdigit()) or None,
                card_autorizacao=p.autorizacao,
                card_bandeira=t_band,
            )
        )
    return resultado


def montar_payload(
    emitente: dict,
    numero: int,
    serie: int,
    ambiente: int,
    itens_calc: list[ItemCalc],
    produtos: list[dict],
    desconto_total: int = 0,
    taxa_servico_pct: Decimal | float | str | None = None,
    pagamentos: list[pgto.Pagamento] | None = None,
    cpf_cnpj: str | None = None,
    limite_cpf_obrigatorio_centavos: int = 50000,
    contingencia: bool = False,
    taxa_entrega_centavos: int = 0,
) -> PayloadNfce:
    """Monta o payload fiscal neutro com validações completas."""
    if not itens_calc:
        raise ValidationError("pedido sem itens")
    if len(produtos) != len(itens_calc):
        raise ValidationError("lista de produtos deve ter o mesmo tamanho dos itens")

    totales: Totais = totais_mod.calcular(itens_calc, desconto_total=desconto_total, taxa_servico_pct=taxa_servico_pct)
    rateios = ratear_desconto(itens_calc, desconto_total)

    itens_fiscais: list[ItemFiscal] = []
    for idx, (item, prod) in enumerate(zip(itens_calc, produtos, strict=True)):
        adicional_unit = sum(item.adicionais)
        preco_com_adicionais = item.preco_unit + adicional_unit
        # USA multiplicar_centavos para arredondamento comercial correto
        valor_bruto = multiplicar_centavos(preco_com_adicionais, item.qtd)
        desc_total_item = rateios[idx] + item.desconto
        # vDesc nunca maior que o bruto do item (senão vProd < vDesc no XML)
        desc_efetivo = min(desc_total_item, valor_bruto)
        valor_liquido = valor_bruto - desc_efetivo
        itens_fiscais.append(
            ItemFiscal(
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
                valor_desconto=_reais(desc_efetivo),
                csosn_ou_cst=prod["csosn_ou_cst"],
                aliquota_icms=prod.get("aliquota_icms", 0.0),
                aliquota_pis=prod.get("aliquota_pis", 0.0),
                aliquota_cofins=prod.get("aliquota_cofins", 0.0),
                cst_ibs_cbs=prod.get("cst_ibs_cbs"),
                c_class_trib=prod.get("c_class_trib"),
                aliquota_ibs=prod.get("aliquota_ibs"),
                aliquota_cbs=prod.get("aliquota_cbs"),
            )
        )

    total_fiscal = totales.total + taxa_entrega_centavos
    # Pagamentos com troco único (na última parcela em dinheiro)
    pagamentos_fiscais = _montar_pagamentos_fiscais(pagamentos or [], total_fiscal)

    totais_dict = {
        "vProd": _reais(totales.subtotal),
        "vDesc": _reais(totales.desconto),
        "vOutro": _reais(totales.taxa_servico + taxa_entrega_centavos),
        "vNF": _reais(total_fiscal),
    }

    # Consumidor com validação completa de CPF/CNPJ
    digitos = "".join(c for c in (cpf_cnpj or "") if c.isdigit())
    # CPF/CNPJ obrigatório acima do limite MESMO SE NÃO INFORMADO
    if total_fiscal > limite_cpf_obrigatorio_centavos and len(digitos) not in (11, 14):
        raise ValidationError(f"CPF obrigatório na NFC-e acima de R$ {limite_cpf_obrigatorio_centavos / 100:.2f}")

    consumidor = None
    if digitos:
        if len(digitos) == 11 and not _validar_cpf(digitos):
            raise ValidationError("CPF inválido (dígito verificador incorreto)")
        if len(digitos) == 14 and not _validar_cnpj(digitos):
            raise ValidationError("CNPJ inválido (dígito verificador incorreto)")
        if len(digitos) not in (11, 14):
            raise ValidationError(f"CPF/CNPJ inválido: {cpf_cnpj!r}")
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


# ─────────────────────────────────────────────────────────────────────────────
# NF-e modelo 55 (para empresas/eventos) — Fase 3
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class DestinatarioNfe:
    """Destinatário completo para NF-e modelo 55."""

    cpf_cnpj: str
    nome: str
    indicador_ie: int  # 1=Contribuinte, 2=Isento, 9=Não contribuinte
    inscricao_estadual: str | None = None
    telefone: str | None = None
    email: str | None = None
    cep: str | None = None
    logradouro: str | None = None
    numero: str | None = None
    complemento: str | None = None
    bairro: str | None = None
    municipio: str | None = None
    codigo_municipio_ibge: str | None = None
    uf: str = "PB"

    def to_dict(self) -> dict:
        return {
            "cpfCnpj": self.cpf_cnpj,
            "nome": self.nome,
            "indIEDest": self.indicador_ie,
            "inscricaoEstadual": self.inscricao_estadual,
            "telefone": self.telefone,
            "email": self.email,
            "cep": self.cep,
            "logradouro": self.logradouro,
            "numero": self.numero,
            "complemento": self.complemento,
            "bairro": self.bairro,
            "municipio": self.municipio,
            "codigoMunicipioIBGE": self.codigo_municipio_ibge,
            "uf": self.uf,
        }


@dataclass
class PayloadNfe55:
    """Payload para NF-e modelo 55."""

    numero: int
    serie: int
    ambiente: int
    emitente: dict
    destinatario: DestinatarioNfe
    itens: list[ItemFiscal]
    pagamentos: list[PagamentoFiscal]
    totais: dict
    contingencia: bool = False
    modelo: int = 55

    def to_dict(self) -> dict:
        def fmt(d: Decimal) -> str:
            return f"{d:.2f}"

        return {
            "modelo": self.modelo,
            "numero": self.numero,
            "serie": self.serie,
            "ambiente": self.ambiente,
            "emitente": self.emitente,
            "destinatario": self.destinatario.to_dict(),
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
                    **(
                        {
                            "cst_ibs_cbs": i.cst_ibs_cbs,
                            "c_class_trib": i.c_class_trib,
                            "aliquota_ibs": i.aliquota_ibs,
                            "aliquota_cbs": i.aliquota_cbs,
                        }
                        if i.cst_ibs_cbs
                        else {}
                    ),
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
                    **({"card": _card_dict(p)} if _card_dict(p) else {}),
                }
                for p in self.pagamentos
            ],
            "totais": {k: fmt(v) for k, v in self.totais.items()},
            "contingencia": self.contingencia,
        }


def montar_payload_nfe55(
    emitente: dict,
    destinatario: DestinatarioNfe,
    numero: int,
    serie: int,
    ambiente: int,
    itens_calc: list[ItemCalc],
    produtos: list[dict],
    desconto_total: int = 0,
    taxa_servico_pct: Decimal | float | str | None = None,
    pagamentos: list[pgto.Pagamento] | None = None,
    contingencia: bool = False,
    taxa_entrega_centavos: int = 0,
) -> PayloadNfe55:
    """Monta o payload para NF-e modelo 55 com destinatário completo.

    Exige endereço completo do destinatário e IE ou indicador 9.
    """
    if not itens_calc:
        raise ValidationError("pedido sem itens")
    if len(produtos) != len(itens_calc):
        raise ValidationError("lista de produtos deve ter o mesmo tamanho dos itens")

    # Validação do destinatário para NF-e 55
    digitos = "".join(c for c in destinatario.cpf_cnpj if c.isdigit())
    if len(digitos) == 11 and not _validar_cpf(digitos):
        raise ValidationError("CPF do destinatário inválido")
    if len(digitos) == 14 and not _validar_cnpj(digitos):
        raise ValidationError("CNPJ do destinatário inválido")
    if len(digitos) not in (11, 14):
        raise ValidationError(f"CPF/CNPJ do destinatário inválido: {destinatario.cpf_cnpj!r}")
    # Normaliza numa cópia — não mutar o objeto de quem chamou.
    destinatario = replace(destinatario, cpf_cnpj=digitos)

    # NF-e 55 exige endereço completo
    if destinatario.indicador_ie != 9 and not destinatario.inscricao_estadual:
        raise ValidationError("NF-e modelo 55 exige Inscrição Estadual ou indicador IE=9 (não contribuinte)")
    if not destinatario.logradouro or not destinatario.numero or not destinatario.bairro:
        raise ValidationError("NF-e modelo 55 exige endereço completo do destinatário")
    if not destinatario.municipio or not destinatario.uf:
        raise ValidationError("NF-e modelo 55 exige município e UF do destinatário")

    # Reutiliza a lógica de itens e totais do NFC-e
    totales: Totais = totais_mod.calcular(itens_calc, desconto_total=desconto_total, taxa_servico_pct=taxa_servico_pct)
    rateios = ratear_desconto(itens_calc, desconto_total)

    itens_fiscais: list[ItemFiscal] = []
    for idx, (item, prod) in enumerate(zip(itens_calc, produtos, strict=True)):
        adicional_unit = sum(item.adicionais)
        preco_com_adicionais = item.preco_unit + adicional_unit
        valor_bruto = multiplicar_centavos(preco_com_adicionais, item.qtd)
        desc_total_item = rateios[idx] + item.desconto
        # vDesc nunca maior que o bruto do item (senão vProd < vDesc no XML)
        desc_efetivo = min(desc_total_item, valor_bruto)
        valor_liquido = valor_bruto - desc_efetivo
        itens_fiscais.append(
            ItemFiscal(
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
                valor_desconto=_reais(desc_efetivo),
                csosn_ou_cst=prod["csosn_ou_cst"],
                aliquota_icms=prod.get("aliquota_icms", 0.0),
                aliquota_pis=prod.get("aliquota_pis", 0.0),
                aliquota_cofins=prod.get("aliquota_cofins", 0.0),
                cst_ibs_cbs=prod.get("cst_ibs_cbs"),
                c_class_trib=prod.get("c_class_trib"),
                aliquota_ibs=prod.get("aliquota_ibs"),
                aliquota_cbs=prod.get("aliquota_cbs"),
            )
        )

    total_fiscal = totales.total + taxa_entrega_centavos
    pagamentos_fiscais = _montar_pagamentos_fiscais(pagamentos or [], total_fiscal)

    totais_dict = {
        "vProd": _reais(totales.subtotal),
        "vDesc": _reais(totales.desconto),
        "vOutro": _reais(totales.taxa_servico + taxa_entrega_centavos),
        "vNF": _reais(total_fiscal),
    }

    return PayloadNfe55(
        numero=numero,
        serie=serie,
        ambiente=ambiente,
        emitente=emitente,
        destinatario=destinatario,
        itens=itens_fiscais,
        pagamentos=pagamentos_fiscais,
        totais=totais_dict,
        contingencia=contingencia,
        modelo=55,
    )
