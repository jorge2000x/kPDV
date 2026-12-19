"""Repositório da fila persistente de impressão — Fase 2 (robustez)."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from src.db.database import transaction

logger = logging.getLogger("kpdv.fila")

# Retry da fila (K-2): 3 tentativas com backoff 2s/10s/30s; esgotadas, o job
# fica "morto" (status 'erro' com tentativas >= MAX) até reimpressão manual.
BACKOFF_SEGUNDOS = [2, 10, 30]
MAX_TENTATIVAS = 3
MAX_TENTativas = MAX_TENTATIVAS  # alias legado (testes/código antigo)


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
    usou_fallback: bool = False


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
    if tentativas >= MAX_TENTATIVAS:
        # Esgotou as 3 tentativas: job morto (erro definitivo, sem próxima)
        conn.execute(
            "UPDATE fila_impressao SET tentativas = ?, status = 'erro', "
            "ultimo_erro = ?, reservado_em = NULL, proxima_tentativa_em = NULL WHERE id = ?",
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


def contar_mortos(conn: sqlite3.Connection, destino: str | None = None) -> int:
    """Jobs esgotados (tentativas >= MAX): banner "impressora offline" do PDV."""
    sql = "SELECT COUNT(*) AS c FROM fila_impressao WHERE status = 'erro' AND tentativas >= ?"
    params: list = [MAX_TENTATIVAS]
    if destino:
        sql += " AND destino = ?"
        params.append(destino)
    return conn.execute(sql, params).fetchone()["c"]


def reenfileirar_mortos(conn: sqlite3.Connection, destino: str | None = None) -> int:
    """Botão 'Reimprimir tudo': devolve os mortos para a fila (tentativas = 0)."""
    sql = ("UPDATE fila_impressao SET status = 'pendente', tentativas = 0, "
           "ultimo_erro = NULL, proxima_tentativa_em = NULL, reservado_em = NULL, "
           "usou_fallback = 0 WHERE status = 'erro' AND tentativas >= ?")
    params: list = [MAX_TENTATIVAS]
    if destino:
        sql += " AND destino = ?"
        params.append(destino)
    with transaction(conn):
        cur = conn.execute(sql, params)
        return cur.rowcount


def marcar_fallback(conn: sqlite3.Connection, job_id: int) -> None:
    conn.execute(
        "UPDATE fila_impressao SET usou_fallback = 1 WHERE id = ?", (job_id,)
    )


def processar_job(conn: sqlite3.Connection, job: JobImpressao,
                  enviar_primario: Callable[[bytes], None],
                  enviar_fallback: Callable[[bytes], None] | None = None) -> str:
    """Uma tentativa de impressão com fallback após 3 falhas da principal (K-2).

    Retorna ``'impresso'``, ``'fallback'`` ou ``'erro'``. O job já deve estar
    reservado pelo worker; em erro, agenda o backoff via ``registrar_erro``.
    """
    try:
        enviar_primario(job.conteudo_escpos)
        marcar_impresso(conn, job.id)
        return "impresso"
    except Exception as erro_primario:  # noqa: BLE001 — qualquer falha de transporte
        if enviar_fallback is not None and job.tentativas >= 2 and not job.usou_fallback:
            try:
                enviar_fallback(job.conteudo_escpos)
            except Exception as erro_fallback:  # noqa: BLE001
                registrar_erro(conn, job.id, f"{erro_primario}; fallback: {erro_fallback}")
                return "erro"
            marcar_fallback(conn, job.id)
            marcar_impresso(conn, job.id)
            logger.warning(
                f"Job {job.id} ({job.destino}) impresso pela impressora FALLBACK "
                f"após falha da principal: {erro_primario}"
            )
            return "fallback"
        registrar_erro(conn, job.id, str(erro_primario))
        return "erro"


def _row_para_job(row: sqlite3.Row) -> JobImpressao:
    keys = row.keys()
    return JobImpressao(
        id=row["id"], destino=row["destino"],
        conteudo_escpos=bytes(row["conteudo_escpos"]),
        tentativas=row["tentativas"], status=row["status"],
        ultimo_erro=row["ultimo_erro"],
        reservado_em=row["reservado_em"] if "reservado_em" in keys else None,
        proxima_tentativa_em=row["proxima_tentativa_em"] if "proxima_tentativa_em" in keys else None,
        usou_fallback=bool(row["usou_fallback"]) if "usou_fallback" in keys else False,
    )
