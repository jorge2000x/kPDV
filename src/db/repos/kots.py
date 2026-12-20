"""KOTs numerados por estação/dia (M3/K-1..K-3, F-048)."""

from __future__ import annotations

import sqlite3

from src.db.database import id_inserido, transaction
from src.domain.erros import ResourceNotFoundError

ESTACOES = ("cozinha", "bar", "caixa")


def criar_kot(conn: sqlite3.Connection, pedido_id: int, estacao: str) -> tuple[int, int]:
    """Cria o KOT e devolve ``(kot_id, numero_sequencial_do_dia_na_estacao)``."""
    if estacao not in ESTACOES:
        raise ValueError(f"estação inválida para KOT: {estacao!r}")
    with transaction(conn):
        atual = conn.execute(
            """SELECT COALESCE(MAX(numero), 0) AS m FROM kots
               WHERE estacao = ? AND date(criado_em) = date('now', 'localtime')""",
            (estacao,),
        ).fetchone()["m"]
        numero = int(atual) + 1
        cur = conn.execute(
            "INSERT INTO kots (pedido_id, estacao, numero) VALUES (?, ?, ?)",
            (pedido_id, estacao, numero),
        )
        return id_inserido(cur), numero


def listar_do_dia(conn: sqlite3.Connection) -> list[dict]:
    """KOTs do dia (localtime) para a lista de reimpressão da UI."""
    rows = conn.execute(
        """SELECT k.id, k.numero, k.estacao, k.pedido_id, k.reimpressoes, k.criado_em,
                  p.ticket, p.mesa_id
           FROM kots k
           JOIN pedidos p ON p.id = k.pedido_id
           WHERE date(k.criado_em) = date('now', 'localtime')
           ORDER BY k.estacao, k.numero"""
    ).fetchall()
    return [
        {
            "id": r["id"],
            "numero": r["numero"],
            "estacao": r["estacao"],
            "pedidoId": r["pedido_id"],
            "reimpressoes": r["reimpressoes"],
            "criadoEm": r["criado_em"],
            "ticket": r["ticket"] or "",
            "mesaId": r["mesa_id"],
        }
        for r in rows
    ]


def obter_kot(conn: sqlite3.Connection, kot_id: int) -> dict:
    row = conn.execute(
        """SELECT k.id, k.numero, k.estacao, k.pedido_id, k.reimpressoes, k.criado_em
           FROM kots k WHERE k.id = ?""",
        (kot_id,),
    ).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"KOT id={kot_id} não encontrado")
    return {
        "id": row["id"],
        "numero": row["numero"],
        "estacao": row["estacao"],
        "pedidoId": row["pedido_id"],
        "reimpressoes": row["reimpressoes"],
        "criadoEm": row["criado_em"],
    }


def registrar_reimpressao(conn: sqlite3.Connection, kot_id: int) -> int:
    """Incrementa o contador e devolve o nº da reimpressão (1, 2, 3…)."""
    obter_kot(conn, kot_id)  # levanta se não existir
    with transaction(conn):
        conn.execute("UPDATE kots SET reimpressoes = reimpressoes + 1 WHERE id = ?", (kot_id,))
        row = conn.execute("SELECT reimpressoes FROM kots WHERE id = ?", (kot_id,)).fetchone()
        return int(row["reimpressoes"])


def itens_do_kot(conn: sqlite3.Connection, kot_id: int) -> list[dict]:
    """Itens enviados sob este KOT (para reimprimir exatamente o mesmo KOT)."""
    rows = conn.execute(
        """SELECT i.id, i.quantidade, i.observacao, p.nome AS produto_nome
           FROM itens_pedido i
           JOIN produtos p ON p.id = i.produto_id
           WHERE i.kot_id = ? AND i.cancelado_em IS NULL ORDER BY i.id""",
        (kot_id,),
    ).fetchall()
    itens: list[dict] = []
    for r in rows:
        advs = conn.execute(
            "SELECT nome, preco_centavos FROM itens_pedido_adicionais WHERE item_id = ? ORDER BY id",
            (r["id"],),
        ).fetchall()
        itens.append(
            {
                "item_id": r["id"],
                "produto": r["produto_nome"],
                "quantidade": r["quantidade"],
                "observacao": r["observacao"],
                "adicionais": [{"nome": a["nome"], "preco_centavos": a["preco_centavos"]} for a in advs],
            }
        )
    return itens
