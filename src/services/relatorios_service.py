"""Relatórios, diagnóstico e log. Funções de leitura que recebem a conexão.

Executadas por ``services.tarefas.executar`` fora da thread da UI.
"""

from __future__ import annotations

import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

from src import config
from src.db.repos import relatorios_repo
from src.domain.dinheiro import formatar_brl


def _janela(dias: int) -> tuple[str, str]:
    fim = datetime.now().strftime("%Y-%m-%d")
    inicio = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    return inicio, fim


def relatorios_dashboard(conn: sqlite3.Connection, dias: int) -> dict:
    """Todos os blocos da tela de relatórios, já formatados para exibição."""
    inicio, fim = _janela(dias)
    faturamento = relatorios_repo.faturamento_por_mes(conn)
    curva = relatorios_repo.curva_abc(conn, limite=10)
    ticket = relatorios_repo.ticket_medio_por_dia(conn, dias=30)
    periodo = relatorios_repo.vendas_por_periodo(conn, dias=dias)
    forma = relatorios_repo.vendas_por_forma_pagamento(conn, data_inicio=inicio, data_fim=fim)
    operador = relatorios_repo.vendas_por_operador(conn, data_inicio=inicio, data_fim=fim)
    auditoria = relatorios_repo.auditoria_cancelamentos_descontos(conn, data_inicio=inicio, data_fim=fim, limite=50)
    return {
        "faturamento": [
            {
                "periodo": d.periodo,
                "total": formatar_brl(d.total_centavos),
                "num_pedidos": d.num_pedidos,
                "ticket_medio": formatar_brl(d.ticket_medio_centavos),
            }
            for d in faturamento
        ],
        "curvaAbc": [
            {"nome": d.nome, "quantidade": d.quantidade, "total": formatar_brl(d.total_centavos)} for d in curva
        ],
        "ticketMedio": [
            {
                "dia": d["dia"],
                "total": formatar_brl(d["total_centavos"]),
                "num_pedidos": d["num_pedidos"],
                "ticket_medio": formatar_brl(d["ticket_medio"]),
            }
            for d in ticket
        ],
        "vendasPeriodo": {
            "periodo": periodo.periodo,
            "data_inicio": periodo.data_inicio,
            "data_fim": periodo.data_fim,
            "total": formatar_brl(periodo.total_centavos),
            "num_pedidos": periodo.num_pedidos,
            "ticket_medio": formatar_brl(periodo.ticket_medio_centavos),
            "descontos": formatar_brl(periodo.discounts_centavos),
        },
        "vendasForma": [
            {"forma": d.forma, "total": formatar_brl(d.total_centavos), "num_transacoes": d.num_transacoes}
            for d in forma
        ],
        "vendasOperador": [
            {"operador": d.operador_nome, "total": formatar_brl(d.total_centavos), "num_pedidos": d.num_pedidos}
            for d in operador
        ],
        "auditoria": [
            {"data": d.data, "acao": d.acao, "usuario": d.usuario_nome, "detalhes": d.detalhes} for d in auditoria
        ],
    }


def exportar_csv_faturamento(conn: sqlite3.Connection) -> str:
    caminho = config.data_dir() / "relatorios" / "faturamento.csv"
    caminho.parent.mkdir(parents=True, exist_ok=True)
    relatorios_repo.exportar_csv_faturamento(conn, str(caminho))
    return str(caminho)


def _versao_qt() -> tuple[str, str]:
    """(PySide6, Qt); 'indisponível' quando o pacote não está instalado (ex.: job sem Qt)."""
    from importlib import metadata

    try:
        pyside = metadata.version("PySide6")
    except metadata.PackageNotFoundError:
        pyside = "indisponível"
    try:
        from PySide6.QtCore import qVersion

        qt = qVersion()
    except ImportError:
        qt = "indisponível"
    return pyside, qt


def info_sistema(conn: sqlite3.Connection) -> dict:
    import platform

    pyside, qt = _versao_qt()
    info: dict[str, object] = {
        "versao_app": "0.1.0",
        "python": sys.version.split()[0],
        "pyside6": pyside,
        "qt": qt,
        "sqlite": sqlite3.sqlite_version,
        "platform": platform.platform(),
    }
    db_path = config.db_path()
    info["db_mb"] = round(db_path.stat().st_size / (1024 * 1024), 2) if db_path.exists() else 0
    try:
        info["notas_contingencia"] = conn.execute(
            "SELECT COUNT(*) FROM notas_fiscais WHERE status = 'contingencia'"
        ).fetchone()[0]
        info["fila_pendente"] = conn.execute(
            "SELECT COUNT(*) FROM fila_impressao WHERE status = 'pendente'"
        ).fetchone()[0]
    except sqlite3.Error:
        info["notas_contingencia"] = 0
        info["fila_pendente"] = 0
    return info


def ler_log(_conn: sqlite3.Connection | None = None) -> list[str]:
    """Últimas 200 linhas do log do sistema."""
    log_file: Path = config.log_dir() / "kpdv.log"
    if not log_file.exists():
        return []
    with open(log_file, encoding="utf-8") as f:
        return f.readlines()[-200:]
