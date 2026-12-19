"""Repositório de parâmetros ajustáveis (tabela parametros)."""

from __future__ import annotations

import sqlite3


def obter(conn: sqlite3.Connection, chave: str, padrao: str | None = None) -> str | None:
    row = conn.execute("SELECT valor FROM parametros WHERE chave = ?", (chave,)).fetchone()
    return row["valor"] if row else padrao


def obter_int(conn: sqlite3.Connection, chave: str, padrao: int = 0) -> int:
    valor = obter(conn, chave)
    return int(valor) if valor is not None else padrao


def obter_float(conn: sqlite3.Connection, chave: str, padrao: float = 0.0) -> float:
    valor = obter(conn, chave)
    return float(valor) if valor is not None else padrao


def definir(conn: sqlite3.Connection, chave: str, valor: str) -> None:
    conn.execute(
        "INSERT INTO parametros (chave, valor) VALUES (?, ?) "
        "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
        (chave, valor),
    )


def listar(conn: sqlite3.Connection) -> dict[str, str]:
    return {r["chave"]: r["valor"] for r in conn.execute("SELECT chave, valor FROM parametros")}
