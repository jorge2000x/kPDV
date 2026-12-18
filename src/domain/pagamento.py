"""Validação de pagamentos — funções puras, tudo em centavos (int)."""

from __future__ import annotations

from dataclasses import dataclass, field

from src.domain.erros import RegraDeNegocioError

TPAG = {
    "dinheiro": "01",
    "credito": "03",
    "debito": "04",
    "pix": "17",
    "vr": "10",
}


@dataclass
class Pagamento:
    forma: str  # chave de TPAG
    valor: int  # centavos
    bandeira: str | None = None
    autorizacao: str | None = None

    def __post_init__(self):
        if self.forma not in TPAG:
            raise RegraDeNegocioError(f"forma de pagamento inválida: {self.forma!r}")
        if self.valor <= 0:
            raise RegraDeNegocioError("valor do pagamento deve ser positivo")


@dataclass
class ResultadoPagamento:
    restante: int = 0
    troco: int = 0
    erros: list[str] = field(default_factory=list)

    @property
    def quitado(self) -> bool:
        return self.restante == 0 and not self.erros


def validar(pagamentos: list[Pagamento], total: int) -> ResultadoPagamento:
    """Valida lista de pagamentos contra o total.

    - restante = total − Σ valor (deve chegar a 0)
    - troco só existe se houver dinheiro e Σ valor > total
    - troco ≤ valor pago em dinheiro (não se dá troco de cartão/Pix)
    - cartão/Pix não pode exceder o restante
    """
    erros: list[str] = []
    if total < 0:
        return ResultadoPagamento(erros=["total negativo"])
    if not pagamentos:
        return ResultadoPagamento(restante=total, erros=["nenhum pagamento informado"])

    soma = sum(p.valor for p in pagamentos)
    resto = total - soma

    # Cartões/Pix não podem exceder o restante (exceto o último que pode ser dinheiro com troco).
    acumular = 0
    for i, p in enumerate(pagamentos):
        acumular += p.valor
        if p.forma != "dinheiro" and acumular > total:
            erros.append(
                f"{p.forma} excede o total da conta "
                f"({acumular} > {total}); troco só é possível com dinheiro"
            )

    troco = 0
    if soma > total:
        valor_dinheiro = sum(p.valor for p in pagamentos if p.forma == "dinheiro")
        if valor_dinheiro == 0:
            erros.append("troco só pode ser dado em pagamento em dinheiro")
        else:
            troco = soma - total
            if troco > valor_dinheiro:
                erros.append(
                    f"troco ({troco}) maior que o valor em dinheiro ({valor_dinheiro})"
                )
        resto = 0  # com troco, a conta está quitada

    return ResultadoPagamento(restante=max(resto, 0), troco=troco, erros=erros)


def dividir_igualmente(total: int, n: int) -> list[int]:
    """Divide o total em n parcelas que somam exatamente o total.
    Sobras de centavos ficam nas primeiras parcelas."""
    if n <= 0:
        raise RegraDeNegocioError("n deve ser positivo")
    base, resto = divmod(total, n)
    return [base + 1 if i < resto else base for i in range(n)]
