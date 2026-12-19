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


def _diretorios_xml(ano_mes: str) -> list[Path]:
    """Diretórios possíveis dos XMLs do mês (layout atual + legado por ambiente)."""
    base = config.xml_dir()
    dirs = [base / ano_mes]
    dirs.extend(sorted(base.glob(f"*/{ano_mes}")))
    return dirs


def _achar_cancelamento(chave_acesso: str, ano_mes: str) -> Path | None:
    """Localiza o XML de cancelamento nos layouts atual/legado."""
    for diretorio in _diretorios_xml(ano_mes):
        candidato = diretorio / f"{chave_acesso}-cancelamento.xml"
        if candidato.exists():
            return candidato
    return None


def exportar_mes(conn: sqlite3.Connection, ano_mes: str, diretorio_saida: Path | None = None) -> Path:
    """Exporta XMLs autorizados/cancelados do mês + resumo CSV em um .zip.

    `ano_mes` no formato 'AAAA-MM' (ex.: '2026-12').
    """
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ano_mes):
        raise ValidationError(f"Mês inválido (use AAAA-MM): {ano_mes!r}")
    diretorio_saida = diretorio_saida or (config.data_dir() / "exportacoes")
    diretorio_saida.mkdir(parents=True, exist_ok=True)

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
            if row["status"] == "cancelada" and row["chave_acesso"]:
                cancel_xml = _achar_cancelamento(row["chave_acesso"], ano_mes)
                if cancel_xml is not None:
                    zf.write(cancel_xml, f"xml/{cancel_xml.name}")

        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(["numero", "serie", "chave_acesso", "status", "valor_centavos", "data"])
        for row in rows:
            writer.writerow(
                [
                    row["numero"],
                    row["serie"],
                    row["chave_acesso"] or "",
                    row["status"],
                    row["total_centavos"] or 0,
                    row["emitida_em"] or "",
                ]
            )
        zf.writestr("resumo.csv", csv_buffer.getvalue())

    return zip_path


def fechamento_contador(conn: sqlite3.Connection, ano_mes: str, diretorio_saida: Path | None = None) -> Path:
    """Gera ZIP do fechamento mensal para o contador (Fase 3).

    Inclui:
    - XMLs de venda autorizados (NFC-e e NF-e 55)
    - XMLs de cancelamento
    - XMLs de inutilização
    - resumo-mensal.csv com chave, número, série, modelo, status, valor e CFOP

    `ano_mes` no formato 'AAAA-MM' validado por regex.
    """
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", ano_mes):
        raise ValidationError(f"Mês inválido (use AAAA-MM): {ano_mes!r}")
    diretorio_saida = diretorio_saida or (config.data_dir() / "contador")
    diretorio_saida.mkdir(parents=True, exist_ok=True)

    # Busca notas do mês (NFC-e modelo 65 e NF-e 55)
    rows = conn.execute(
        """SELECT n.id, n.numero, n.serie, n.chave_acesso, n.status,
                  n.caminho_xml, n.cancelada_em, n.emitida_em,
                  p.total_centavos, p.cliente_id,
                  CASE WHEN n.caminho_xml LIKE '%nfe55%' THEN 55 ELSE 65 END AS modelo
           FROM notas_fiscais n
           LEFT JOIN pedidos p ON p.id = n.pedido_id
           WHERE substr(n.emitida_em, 1, 7) = ?
           ORDER BY n.numero""",
        (ano_mes,),
    ).fetchall()

    # Busca inutilizações do mês (tabela opcional)
    tem_tabela_inut = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='numeros_inutilizados'"
    ).fetchone()
    inutilizacoes = []
    if tem_tabela_inut:
        inutilizacoes = conn.execute(
            """SELECT numero_inicial, numero_final, serie, modelo, justificativa, data
               FROM numeros_inutilizados
               WHERE substr(data, 1, 7) = ?
               ORDER BY numero_inicial""",
            (ano_mes,),
        ).fetchall()

    zip_path = diretorio_saida / f"fechamento-contador-{ano_mes}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # XMLs de venda e cancelamento
        for row in rows:
            if row["caminho_xml"]:
                xml_path = Path(row["caminho_xml"])
                if xml_path.exists():
                    zf.write(xml_path, f"xml/{xml_path.name}")
            if row["status"] == "cancelada" and row["chave_acesso"]:
                cancel_xml = _achar_cancelamento(row["chave_acesso"], ano_mes)
                if cancel_xml is not None:
                    zf.write(cancel_xml, f"xml/{cancel_xml.name}")

        # XMLs de inutilização (se houver arquivo)
        for diretorio in _diretorios_xml(ano_mes):
            if diretorio.exists():
                for inutil_xml in diretorio.glob("*inutilizacao*.xml"):
                    zf.write(inutil_xml, f"xml/{inutil_xml.name}")

        # CSV resumo com CFOP
        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer, delimiter=";")
        writer.writerow(
            [
                "chave_acesso",
                "numero",
                "serie",
                "modelo",
                "status",
                "valor_centavos",
                "cfop",
                "data_emissao",
                "data_cancelamento",
            ]
        )
        for row in rows:
            # Busca CFOP do primeiro item do pedido
            cfop = ""
            if row["id"]:
                item_cfop = conn.execute(
                    """SELECT i.cfop FROM itens_pedido i
                       JOIN pedidos p ON p.id = i.pedido_id
                       WHERE p.id = (SELECT pedido_id FROM notas_fiscais WHERE id = ?)
                       LIMIT 1""",
                    (row["id"],),
                ).fetchone()
                if item_cfop:
                    cfop = item_cfop["cfop"] or ""
            writer.writerow(
                [
                    row["chave_acesso"] or "",
                    row["numero"],
                    row["serie"],
                    row["modelo"],
                    row["status"],
                    row["total_centavos"] or 0,
                    cfop,
                    row["emitida_em"] or "",
                    row["cancelada_em"] or "",
                ]
            )
        zf.writestr("resumo-mensal.csv", csv_buffer.getvalue())

        # Resumo de inutilizações
        if inutilizacoes:
            inut_buffer = io.StringIO()
            inut_writer = csv.writer(inut_buffer, delimiter=";")
            inut_writer.writerow(["numero_inicial", "numero_final", "serie", "modelo", "justificativa", "data"])
            for inut in inutilizacoes:
                inut_writer.writerow(
                    [
                        inut["numero_inicial"],
                        inut["numero_final"],
                        inut["serie"],
                        inut["modelo"],
                        inut["justificativa"],
                        inut["data"],
                    ]
                )
            zf.writestr("inutilizacoes.csv", inut_buffer.getvalue())

    return zip_path


def gerar_pacote_suporte(conn: sqlite3.Connection, diretorio_saida: Path | None = None) -> Path:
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
            info.extend(
                [
                    f"Produtos: {total_produtos}",
                    f"Pedidos: {total_pedidos}",
                    f"Notas fiscais: {total_notas}",
                    f"Notas pendentes/contingência: {notas_pendentes}",
                ]
            )
        except sqlite3.Error as e:
            info.append(f"Erro ao ler banco: {e}")
        zf.writestr("info.txt", "\n".join(info))

        # Últimas linhas do log (sem segredos — filtro já aplicada)
        log_dir = config.log_dir()
        log_file = log_dir / "kpdv.log"
        if log_file.exists():
            with open(log_file, encoding="utf-8") as f:
                linhas = f.readlines()[-200:]  # últimas 200 linhas
            zf.writestr("kpdv.log", "".join(linhas))

    return zip_path
