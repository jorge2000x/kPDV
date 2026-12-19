"""Dicionário de rejeições SEFAZ mais comuns -> ação operacional (M5/F-4).

A mensagem crua da SEFAZ continua sendo a fonte da verdade; aqui só
acrescentamos a orientação de correção para os códigos recorrentes de
cadastro fiscal. Código fora do dicionário mantém a mensagem original.
"""

from __future__ import annotations

# cStat -> (descrição curta, ação sugerida ao operador)
CODIGOS: dict[str, tuple[str, str]] = {
    "204": ("Duplicidade de NF-e", "consultar a nota pela chave antes de reemitir"),
    "215": ("Falha no schema XML", "conferir o cadastro fiscal do produto/emitente"),
    "216": ("Chave de acesso divergente", "verificar os dados da nota (número/série/CNPJ)"),
    "219": ("Numeração maior que a última autorizada", "reenviar as contingências em ordem antes de emitir novas"),
    "225": ("Falha no schema XML", "conferir o cadastro fiscal do produto/emitente"),
    "226": ("UF do emitente divergente", "conferir a UF do emitente no cadastro da loja"),
    "229": ("IE do emitente não cadastrada", "conferir a Inscrição Estadual do emitente"),
    "230": ("IE do emitente não habilitada", "regularizar a IE do emitente junto à SEFAZ"),
    "236": ("Divergência vProd × qCom×vUnCom", "conferir preços e quantidades dos itens"),
    "240": ("Divergência no total", "conferir desconto e taxa de serviço"),
    "245": ("CFOP inexistente", "corrigir o CFOP do produto"),
    "246": ("CFOP incompatível com a UF do emitente", "corrigir o CFOP conforme a operação"),
    "249": ("CST/CSOSN incompatível", "conferir CST/CSOSN e regime tributário do produto"),
    "255": ("CFOP incompatível com a operação", "corrigir o CFOP do produto"),
    "256": ("CFOP incompatível com a UF do destinatário", "conferir CFOP para operação interestadual"),
    "539": ("Duplicidade de NF-e", "consultar a nota pela chave antes de reemitir"),
    "610": ("Rejeição por grupo de imposto", "conferir ICMS/PIS/COFINS do produto"),
}


def traduzir_rejeicao(cstat: str | None, motivo_sefaz: str = "") -> str:
    """Mensagem operacional acionável para um cStat (ou a mensagem crua)."""
    codigo = (cstat or "").strip()
    if codigo in CODIGOS:
        descricao, acao = CODIGOS[codigo]
        base = motivo_sefaz.strip() or descricao
        return f"{base} [ação: {acao}]"
    return motivo_sefaz.strip() or "Rejeição SEFAZ sem detalhe"


def enriquecer_motivo(cstat: str | None, motivo_sefaz: str = "") -> str:
    """Anexa a orientação da operação à mensagem gravada no banco."""
    return traduzir_rejeicao(cstat, motivo_sefaz)
