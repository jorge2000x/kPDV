"""Repositório de notas fiscais (NFC-e). Plano 08/09."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import id_inserido, transaction
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, StateError


@dataclass
class NotaFiscal:
    id: int
    pedido_id: int
    modelo: int
    serie: int
    numero: int
    ambiente: int
    tipo_emissao: int
    status: str
    chave_acesso: str | None = None
    protocolo: str | None = None
    codigo_status_sefaz: str | None = None
    motivo_sefaz: str | None = None
    url_qrcode: str | None = None
    caminho_xml: str | None = None
    emitida_em: str | None = None
    autorizada_em: str | None = None
    cancelada_em: str | None = None
    justificativa_cancelamento: str | None = None
    protocolo_cancelamento: str | None = None
    caminho_xml_cancelamento: str | None = None
    tentativas_envio: int = 0
    ultima_tentativa_em: str | None = None


def criar_pendente(
    conn: sqlite3.Connection, pedido_id: int, serie: int, numero: int, ambiente: int, tipo_emissao: int = 1
) -> int:
    """Cria registro de nota pendente (transação A do plano 08).

    O número é reservado ANTES da chamada de rede — a nota existe antes de emitir.
    """
    with transaction(conn):
        cur = conn.execute(
            """INSERT INTO notas_fiscais (pedido_id, serie, numero, ambiente, tipo_emissao, status)
               VALUES (?, ?, ?, ?, ?, 'pendente')""",
            (pedido_id, serie, numero, ambiente, tipo_emissao),
        )
    return id_inserido(cur)


def obter_nota(conn: sqlite3.Connection, nota_id: int) -> NotaFiscal:
    row = conn.execute("SELECT * FROM notas_fiscais WHERE id = ?", (nota_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"nota id={nota_id} não encontrada")
    return _row_para_nota(row)


def obter_pendente_do_pedido(conn: sqlite3.Connection, pedido_id: int,
                             modelo: int = 65) -> NotaFiscal | None:
    """Nota pendente (rascunho criado no fechamento) do pedido, se houver."""
    row = conn.execute(
        """SELECT * FROM notas_fiscais
           WHERE pedido_id = ? AND modelo = ? AND status = 'pendente'
           ORDER BY id DESC LIMIT 1""",
        (pedido_id, modelo),
    ).fetchone()
    return _row_para_nota(row) if row else None


def obter_nota_por_pedido(conn: sqlite3.Connection, pedido_id: int) -> NotaFiscal | None:
    row = conn.execute(
        "SELECT * FROM notas_fiscais WHERE pedido_id = ? ORDER BY id DESC LIMIT 1",
        (pedido_id,),
    ).fetchone()
    return _row_para_nota(row) if row else None


def listar_notas(
    conn: sqlite3.Connection,
    status: str | None = None,
    limite: int = 100,
    modelo: int | None = None,
    periodo: tuple[str, str] | None = None,
) -> list[NotaFiscal]:
    """Lista notas mais recentes, com filtros aplicados no SQL (antes do LIMIT).

    ``periodo`` é ``(inicio, fim)`` com ``fim`` exclusivo, em ``YYYY-MM-DD``.
    """
    condicoes: list[str] = []
    params: list = []
    if status:
        condicoes.append("status = ?")
        params.append(status)
    if modelo is not None:
        condicoes.append("modelo = ?")
        params.append(modelo)
    if periodo is not None:
        condicoes.append("emitida_em >= ? AND emitida_em < ?")
        params.extend(periodo)
    sql = "SELECT * FROM notas_fiscais"
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limite)
    return [_row_para_nota(r) for r in conn.execute(sql, params)]


def atualizar_autorizada(
    conn: sqlite3.Connection,
    nota_id: int,
    chave_acesso: str,
    protocolo: str,
    url_qrcode: str | None,
    caminho_xml: str | None,
    autorizada_em: str | None = None,
) -> None:
    with transaction(conn):
        conn.execute(
            """UPDATE notas_fiscais SET status = 'autorizada', chave_acesso = ?,
               protocolo = ?, url_qrcode = ?, caminho_xml = ?,
               autorizada_em = COALESCE(?,datetime('now','localtime')),
               codigo_status_sefaz = '100', motivo_sefaz = 'Autorizado o uso da NF-e',
               ultima_tentativa_em = datetime('now','localtime') WHERE id = ?""",
            (chave_acesso, protocolo, url_qrcode, caminho_xml, autorizada_em, nota_id),
        )


def atualizar_rejeitada(conn: sqlite3.Connection, nota_id: int, cstat: str, motivo: str) -> None:
    """Marca como rejeitada — nunca rebaixa nota já autorizada/cancelada.

    A SEFAZ é a fonte da verdade: uma falha local posterior à autorização
    não pode contradizer o estado autorizado no banco.
    """
    with transaction(conn):
        conn.execute(
            """UPDATE notas_fiscais SET status = 'rejeitada',
               codigo_status_sefaz = ?, motivo_sefaz = ?,
               tentativas_envio = tentativas_envio + 1,
               ultima_tentativa_em = datetime('now','localtime')
               WHERE id = ? AND status NOT IN ('autorizada', 'contingencia', 'cancelada')""",
            (cstat, motivo, nota_id),
        )


def atualizar_contingencia(conn: sqlite3.Connection, nota_id: int, chave_acesso: str, caminho_xml: str | None) -> None:
    with transaction(conn):
        conn.execute(
            """UPDATE notas_fiscais SET status = 'contingencia', chave_acesso = ?,
               caminho_xml = ?, tipo_emissao = 9,
               tentativas_envio = tentativas_envio + 1,
               ultima_tentativa_em = datetime('now','localtime') WHERE id = ?""",
            (chave_acesso, caminho_xml, nota_id),
        )


def incrementar_tentativa(conn: sqlite3.Connection, nota_id: int) -> None:
    with transaction(conn):
        conn.execute(
            "UPDATE notas_fiscais SET tentativas_envio = tentativas_envio + 1, "
            "ultima_tentativa_em = datetime('now','localtime') WHERE id = ?",
            (nota_id,),
        )


def notas_pendentes_reconciliar(conn: sqlite3.Connection) -> list[NotaFiscal]:
    """Notas 'pendente' que podem ter sido autorizadas antes de um crash.
    Devem ser consultadas na SEFAZ antes de reenviar (idempotência)."""
    rows = conn.execute("SELECT * FROM notas_fiscais WHERE status = 'pendente' ORDER BY id").fetchall()
    return [_row_para_nota(r) for r in rows]


def notas_contingencia_para_reenviar(conn: sqlite3.Connection) -> list[NotaFiscal]:
    rows = conn.execute("SELECT * FROM notas_fiscais WHERE status = 'contingencia' ORDER BY id").fetchall()
    return [_row_para_nota(r) for r in rows]


def cancelar_nota(
    conn: sqlite3.Connection,
    nota_id: int,
    justificativa: str,
    protocolo_cancelamento: str,
    caminho_xml_cancelamento: str,
) -> None:
    nota = obter_nota(conn, nota_id)
    if nota.status not in ("autorizada", "contingencia"):
        raise StateError(f"nota está {nota.status}, não pode ser cancelada")
    with transaction(conn):
        conn.execute(
            """UPDATE notas_fiscais SET status = 'cancelada', cancelada_em = datetime('now','localtime'),
               justificativa_cancelamento = ?, protocolo_cancelamento = ?,
               caminho_xml_cancelamento = ? WHERE id = ?""",
            (justificativa, protocolo_cancelamento, caminho_xml_cancelamento, nota_id),
        )


def inutilizar_numeracao(
    conn: sqlite3.Connection,
    serie: int,
    numero_inicial: int,
    numero_final: int,
    ambiente: int,
    justificativa: str,
    protocolo: str | None = None,
    caminho_xml: str | None = None,
) -> int:
    if numero_inicial < 1 or numero_final < numero_inicial:
        raise RegraDeNegocioError(f"faixa de inutilização inválida: {numero_inicial}–{numero_final}")
    with transaction(conn):
        sobreposta = conn.execute(
            """SELECT 1 FROM inutilizacoes
               WHERE serie = ? AND ambiente = ?
                 AND numero_inicial <= ? AND numero_final >= ? LIMIT 1""",
            (serie, ambiente, numero_final, numero_inicial),
        ).fetchone()
        if sobreposta is not None:
            raise RegraDeNegocioError(f"faixa {numero_inicial}–{numero_final} já inutilizada (série {serie})")
        cur = conn.execute(
            """INSERT INTO inutilizacoes (serie, numero_inicial, numero_final, ambiente,
               justificativa, protocolo, caminho_xml) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (serie, numero_inicial, numero_final, ambiente, justificativa, protocolo, caminho_xml),
        )
        # Marca as notas nesse intervalo como inutilizadas
        conn.execute(
            """UPDATE notas_fiscais SET status = 'inutilizada'
               WHERE serie = ? AND numero BETWEEN ? AND ? AND ambiente = ?
               AND status IN ('pendente', 'rejeitada')""",
            (serie, numero_inicial, numero_final, ambiente),
        )
    return id_inserido(cur)


def _row_para_nota(row: sqlite3.Row) -> NotaFiscal:
    keys = row.keys()
    return NotaFiscal(
        id=row["id"],
        pedido_id=row["pedido_id"],
        modelo=row["modelo"],
        serie=row["serie"],
        numero=row["numero"],
        ambiente=row["ambiente"],
        tipo_emissao=row["tipo_emissao"],
        status=row["status"],
        chave_acesso=row["chave_acesso"],
        protocolo=row["protocolo"],
        codigo_status_sefaz=row["codigo_status_sefaz"],
        motivo_sefaz=row["motivo_sefaz"],
        url_qrcode=row["url_qrcode"],
        caminho_xml=row["caminho_xml"],
        emitida_em=row["emitida_em"],
        autorizada_em=row["autorizada_em"] if "autorizada_em" in keys else None,
        cancelada_em=row["cancelada_em"] if "cancelada_em" in keys else None,
        justificativa_cancelamento=row["justificativa_cancelamento"] if "justificativa_cancelamento" in keys else None,
        protocolo_cancelamento=row["protocolo_cancelamento"] if "protocolo_cancelamento" in keys else None,
        caminho_xml_cancelamento=row["caminho_xml_cancelamento"] if "caminho_xml_cancelamento" in keys else None,
        tentativas_envio=row["tentativas_envio"] if "tentativas_envio" in keys else 0,
        ultima_tentativa_em=row["ultima_tentativa_em"] if "ultima_tentativa_em" in keys else None,
    )
