"""Parâmetros de configuração gravados pela tela: allowlist de chaves e faixa de valor por chave.

Chave fora da lista é recusada: a tela não grava parâmetro arbitrário no banco.
"""

from __future__ import annotations

from src.domain.erros import ValidationError

FLAGS = frozenset(
    {
        "caixa_cego_ativo",
        "emitir_nfce_automatico",
        "ibs_cbs_obrigatorio",
        "kot_por_item",
        "qr_versao3",
        "terminal_mostrar_taxa_padrao",
    }
)
PERCENTUAIS = frozenset({"taxa_servico_percentual", "desconto_grande_percentual"})  # inteiro 0..100
INTEIROS_NAO_NEGATIVOS = frozenset(
    {
        "alerta_diferenca_caixa_centavos",
        "bloqueio_tela_minutos",
        "intervalo_reenvio_contingencia_s",
        "janela_cancelamento_nfce_min",
        "limite_cpf_obrigatorio_centavos",
        "prazo_transmissao_contingencia_h",
    }
)
TROCO_REDONDO = frozenset({"troco_redondo_centavos"})  # 0, 5 ou 10 centavos
TEXTOS = frozenset({"estacao_padrao", "terminal_fuso_horario"})  # texto curto livre

CHAVES_PERMITIDAS = FLAGS | PERCENTUAIS | INTEIROS_NAO_NEGATIVOS | TROCO_REDONDO | TEXTOS


def validar_parametro(chave: str, valor: str) -> str:
    """Valor normalizado para gravar; lança ValidationError se a chave ou o valor forem inválidos."""
    if chave not in CHAVES_PERMITIDAS:
        raise ValidationError(f"parâmetro desconhecido: {chave!r}")
    bruto = (valor or "").strip()
    if chave in FLAGS:
        if bruto not in ("0", "1"):
            raise ValidationError(f"{chave} deve ser 0 ou 1")
        return bruto
    if chave in TEXTOS:
        if len(bruto) > 64:
            raise ValidationError(f"{chave}: máximo de 64 caracteres")
        return bruto
    try:
        inteiro = int(bruto)
    except ValueError:
        raise ValidationError(f"valor inválido para {chave}: {valor!r}") from None
    if chave in PERCENTUAIS and not 0 <= inteiro <= 100:
        raise ValidationError(f"{chave} deve estar entre 0 e 100")
    if chave in TROCO_REDONDO and inteiro not in (0, 5, 10):
        raise ValidationError("troco_redondo_centavos deve ser 0, 5 ou 10")
    if (chave in INTEIROS_NAO_NEGATIVOS) and inteiro < 0:
        raise ValidationError(f"{chave} não pode ser negativo")
    return str(inteiro)
