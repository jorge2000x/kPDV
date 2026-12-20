"""DANFE NF-e 55 em PDF A4 (fallback operacional p/ impressora não térmica, F-7).

Geração via QPdfWriter/QPainter — import preguiçoso do Qt (só roda com app).
Texto monoespaçado simples: emitente, destinatário, itens, totais, pagamentos,
chave em grupos de 4 e protocolo. O QR Code em PDF fica para evolução futura.
"""

from __future__ import annotations

from pathlib import Path


def gerar_danfe55_pdf(
    destino: str | Path,
    emitente: dict,
    cliente: dict,
    nota: dict,
    itens: list[dict],
    pagamentos: list[dict],
    totais: dict,
) -> Path:
    """Gera o PDF do DANFE NF-e 55 em ``destino`` e devolve o caminho."""
    from PySide6.QtGui import QFont, QPageSize, QPainter, QPdfWriter

    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    writer = QPdfWriter(str(destino))
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))

    painter = QPainter(writer)
    try:
        # QPdfWriter padrão: coordenadas em pontos (A4 = 595x842pt a 72dpi)
        fonte = QFont("Courier New", 10)
        fonte_negrito = QFont("Courier New", 12)
        fonte_negrito.setBold(True)
        margem_x = 40
        y = 50

        def linha(texto="", fonte_atual=None, passo=14):
            nonlocal y
            if y > 800:  # quebra de página
                writer.newPage()
                y = 50
            painter.setFont(fonte_atual or fonte)
            painter.drawText(margem_x, y, str(texto))
            y += passo

        linha(emitente.get("razao_social") or "EMITENTE", fonte_negrito, 20)
        linha(f"CNPJ: {emitente.get('cnpj', '')}   IE: {emitente.get('ie', '')}")
        if emitente.get("endereco"):
            linha(str(emitente["endereco"]))
        y += 12
        linha("DANFE — NF-e (modelo 55)", fonte_negrito, 20)
        if nota.get("ambiente") == 2:
            linha("EMITIDO EM AMBIENTE DE HOMOLOGAÇÃO — SEM VALOR FISCAL", fonte_negrito, 20)
        linha(
            f"Número: {nota.get('numero', '')}   Série: {nota.get('serie', '')}   "
            f"Emitida em: {nota.get('emitida_em', '')}   Protocolo: {nota.get('protocolo') or '-'}"
        )
        y += 12
        linha("DESTINATÁRIO", fonte_negrito, 18)
        linha(f"{cliente.get('nome', '')}  {cliente.get('cpf_cnpj', '')}")
        linha(
            f"{cliente.get('logradouro', '')} {cliente.get('numero', '')} - "
            f"{cliente.get('bairro', '')} - {cliente.get('municipio', '')}/{cliente.get('uf', '')}"
        )
        y += 12
        linha("ITENS", fonte_negrito, 18)
        for item in itens:
            linha(f"{item.get('codigo', '')}  {(item.get('descricao') or '')[:44]}")
            linha(f"   {item.get('qtd', '')} x {item.get('valor_unit', '0.00')} = {item.get('valor_total', '0.00')}")
        y += 12
        linha(f"TOTAL PRODUTOS: {totais.get('vProd', '0.00')}")
        if totais.get("vDesc") and totais["vDesc"] != "0.00":
            linha(f"DESCONTO: {totais['vDesc']}")
        if totais.get("vOutro") and totais["vOutro"] != "0.00":
            linha(f"OUTRAS DESPESAS: {totais['vOutro']}")
        linha(f"TOTAL NF-e: {totais.get('vNF', '0.00')}", fonte_negrito, 22)
        linha("PAGAMENTOS", fonte_negrito, 18)
        for pg in pagamentos:
            linha(f"{str(pg.get('forma', '')).upper()}: {pg.get('valor', '0.00')}")
        y += 12
        chave = (nota.get("chave_acesso") or "").replace(" ", "")
        linha("CHAVE DE ACESSO", fonte_negrito, 18)
        grupos = [chave[i : i + 4] for i in range(0, len(chave), 4)]
        linha(" ".join(grupos))
    finally:
        painter.end()
    return destino
