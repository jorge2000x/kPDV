"""Exportação de XMLs para o contador (zip + resumo CSV). Plano 13."""

from __future__ import annotations

import csv
import io
import sqlite3
import zipfile
from pathlib import Path

from src import config


def exportar_mes(conn: sqlite3.Connection, ano_mes: str,
                  diretorio_saida: Path | None = None) -> Path:
    """Exporta XMLs autorizados/cancelados do mês + resumo CSV em um .zip.

    `ano_mes` no formato 'AAAA-MM' (ex.: '2026-12').
    """
    diretorio_saida = diretorio_saida or (config.data_dir() / "exportacoes")
    diretorio_saida.mkdir(parents=True, exist_ok=True)
    xml_dir = config.data_dir() / "xml" / ano_mes

    rows = conn.execute(
        """SELECT n.numero, n.serie, n.chave_acesso, n.status,
                  n.caminho_xml, n.cancelada_em, n.emitida_em,
                  p.total_centavos
           FROM notas_fiscais n
           LEFT JOIN pedidos p ON p.id = n.pedido_id
           WHERE substr(n.emitida_em, 1, 7) = ?
           ORDER BY n.numero""",
        (ano_mes,),
    ).fetchall()

    zip_path = diretorio_saida / f"nfce-{ano_mes}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for row in rows:
            if row["caminho_xml"]:
                xml_path = Path(row["caminho_xml"])
                if xml_path.exists():
                    zf.write(xml_path, f"xml/{xml_path.name}")
            if row["status"] == "cancelada" and xml_dir.exists() and row["chave_acesso"]:
                cancel_xml = xml_dir / f"{row['chave_acesso']}-cancelamento.xml"
                if cancel_xml.exists():
                    zf.write(cancel_xml, f"xml/{cancel_xml.name}")

        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(["numero", "serie", "chave_acesso", "status", "valor_centavos", "data"])
        for row in rows:
            writer.writerow([
                row["numero"], row["serie"], row["chave_acesso"] or "",
                row["status"], row["total_centavos"] or 0,
                row["emitida_em"] or "",
            ])
        zf.writestr("resumo.csv", csv_buffer.getvalue())

    return zip_path
