"""DANFE NFC-e térmico (80mm) — layout ESC/POS. Plano 08, item 5."""

from __future__ import annotations

from src.services import escpos_layout as lay


def danfe_nfce(
    emitente: dict,
    nota: dict,
    itens: list[dict],
    pagamentos: list[dict],
    totais: dict,
    chave_acesso: str,
    protocolo: str | None = None,
    url_qrcode: str | None = None,
    contingencia: bool = False,
    consumer_doc: str | None = None,
    codepage: str = "cp860",
) -> bytes:
    """Monta o DANFE NFC-e em bytes ESC/POS para impressora térmica 80mm.

    `nota`: {numero, serie, ambiente, emitida_em}
    `itens`: [{codigo, descricao, qtd, unidade, valor_unit, valor_total}]
    `pagamentos`: [{forma, valor, troco?}]
    `totais`: {vProd, vDesc, vOutro, vNF} em string reais
    """
    parts = [lay.inicializar(), lay.codigo_pagina(codepage)]

    # Cabeçalho do emitente
    parts.append(lay.centralizar(emitente.get("razao_social", "EMITENTE"), codepage))
    parts.append(lay.centralizar(f"CNPJ: {emitente.get('cnpj', '')}", codepage))
    parts.append(lay.centralizar(f"IE: {emitente.get('ie', '')}", codepage))
    ender = emitente.get("endereco", "")
    if ender:
        parts.append(lay.centralizar(ender, codepage))
    parts.append(lay.separador("=", codepage=codepage))
    parts.append(lay.centralizar("DANFE NFC-e", codepage))
    parts.append(lay.centralizar("Documento Auxiliar da NFC-e", codepage))
    parts.append(lay.separador("-", codepage=codepage))

    # Aviso de contingência
    if contingencia:
        parts.append(lay.negrito(True))
        parts.append(lay.centralizar("EMITIDA EM CONTINGÊNCIA", codepage))
        parts.append(lay.centralizar("PENDENTE DE TRANSMISSÃO", codepage))
        parts.append(lay.negrito(False))
        parts.append(lay.separador("-", codepage=codepage))

    # Homologação não tem valor fiscal (F-7)
    if nota.get("ambiente") == 2:
        parts.append(lay.negrito(True))
        parts.append(lay.centralizar("EMITIDO EM AMBIENTE DE HOMOLOGAÇÃO", codepage))
        parts.append(lay.centralizar("SEM VALOR FISCAL", codepage))
        parts.append(lay.negrito(False))
        parts.append(lay.separador("-", codepage=codepage))

    # Número, série, data
    parts.append(lay.linha(f"NFC-e: {nota.get('numero', '')}", f"Série: {nota.get('serie', '')}", codepage=codepage))
    parts.append(lay.linha_simples(f"Data: {nota.get('emitida_em', '')}", codepage))
    parts.append(lay.linha_simples(f"Ambiente: {'Produção' if nota.get('ambiente') == 1 else 'Homologação'}", codepage))
    parts.append(lay.separador("-", codepage=codepage))

    # Itens
    parts.append(lay.negrito(True))
    parts.append(lay.linha("COD", "DESCRICAO", largura=48, codepage=codepage))
    parts.append(lay.separador("-", codepage=codepage))
    parts.append(lay.negrito(False))
    for item in itens:
        parts.append(lay.linha_simples(item.get("descricao", "")[:48], codepage))
        parts.append(
            lay.linha(
                f"  {item.get('qtd', '1')} x {item.get('valor_unit', '0.00')}",
                item.get("valor_total", "0.00"),
                codepage=codepage,
            )
        )
    parts.append(lay.separador("-", codepage=codepage))

    # Totais
    parts.append(lay.linha("TOTAL PRODUTOS:", totais.get("vProd", "0.00"), codepage=codepage))
    if totais.get("vDesc") and totais["vDesc"] != "0.00":
        parts.append(lay.linha("DESCONTO:", totais["vDesc"], codepage=codepage))
    if totais.get("vOutro") and totais["vOutro"] != "0.00":
        parts.append(lay.linha("OUTRAS DESPESA:", totais["vOutro"], codepage=codepage))
    parts.append(lay.negrito(True))
    parts.append(lay.linha("TOTAL NFC-e:", totais.get("vNF", "0.00"), codepage=codepage))
    parts.append(lay.negrito(False))
    parts.append(lay.separador("=", codepage=codepage))

    # Pagamentos
    parts.append(lay.negrito(True))
    parts.append(lay.linha_simples("PAGAMENTOS:", codepage))
    parts.append(lay.negrito(False))
    for pg in pagamentos:
        forma = pg.get("forma", "").upper()
        parts.append(lay.linha(forma, pg.get("valor", "0.00"), codepage=codepage))
        if pg.get("troco") and pg["troco"] != "0.00":
            parts.append(lay.linha("  TROCO:", pg["troco"], codepage=codepage))
    parts.append(lay.separador("-", codepage=codepage))

    # Consumidor
    if consumer_doc:
        parts.append(lay.linha_simples(f"CPF/CNPJ: {consumer_doc}", codepage))

    # Chave de acesso em blocos de 4
    parts.append(lay.negrito(True))
    parts.append(lay.linha_simples("CHAVE DE ACESSO:", codepage))
    parts.append(lay.negrito(False))
    chave = (chave_acesso or "").replace(" ", "")
    grupos = [chave[i : i + 4] for i in range(0, len(chave), 4)]
    for inicio in range(0, len(grupos), 6):
        parts.append(lay.linha_simples(" ".join(grupos[inicio : inicio + 6]), codepage))
    if len(chave) == 44:  # Code128 legível da chave (F-7)
        parts.append(lay.codigo_barras(chave))
        parts.append(lay.alimentacao(1))
    parts.append(lay.separador("-", codepage=codepage))

    # Protocolo
    if protocolo:
        parts.append(lay.linha_simples(f"Protocolo: {protocolo}", codepage))
        parts.append(lay.linha_simples("Autorizada em: " + nota.get("emitida_em", ""), codepage))
    parts.append(lay.separador("-", codepage=codepage))

    # QR Code
    if url_qrcode:
        parts.append(lay.centralizar(" CONSULTAR NFC-e:", codepage))
        parts.append(lay.qr_code(url_qrcode))
        parts.append(lay.alimentacao(1))

    parts.append(lay.corte_parcial())
    parts.append(lay.alimentacao(3))
    return b"".join(parts)
