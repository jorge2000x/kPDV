"""Exportação de XMLs para o contador e pacote de suporte. Plano 13."""

from __future__ import annotations

import csv
import io
import platform
import re
import sqlite3
import zipfile
from datetime import datetime
from pathlib import Path

from src import config
from src.domain.erros import ValidationError


def exportar_mes(conn: sqlite3.Connection, ano_mes: str,
                  diretorio_saida: Path | None = None) -> Path:
    """Exporta XMLs autorizados/cancelados do mês + resumo CSV em um .zip.

    `ano_mes` no formato 'AAAA-MM' (ex.: '2026-12').
    """
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ano_mes):
        raise ValidationError(f"Mês inválido (use AAAA-MM): {ano_mes!r}")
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


def gerar_pacote_suporte(conn: sqlite3.Connection,
                          diretorio_saida: Path | None = None) -> Path:
    """Gera um .zip com logs, versões e diagnóstico — SEM banco/certificado.

    Usado pelo botão 'Gerar pacote de suporte' na Tela de Diagnóstico.
    """
    import sys

    diretorio_saida = diretorio_saida or (config.data_dir() / "suporte")
    diretorio_saida.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    zip_path = diretorio_saida / f"suporte-{timestamp}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Informações do sistema
        info = [
            "kPDV — Pacote de suporte",
            f"Gerado em: {datetime.now().isoformat()}",
            f"Python: {sys.version}",
            f"Platform: {platform.platform()}",
            f"Machine: {platform.machine()}",
            f"SQLite: {sqlite3.sqlite_version}",
            "",
            "--- Estado do banco ---",
        ]
        try:
            total_produtos = conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0]
            total_pedidos = conn.execute("SELECT COUNT(*) FROM pedidos").fetchone()[0]
            total_notas = conn.execute("SELECT COUNT(*) FROM notas_fiscais").fetchone()[0]
            notas_pendentes = conn.execute(
                "SELECT COUNT(*) FROM notas_fiscais WHERE status IN ('pendente','contingencia')"
            ).fetchone()[0]
            info.extend([
                f"Produtos: {total_produtos}",
                f"Pedidos: {total_pedidos}",
                f"Notas fiscais: {total_notas}",
                f"Notas pendentes/contingência: {notas_pendentes}",
            ])
        except sqlite3.Error as e:
            info.append(f"Erro ao ler banco: {e}")
        zf.writestr("info.txt", "\n".join(info))

        # Últimas linhas do log (sem segredos — filtro já aplicada)
        log_dir = config.log_dir()
        log_file = log_dir / "kpdv.log"
        if log_file.exists():
            with open(log_file, "r", encoding="utf-8") as f:
                linhas = f.readlines()[-200:]  # últimas 200 linhas
            zf.writestr("kpdv.log", "".join(linhas))

    return zip_path
