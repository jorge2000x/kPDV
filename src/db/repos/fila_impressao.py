"""Repositório da fila persistente de impressão — Fase 2 (robustez)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta

from src.db.database import transaction

# Backoff: 2s, 5s, 15s, 30s, teto 60s
BACKOFF_SEGUNDOS = [2, 5, 15, 30, 60]
MAX_TENTativas = 10


@dataclass
class JobImpressao:
    id: int
    destino: str  # 'caixa' | 'cozinha' | 'bar'
    conteudo_escpos: bytes
    tentativas: int
    status: str  # 'pendente' | 'enviando' | 'impresso' | 'erro'
    ultimo_erro: str | None
    reservado_em: str | None = None
    proxima_tentativa_em: str | None = None


def enfileirar(conn: sqlite3.Connection, destino: str, conteudo_escpos: bytes) -> int:
    if destino not in ("caixa", "cozinha", "bar"):
        raise ValueError(f"destino inválido: {destino!r}")
    cur = conn.execute(
        "INSERT INTO fila_impressao (destino, conteudo_escpos) VALUES (?, ?)",
        (destino, sqlite3.Binary(conteudo_escpos)),
    )
    return cur.lastrowid


def reservar_job(conn: sqlite3.Connection, job_id: int) -> bool:
    """Reserva um job pendente. Retorna True se teve sucesso (rowcount=1).

    Fase 2, passo 1: UPDATE condicional — só reserva se ainda estiver pendente.
    """
    with transaction(conn):
        cur = conn.execute(
            """UPDATE fila_impressao SET status = 'enviando',
               reservado_em = datetime('now', 'localtime')
               WHERE id = ? AND status = 'pendente'""",
            (job_id,),
        )
        return cur.rowcount == 1


def jobs_prontos(conn: sqlite3.Connection, destino: str, limite: int = 10) -> list[JobImpressao]:
    """Jobs pendentes ou em erro prontos para tentativa (backoff respeitado).

    Fase 2, passo 3: filtra proxima_tentativa_em <= agora e exclui esgotados.
    """
    agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rows = conn.execute(
        """SELECT * FROM fila_impressao
           WHERE destino = ?
             AND status IN ('pendente', 'erro')
             AND (proxima_tentativa_em IS NULL OR proxima_tentativa_em <= ?)
             AND tentativas < ?
           ORDER BY criado_em, id LIMIT ?""",
        (destino, agora, MAX_TENTativas, limite),
    ).fetchall()
    return [_row_para_job(r) for r in rows]


def proximos_pendentes(conn: sqlite3.Connection, destino: str, limite: int = 10) -> list[JobImpressao]:
    """Compatibilidade: alias para jobs_prontos (sem filtro de backoff)."""
    rows = conn.execute(
        """SELECT * FROM fila_impressao
           WHERE destino = ? AND status IN ('pendente', 'erro')
           ORDER BY criado_em, id LIMIT ?""",
        (destino, limite),
    ).fetchall()
    return [_row_para_job(r) for r in rows]


def contar_pendentes(conn: sqlite3.Connection, destino: str | None = None) -> int:
    if destino:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM fila_impressao WHERE destino = ? AND status IN ('pendente','erro','enviando')",
            (destino,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM fila_impressao WHERE status IN ('pendente','erro','enviando')"
        ).fetchone()
    return row["c"]


def marcar_impresso(conn: sqlite3.Connection, job_id: int) -> None:
    conn.execute(
        "UPDATE fila_impressao SET status = 'impresso', reservado_em = NULL WHERE id = ?",
        (job_id,),
    )


def registrar_erro(conn: sqlite3.Connection, job_id: int, msg: str) -> None:
    """Registra erro e calcula backoff (fase 2, passo 3)."""
    row = conn.execute(
        "SELECT tentativas FROM fila_impressao WHERE id = ?", (job_id,)
    ).fetchone()
    tentativas = (row["tentativas"] if row else 0) + 1
    if tentativas >= MAX_TENTativas:
        # Esgotou tentativas — marca como erro definitivo
        conn.execute(
            "UPDATE fila_impressao SET tentativas = ?, status = 'erro', "
            "ultimo_erro = ?, reservado_em = NULL WHERE id = ?",
            (tentativas, msg, job_id),
        )
    else:
        # Backoff progresiva
        idx = min(tentativas - 1, len(BACKOFF_SEGUNDOS) - 1)
        proxima = datetime.now() + timedelta(seconds=BACKOFF_SEGUNDOS[idx])
        conn.execute(
            "UPDATE fila_impressao SET tentativas = ?, status = 'erro', "
            "ultimo_erro = ?, proxima_tentativa_em = ?, reservado_em = NULL WHERE id = ?",
            (tentativas, msg, proxima.strftime("%Y-%m-%d %H:%M:%S"), job_id),
        )


def recuperar_enviando(conn: sqlite3.Connection, limite_minutos: int = 5) -> int:
    """No boot: jobs 'enviando' antigos voltam para 'pendente'.

    Fase 2, passo 1: recupera jobs travados em 'enviando' após crash.
    """
    limite = (datetime.now() - timedelta(minutes=limite_minutos)).strftime("%Y-%m-%d %H:%M:%S")
    with transaction(conn):
        cur = conn.execute(
            """UPDATE fila_impressao SET status = 'pendente', reservado_em = NULL
               WHERE status = 'enviando' AND reservado_em < ?""",
            (limite,),
        )
        return cur.rowcount


def reenfileirar(conn: sqlite3.Connection, job_id: int) -> None:
    """Reseta um job com erro de volta para pendente (botão Reimprimir na UI)."""
    with transaction(conn):
        conn.execute(
            "UPDATE fila_impressao SET status = 'pendente', tentativas = 0, "
            "ultimo_erro = NULL, proxima_tentativa_em = NULL, reservado_em = NULL "
            "WHERE id = ? AND status = 'erro'",
            (job_id,),
        )


def listar_erros(conn: sqlite3.Connection, destino: str | None = None) -> list[JobImpressao]:
    sql = "SELECT * FROM fila_impressao WHERE status = 'erro'"
    params: list = []
    if destino:
        sql += " AND destino = ?"
        params.append(destino)
    sql += " ORDER BY id DESC"
    return [_row_para_job(r) for r in conn.execute(sql, params)]


def _row_para_job(row: sqlite3.Row) -> JobImpressao:
    keys = row.keys()
    return JobImpressao(
        id=row["id"], destino=row["destino"],
        conteudo_escpos=bytes(row["conteudo_escpos"]),
        tentativas=row["tentativas"], status=row["status"],
        ultimo_erro=row["ultimo_erro"],
        reservado_em=row["reservado_em"] if "reservado_em" in keys else None,
        proxima_tentativa_em=row["proxima_tentativa_em"] if "proxima_tentativa_em" in keys else None,
    )
