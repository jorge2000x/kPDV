"""Validação de pagamentos — funções puras, tudo em centavos (int)."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.domain.erros import RegraDeNegocioError

TPAG = {
    "dinheiro": "01",
    "credito": "03",
    "debito": "04",
    "pix": "17",  # PIX dinâmico (exige grupo <card> com e2e na autorização)
    "pix_estatico": "20",  # PIX estático (QR reutilizável, sem <card>)
    "vr": "10",
}

# Bandeira (texto do PDV) -> tBand numérico do grupo <card>
TBAND_POR_NOME = {
    "visa": "01",
    "mastercard": "02",
    "master": "02",
    "amex": "03",
    "american express": "03",
    "sorocao": "04",
    "diners": "05",
    "elo": "06",
    "hipercard": "08",
    "hiper": "08",
    "aura": "09",
    "cabal": "10",
}


@dataclass
class Pagamento:
    forma: str  # chave de TPAG
    valor: int  # centavos
    bandeira: str | None = None
    autorizacao: str | None = None
    parcelas: int = 1  # cartão manual (P-3): 1–12, sem juros neste escopo
    contactless: bool = False  # aproximação (cartão manual, M4)
    instituicao_cnpj: str | None = None  # CNPJ da instituição de pagamento (<card>)

    def __post_init__(self):
        if self.forma not in TPAG:
            raise RegraDeNegocioError(f"forma de pagamento inválida: {self.forma!r}")
        if self.valor <= 0:
            raise RegraDeNegocioError("valor do pagamento deve ser positivo")
        if not isinstance(self.parcelas, int) or isinstance(self.parcelas, bool) or not (1 <= self.parcelas <= 12):
            raise RegraDeNegocioError("parcelas deve ser inteiro entre 1 e 12")


def aplicar_troco_redondo(troco_centavos: int, multiplo_centavos: int) -> tuple[int, int]:
    """Troco redondo para cima (F-068): retorna ``(troco_final, ajuste)``.

    Ex.: troco 342 com múltiplo 10 -> (350, 8). Sem múltiplo (0) ou sem
    troco, devolve o troco exato e ajuste 0. O ajuste é visível no recibo.
    """
    if multiplo_centavos <= 0 or troco_centavos <= 0:
        return max(troco_centavos, 0), 0
    resto = troco_centavos % multiplo_centavos
    if resto == 0:
        return troco_centavos, 0
    final = troco_centavos + (multiplo_centavos - resto)
    return final, final - troco_centavos


@dataclass
class ResultadoPagamento:
    restante: int = 0
    troco: int = 0
    erros: list[str] = field(default_factory=list)
    troco_ajuste: int = 0  # diferença do troco redondo (visível no recibo)

    @property
    def quitado(self) -> bool:
        return self.restante == 0 and not self.erros


def validar(pagamentos: list[Pagamento], total: int) -> ResultadoPagamento:
    """Valida lista de pagamentos contra o total.

    Regras:
    - restante = total − Σ valor (deve chegar a 0 para quitar)
    - troco só existe se houver dinheiro e Σ valor > total
    - troco ≤ valor pago em dinheiro (não se dá troco de cartão/Pix)
    - cada pagamento não-dinheiro não pode exceder o restante na hora em que é applied
    """
    erros: list[str] = []
    if total < 0:
        return ResultadoPagamento(erros=["total negativo"])
    if not pagamentos:
        return ResultadoPagamento(restante=total, erros=["nenhum pagamento informado"])

    soma = sum(p.valor for p in pagamentos)

    # Verifica se cada pagamento não-dinheiro respeitou o restante na hora
    restante_acumulado = total
    for p in pagamentos:
        if p.forma != "dinheiro" and p.valor > restante_acumulado:
            erros.append(
                f"{p.forma} de {p.valor} excede o restante de {restante_acumulado}; troco só é possível com dinheiro"
            )
        restante_acumulado -= p.valor

    troco = 0
    restante = total - soma
    if soma > total:
        valor_dinheiro = sum(p.valor for p in pagamentos if p.forma == "dinheiro")
        if valor_dinheiro == 0:
            erros.append("troco só pode ser dado em pagamento em dinheiro")
        else:
            troco = soma - total
            if troco > valor_dinheiro:
                erros.append(f"troco ({troco}) maior que o valor em dinheiro ({valor_dinheiro})")
        # Com troco, a conta está quitada (restante = 0) mesmo que soma > total
        restante = 0

    return ResultadoPagamento(restante=max(restante, 0), troco=troco, erros=erros)


def dividir_igualmente(total: int, n: int) -> list[int]:
    """Divide o total em n parcelas que somam exatamente o total.
    Sobras de centavos ficam nas primeiras parcelas."""
    if n <= 0:
        raise RegraDeNegocioError("n deve ser positivo")
    base, resto = divmod(total, n)
    return [base + 1 if i < resto else base for i in range(n)]


def calcular_troco(total_centavos: int, pagamentos: list[tuple[str, int]], multiplo_centavos: int = 0) -> int:
    """Troco da venda: só o dinheiro entregue excedente gera troco.

    ``pagamentos`` é a lista ``(forma, valor_centavos)``. Com troco redondo
    (``multiplo_centavos``), arredonda para cima (F-068).
    """
    dinheiro = sum(valor for forma, valor in pagamentos if forma == "dinheiro")
    outros = sum(valor for forma, valor in pagamentos if forma != "dinheiro")
    if outros > total_centavos:
        return 0
    bruto = max(0, dinheiro - (total_centavos - outros))
    final, _ajuste = aplicar_troco_redondo(bruto, multiplo_centavos)
    return final
