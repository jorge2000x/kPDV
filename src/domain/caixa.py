"""Resumo do turno de caixa — função pura, tudo em centavos (int)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class ResumoCaixa:
    valor_inicial: int = 0
    vendas_dinheiro_bruto: int = 0
    troco_dado: int = 0
    vendas_cartao: int = 0
    vendas_pix: int = 0
    vendas_vr: int = 0
    suprimentos: int = 0
    sangrias: int = 0
    descontos: int = 0
    acrescimo_centavos: int = 0
    notas_emitidas: int = 0
    notas_contingencia: int = 0
    notas_canceladas: int = 0
    pedidos_cancelados: int = 0

    @property
    def vendas_dinheiro_liquido(self) -> int:
        return self.vendas_dinheiro_bruto - self.troco_dado

    @property
    def dinheiro_esperado(self) -> int:
        return (
            self.valor_inicial
            + self.vendas_dinheiro_liquido
            + self.suprimentos
            - self.sangrias
        )

    @property
    def total_cartera(self) -> int:
        return self.vendas_cartao

    @property
    def taxas_servico(self) -> int:
        """Alias para acrescimo_centavos (taxa de serviço é registrada como/acréscimo)."""
        return self.acrescimo_centavos

    def diferenca(self, contado: int) -> int:
        """contado − esperado. Positiva = sobra, negativa = falta."""
        return contado - self.dinheiro_esperado


def resumir(
    valor_inicial: int,
    pagamentos: list[dict],
    movements: list[dict],
    pedidos: list[dict],
    notas: list[dict],
) -> ResumoCaixa:
    """Consolida os dados brutos do turno em um ResumoCaixa.

    `pagamentos`: linhas de `pagamentos` joined com `pedidos` do turno.
    `movements`: linhas de `caixa_movimentos` do turno.
    `pedidos`: linhas de `pedidos` do turno.
    `notas`: linhas de `notas_fiscais` vinculadas aos pedidos do turno.
    """
    r = ResumoCaixa(valor_inicial=valor_inicial)

    for p in pagamentos:
        forma = p["forma"]
        valor = p["valor_centavos"]
        troco = p.get("troco_centavos") or 0
        if forma == "dinheiro":
            r.vendas_dinheiro_bruto += valor
            r.troco_dado += troco
        elif forma in ("credito", "debito"):
            r.vendas_cartao += valor
        elif forma == "pix":
            r.vendas_pix += valor
        elif forma == "vr":
            r.vendas_vr += valor

    for m in movements:
        if m["tipo"] == "suprimento":
            r.suprimentos += m["valor_centavos"]
        elif m["tipo"] == "sangria":
            r.sangrias += m["valor_centavos"]

    for p in pedidos:
        r.descontos += p.get("desconto_centavos") or 0
        r.acrescimo_centavos += p.get("acrescimo_centavos") or 0
        if p["status"] == "cancelado":
            r.pedidos_cancelados += 1

    for n in notas:
        if n["status"] == "autorizada":
            r.notas_emitidas += 1
        elif n["status"] == "contingencia":
            r.notas_contingencia += 1
        elif n["status"] == "cancelada":
            r.notas_canceladas += 1

    return r
