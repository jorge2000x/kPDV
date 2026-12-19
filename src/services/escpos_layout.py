"""Layout ESC/POS puro — gera bytes testáveis sem impressora.

Referência: docs/plans/07-impressao-escpos.md.
Largura padrão: 48 colunas (fonte A, bobina 80 mm).
Codificação: CP860 por padrão (impressoras BR); configurável.
"""

from __future__ import annotations

# Comandos ESC/POS
ESC = b"\x1b"
GS = b"\x1d"
LF = b"\n"
CR = b"\r"

# Alinhamento
ALIGN_LEFT = 0
ALIGN_CENTER = 1
ALIGN_RIGHT = 2

# Tamanhos de fonte
FONT_A = 0
FONT_B = 1


def inicializar() -> bytes:
    """ESC @ — inicializa a impressora."""
    return ESC + b"@"


def negrito(ativo: bool) -> bytes:
    """ESC E n — negrito ligado/desligado."""
    return ESC + b"E" + (b"\x01" if ativo else b"\x00")


def tamanho(largura: int, altura: int) -> bytes:
    """GS ! n — tamanho do caractere (largura-1, altura-1 em cada nibble)."""
    n = ((largura - 1) << 4) | (altura - 1)
    return GS + b"!" + bytes([n])


def alinhar(modo: int) -> bytes:
    """ESC a n — alinhamento (0=esq, 1=centro, 2=dir)."""
    return ESC + b"a" + bytes([modo])


def selecionar_fonte(fonte: int) -> bytes:
    """ESC M n — fonte A (0) ou B (1)."""
    return ESC + b"M" + bytes([fonte])


# Mapeamento codepage Python → código ESC/POS (ESC t n)
_CODEPAGE_ESC_POS = {
    "cp437": 0,   # USA
    "cp850": 2,   # Multilingual
    "cp860": 16,  # Portuguese
}


def codigo_pagina(codepage: str = "cp860") -> bytes:
    """ESC t n — seleciona página de código ESC/POS a partir do nome Python."""
    codigo = _CODEPAGE_ESC_POS.get(codepage, 16)  # padrão cp860
    return ESC + b"t" + bytes([codigo])


def corte_parcial() -> bytes:
    """GS V 1 — corte parcial (fedEx)."""
    return GS + b"V" + b"\x01"


def alimentacao(linhas: int = 3) -> bytes:
    """Avança N linhas."""
    return LF * linhas


def abrir_gaveta(pulso_curto_ms: int = 50, pulso_longo_ms: int = 500) -> bytes:
    """ESC p — aciona a gaveta de dinheiro conectada à impressora.

    ``pulso_curto_ms``: tempo do primeiro pulso (padrão 50ms).
    ``pulso_longo_ms``: tempo do segundo pulso (padrão 500ms).
    A gaveta abre quando recebe dois pulsos.
    """
    # ESC p m t1 t2 — m=0 (pulso 1), t1=t2 em unidades de 2ms
    t1 = max(1, pulso_curto_ms // 2)
    t2 = max(1, pulso_longo_ms // 2)
    return ESC + b"p" + b"\x00" + bytes([t1, t2])


def codigo_barras(texto: str, altura: int = 60) -> bytes:
    """Código de barras Code128 (GS k 73) — usado na chave do DANFE (F-7)."""
    dados = texto.encode("ascii", errors="ignore")
    return GS + b"h" + bytes([altura]) + GS + b"k" + bytes([73, len(dados)]) + dados


def qr_code(dados: str, tamanho_modulo: int = 4) -> bytes:
    """Gera QR Code ESC/POS (GS ( k). ``dados`` é a URL/string a codificar."""
    payload = dados.encode("utf-8")
    # Modelo 2
    modelo = GS + b"(k" + bytes([4, 0, 49, 65, 2, 0, 1])
    # Tamanho do módulo (1–16)
    tam = GS + b"(k" + bytes([3, 0, 49, 67, tamanho_modulo])
    # Armazenar dados
    pL = len(payload) + 3
    pH = pL >> 8
    pL = pL & 0xFF
    store = GS + b"(k" + bytes([pL, pH, 49, 80, 48]) + payload
    # Imprimir
    print_cmd = GS + b"(k" + bytes([3, 0, 49, 81, 48])
    return modelo + tam + store + print_cmd


def texto(s: str, codepage: str = "cp860") -> bytes:
    """Codifica texto para a página de código da impressora."""
    return s.encode(codepage, errors="replace")


def linha(esq: str, dir: str, largura: int = 48, codepage: str = "cp860") -> bytes:
    """Linha com texto à esquerda e direita (ex.: item ... preço)."""
    esq_b = texto(esq, codepage)
    dir_b = texto(dir, codepage)
    espaço = largura - len(esq_b) - len(dir_b)
    espaço = max(espaço, 1)
    return esq_b + b" " * espaço + dir_b + LF


def linha_simples(s: str, codepage: str = "cp860") -> bytes:
    return texto(s, codepage) + LF


def separador(caractere: str = "-", largura: int = 48, codepage: str = "cp860") -> bytes:
    return texto(caractere * largura, codepage) + LF


def centralizar(s: str, codepage: str = "cp860") -> bytes:
    return alinhar(ALIGN_CENTER) + texto(s, codepage) + LF + alinhar(ALIGN_LEFT)


# ---------- Comandas de produção ----------

def comanda_cabecalho(mesa_ou_balcao: str, horario: str, garcom: str = "",
                      via: int = 1, codepage: str = "cp860", kot_numero: int = 0,
                      estacao: str = "", ticket: str = "", qtd_itens: int = 0,
                      reimpressao: int = 0) -> bytes:
    """Cabeçalho do KOT (F-048): mesa em fonte dupla-altura, nº KOT da estação/dia."""
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(centralizar("COMANDA" + (f" — {via}ª VIA" if via > 1 else ""), codepage))
    if reimpressao > 0:
        parts.append(negrito(True))
        parts.append(centralizar(f"REIMPRESSÃO Nº {reimpressao}", codepage))
        parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(tamanho(1, 2))  # altura dupla para a mesa/comanda
    parts.append(linha_simples(f"Mesa: {mesa_ou_balcao}", codepage))
    parts.append(tamanho(1, 1))
    if ticket:
        parts.append(linha_simples(f"Comanda: {ticket}", codepage))
    if garcom:
        parts.append(linha_simples(f"Garçom: {garcom}", codepage))
    parts.append(linha_simples(f"Hora: {horario}", codepage))
    if qtd_itens:
        parts.append(linha_simples(f"Itens: {qtd_itens}", codepage))
    if kot_numero:
        rotulo = f"KOT {estacao.upper()} Nº {kot_numero:04d}" if estacao else f"KOT Nº {kot_numero:04d}"
        parts.append(linha_simples(rotulo, codepage))
    parts.append(separador("-", codepage=codepage))
    return b"".join(parts)


def montar_kot(mesa_ou_balcao: str, horario: str, itens: list[dict],
               garcom: str = "", ticket: str = "", kot_numero: int = 0,
               estacao: str = "cozinha", reimpressao: int = 0,
               codepage: str = "cp860") -> bytes:
    """KOT completo (cabeçalho F-048 + itens + rodapé) pronto para a fila.

    ``itens``: dicts ``{quantidade, produto|nome, observacao, adicionais}``
    (adicionais como dicts ``{nome, preco_centavos}`` ou tuplas ``(nome, preco)``).
    """
    parts = [comanda_cabecalho(
        mesa_ou_balcao, horario, garcom=garcom, codepage=codepage,
        kot_numero=kot_numero, estacao=estacao, ticket=ticket,
        qtd_itens=len(itens), reimpressao=reimpressao,
    )]
    for item in itens:
        adicionais = []
        for adv in item.get("adicionais") or []:
            if isinstance(adv, dict):
                adicionais.append((adv.get("nome", ""), adv.get("preco_centavos", 0)))
            else:
                adicionais.append((adv[0], adv[1]))
        parts.append(comanda_item(
            str(item.get("quantidade", item.get("qtd", 1))),
            item.get("produto") or item.get("nome", ""),
            observacao=item.get("observacao") or "",
            adicionais=adicionais,
            codepage=codepage,
        ))
    parts.append(comanda_rodape(codepage))
    return b"".join(parts)


def comanda_item(quantidade: str, nome: str, observacao: str = "",
                 adicionais: list[tuple[str, int]] | None = None,
                 cancelado: bool = False, codepage: str = "cp860") -> bytes:
    """Um item da comanda. Quantidade em fonte grande, adicionais indentados."""
    parts = []
    if cancelado:
        parts.append(negrito(True))
        parts.append(centralizar("*** CANCELADO ***", codepage))
        parts.append(negrito(False))
    # Quantidade em fonte grande
    parts.append(tamanho(2, 2))
    parts.append(linha_simples(f"{quantidade}x", codepage))
    parts.append(tamanho(1, 1))
    parts.append(linha_simples(nome.upper(), codepage))
    if adicionais:
        parts.append(negrito(True))
        for adv_nome, _adv_preco in adicionais:
            parts.append(linha_simples(f"  + {adv_nome}", codepage))
        parts.append(negrito(False))
    if observacao:
        parts.append(negrito(True))
        parts.append(linha_simples(f"  OBS: {observacao.upper()}", codepage))
        parts.append(negrito(False))
    parts.append(alimentacao(1))
    return b"".join(parts)


def comanda_rodape(codepage: str = "cp860", reimpressao: int = 0) -> bytes:
    parts = [separador("=", codepage=codepage)]
    if reimpressao > 0:
        parts.append(centralizar(f"REIMPRESSÃO Nº {reimpressao}", codepage))
    parts.append(corte_parcial())
    parts.append(alimentacao(2))
    return b"".join(parts)


# ---------- Relatório X/Z de caixa ----------

def relatorio_x(titulo: str, linhas: list[tuple[str, str]],
                codepage: str = "cp860") -> bytes:
    """Gera relatório X/Z de fechamento de caixa.

    `linhas`: lista de tuplas (label, valor) já formatadas.
    """
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(centralizar(titulo, codepage))
    parts.append(separador("=", codepage=codepage))
    for label, valor in linhas:
        parts.append(linha_simples(f"{label}: {valor}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)


# ---------- Fase 1: Salão e Cozinha ----------

def ticket_cancelamento_cozinha(mesa: str, pedido_id: int, item_nome: str,
                                 quantidade: str, motivo: str, usuario: str,
                                 codepage: str = "cp860") -> bytes:
    """Ticket de cancelamento de item já enviado à cozinha."""
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(negrito(True))
    parts.append(tamanho(2, 2))
    parts.append(centralizar("*** CANCELADO ***", codepage))
    parts.append(tamanho(1, 1))
    parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(linha_simples(f"Mesa: {mesa}", codepage))
    parts.append(linha_simples(f"Pedido: #{pedido_id}", codepage))
    parts.append(separador("-", codepage=codepage))
    parts.append(linha_simples(f"{quantidade}x {item_nome.upper()}", codepage))
    parts.append(linha_simples(f"Motivo: {motivo}", codepage))
    parts.append(linha_simples(f"Operador: {usuario}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)


def ticket_transferencia_cozinha(mesa_origem: str, mesa_destino: str,
                                  pedido_id: int, codepage: str = "cp860") -> bytes:
    """Avisa a cozinha que a mesa foi transferida."""
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(negrito(True))
    parts.append(centralizar("TRANSFERÊNCIA DE MESA", codepage))
    parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(linha_simples(f"De: Mesa {mesa_origem}", codepage))
    parts.append(linha_simples(f"Para: Mesa {mesa_destino}", codepage))
    parts.append(linha_simples(f"Pedido: #{pedido_id}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)


def conferencia_mesa(emitente_nome: str, mesa: str, pedido_id: int,
                     itens: list[tuple[str, str, str]],
                     total_sem_taxa: str, total_com_taxa: str,
                     valor_por_pessoa: str, pessoas: int,
                     codepage: str = "cp860", reimpressao: int = 0) -> bytes:
    """Pré-conta da mesa — NÃO É DOCUMENTO FISCAL."""
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(centralizar(emitente_nome, codepage))
    parts.append(centralizar("PRÉ-CONTA", codepage))
    parts.append(negrito(True))
    parts.append(centralizar("NAO E DOCUMENTO FISCAL", codepage))
    parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(linha_simples(f"Mesa: {mesa}  Pedido: #{pedido_id}", codepage))
    parts.append(separador("-", codepage=codepage))
    for qtd, nome, valor in itens:
        parts.append(linha_simples(f"{qtd}x {nome}", codepage))
        parts.append(linha_simples(f"    {valor}", codepage))
    parts.append(separador("-", codepage=codepage))
    parts.append(linha_simples(f"Subtotal: {total_sem_taxa}", codepage))
    parts.append(linha_simples(f"Total (com 10%): {total_com_taxa}", codepage))
    if pessoas > 1:
        parts.append(linha_simples(f"Por pessoa ({pessoas}x): {valor_por_pessoa}", codepage))
    if reimpressao > 0:
        parts.append(centralizar(f"REIMPRESSÃO Nº {reimpressao}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)


def recibo_fechamento(emitente_nome: str, pedido_id: int,
                      itens: list[tuple[str, str, str]],
                      pagamentos: list[tuple[str, str]],
                      troco: str, total: str,
                      codepage: str = "cp860", reimpressao: int = 0,
                      ajuste_arredondamento: str = "") -> bytes:
    """Recibo térmico simples do fechamento (V-4) — NÃO É DOCUMENTO FISCAL."""
    parts = [inicializar(), codigo_pagina(codepage)]
    parts.append(centralizar(emitente_nome, codepage))
    parts.append(centralizar("RECIBO", codepage))
    parts.append(negrito(True))
    parts.append(centralizar("NAO E DOCUMENTO FISCAL", codepage))
    parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(linha_simples(f"Pedido: #{pedido_id}", codepage))
    parts.append(separador("-", codepage=codepage))
    for qtd, nome, valor in itens:
        parts.append(linha_simples(f"{qtd}x {nome}", codepage))
        parts.append(linha_simples(f"    {valor}", codepage))
    parts.append(separador("-", codepage=codepage))
    for forma, valor in pagamentos:
        parts.append(linha(f"Pagto {forma}", valor, codepage=codepage))
    parts.append(linha_simples(f"Troco: {troco}", codepage))
    if ajuste_arredondamento:
        parts.append(linha_simples(f"Ajuste arredondamento: {ajuste_arredondamento}", codepage))
    parts.append(negrito(True))
    parts.append(linha_simples(f"TOTAL: {total}", codepage))
    parts.append(negrito(False))
    if reimpressao > 0:
        parts.append(centralizar(f"REIMPRESSÃO Nº {reimpressao}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)


# ---------- Fase 2: Relatório X/Z completo ----------

def relatorio_turno_xz(
    emitente_nome: str,
    turno_id: int,
    aberto_em: str,
    fechado_em: str | None,
    operador: str,
    valor_inicial: str,
    vendas_por_forma: list[tuple[str, str]],  # [(forma, valor)]
    suprimentos: str,
    sangrias: str,
    dinheiro_esperado: str,
    dinheiro_contado: str | None = None,
    diferencas: list[tuple[str, str]] | None = None,  # [(forma, diferenca)]
    cancelamentos: int = 0,
    descontos: str = "R$ 0,00",
    tipo: str = "X",
    codepage: str = "cp860",
) -> bytes:
    """Gera relatório X (leitura parcial) ou Z (fechamento definitivo).

    `vendas_por_forma`: lista de (forma, valor_formatado)
    `diferencas`: lista de (forma, diferenca_formatada) para relatório Z
    `tipo`: 'X' (parcial) ou 'Z' (definitivo)
    """
    parts = [inicializar(), codigo_pagina(codepage)]
    titulo = f"RELATÓRIO {tipo} — FECHAMENTO DE CAIXA"
    if tipo == "Z":
        titulo += " (DEFINITIVO)"
    parts.append(centralizar(emitente_nome, codepage))
    parts.append(negrito(True))
    parts.append(centralizar(titulo, codepage))
    parts.append(negrito(False))
    parts.append(separador("=", codepage=codepage))
    parts.append(linha_simples(f"Turno: #{turno_id}", codepage))
    parts.append(linha_simples(f"Aberto em: {aberto_em}", codepage))
    if fechado_em:
        parts.append(linha_simples(f"Fechado em: {fechado_em}", codepage))
    parts.append(linha_simples(f"Operador: {operador}", codepage))
    parts.append(linha_simples(f"Valor inicial: {valor_inicial}", codepage))
    parts.append(separador("-", codepage=codepage))
    parts.append(negrito(True))
    parts.append(linha_simples("VENDAS POR FORMA:", codepage))
    parts.append(negrito(False))
    for forma, valor in vendas_por_forma:
        parts.append(linha_simples(f"  {forma}: {valor}", codepage))
    parts.append(linha_simples(f"Suprimentos: {suprimentos}", codepage))
    parts.append(linha_simples(f"Sangrias: {sangrias}", codepage))
    parts.append(separador("-", codepage=codepage))
    parts.append(linha_simples(f"Dinheiro esperado: {dinheiro_esperado}", codepage))
    if tipo == "Z" and dinheiro_contado is not None:
        parts.append(linha_simples(f"Dinheiro contado: {dinheiro_contado}", codepage))
    if cancelamentos > 0:
        parts.append(linha_simples(f"Cancelamentos: {cancelamentos}", codepage))
    if descontos != "R$ 0,00":
        parts.append(linha_simples(f"Descontos: {descontos}", codepage))
    if tipo == "Z" and diferencas:
        parts.append(separador("-", codepage=codepage))
        parts.append(negrito(True))
        parts.append(linha_simples("CONFERÊNCIA POR FORMA:", codepage))
        parts.append(negrito(False))
        for forma, dif in diferencas:
            parts.append(linha_simples(f"  {forma}: {dif}", codepage))
    parts.append(separador("=", codepage=codepage))
    parts.append(alimentacao(2))
    return b"".join(parts)
