"""Repositório da fila persistente de impressão."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import transaction


@dataclass
class JobImpressao:
    id: int
    destino: str  # 'caixa' | 'cozinha' | 'bar'
    conteudo_escpos: bytes
    tentativas: int
    status: str  # 'pendente' | 'impresso' | 'erro'
    ultimo_erro: str | None


def enfileirar(conn: sqlite3.Connection, destino: str, conteudo_escpos: bytes) -> int:
    if destino not in ("caixa", "cozinha", "bar"):
        raise ValueError(f"destino inválido: {destino!r}")
    cur = conn.execute(
        "INSERT INTO fila_impressao (destino, conteudo_escpos) VALUES (?, ?)",
        (destino, sqlite3.Binary(conteudo_escpos)),
    )
    return cur.lastrowid


def proximos_pendentes(conn: sqlite3.Connection, destino: str, limite: int = 10) -> list[JobImpressao]:
    """FIFO: jobs pendentes ou em erro (reprocessáveis) do destino, por ordem de criação."""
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
            "SELECT COUNT(*) AS c FROM fila_impressao WHERE destino = ? AND status IN ('pendente','erro')",
            (destino,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM fila_impressao WHERE status IN ('pendente','erro')"
        ).fetchone()
    return row["c"]


def marcar_impresso(conn: sqlite3.Connection, job_id: int) -> None:
    conn.execute("UPDATE fila_impressao SET status = 'impresso' WHERE id = ?", (job_id,))


def registrar_erro(conn: sqlite3.Connection, job_id: int, msg: str) -> None:
    conn.execute(
        "UPDATE fila_impressao SET tentativas = tentativas + 1, status = 'erro', ultimo_erro = ? "
        "WHERE id = ?",
        (msg, job_id),
    )


def reenfileirar(conn: sqlite3.Connection, job_id: int) -> None:
    """Reseta um job com erro de volta para pendente (botão Reimprimir na UI)."""
    with transaction(conn):
        conn.execute(
            "UPDATE fila_impressao SET status = 'pendente', tentativas = 0, ultimo_erro = NULL "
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
    return JobImpressao(
        id=row["id"], destino=row["destino"],
        conteudo_escpos=bytes(row["conteudo_escpos"]),
        tentativas=row["tentativas"], status=row["status"],
        ultimo_erro=row["ultimo_erro"],
    )
