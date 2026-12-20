"""Repositório de mesas."""

from __future__ import annotations

import math
import sqlite3
from dataclasses import dataclass

from src.db.database import id_inserido, transaction
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, ValidationError


@dataclass
class Mesa:
    id: int
    numero: int
    identificacao: str
    status: str  # 'livre' | 'ocupada' | 'fechamento'
    x: float = 0.0
    y: float = 0.0
    w: float = 0.0
    h: float = 0.0
    area: str = "Salão"


def criar_mesa(conn: sqlite3.Connection, numero: int, identificacao: str) -> int:
    if numero <= 0:
        raise ValidationError("número da mesa deve ser positivo")
    if not identificacao or not identificacao.strip():
        raise ValidationError("identificação da mesa é obrigatória")
    try:
        cur = conn.execute(
            "INSERT INTO mesas (numero, identificacao) VALUES (?, ?)",
            (numero, identificacao),
        )
    except sqlite3.IntegrityError:
        raise RegraDeNegocioError(f"mesa número {numero} já existe") from None
    return id_inserido(cur)


def listar_mesas(conn: sqlite3.Connection, status: str | None = None) -> list[Mesa]:
    sql = "SELECT * FROM mesas"
    params: list = []
    if status:
        sql += " WHERE status = ?"
        params.append(status)
    sql += " ORDER BY numero"
    return [_row_para_mesa(r) for r in conn.execute(sql, params)]


def _row_para_mesa(row: sqlite3.Row) -> Mesa:
    chaves = row.keys()
    return Mesa(
        id=row["id"],
        numero=row["numero"],
        identificacao=row["identificacao"],
        status=row["status"],
        x=float(row["x"] or 0) if "x" in chaves else 0.0,
        y=float(row["y"] or 0) if "y" in chaves else 0.0,
        w=float(row["w"] or 0) if "w" in chaves else 0.0,
        h=float(row["h"] or 0) if "h" in chaves else 0.0,
        area=row["area"] if "area" in chaves and row["area"] else "Salão",
    )


def obter_mesa(conn: sqlite3.Connection, mesa_id: int) -> Mesa:
    row = conn.execute("SELECT * FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"mesa id={mesa_id} não encontrada")
    return _row_para_mesa(row)


def atualizar_layout(
    conn: sqlite3.Connection, mesa_id: int, x: float, y: float, w: float, h: float, area: str | None = None
) -> None:
    """Persiste posição/tamanho/setor da mesa no mapa editável (V-3)."""
    obter_mesa(conn, mesa_id)  # levanta se não existir
    if not all(math.isfinite(v) for v in (x, y, w, h)):
        raise ValidationError("coordenadas da mesa devem ser números válidos")
    if x < 0 or y < 0:
        raise ValidationError("coordenadas da mesa não podem ser negativas")
    if w <= 0 or h <= 0:
        raise ValidationError("largura e altura da mesa devem ser maiores que zero")
    if area is not None and not area.strip():
        raise ValidationError("setor (area) não pode ser vazio")
    if area is None:
        conn.execute(
            "UPDATE mesas SET x = ?, y = ?, w = ?, h = ? WHERE id = ?",
            (x, y, w, h, mesa_id),
        )
    else:
        conn.execute(
            "UPDATE mesas SET x = ?, y = ?, w = ?, h = ?, area = ? WHERE id = ?",
            (x, y, w, h, area.strip(), mesa_id),
        )


def excluir_mesa(conn: sqlite3.Connection, mesa_id: int) -> None:
    """Exclui mesa sem pedido aberto (histórico em pedidos permanece via FK nula lógica)."""
    obter_mesa(conn, mesa_id)  # levanta se não existir
    aberto = conn.execute(
        "SELECT COUNT(*) AS c FROM pedidos WHERE mesa_id = ? AND status = 'aberto'",
        (mesa_id,),
    ).fetchone()["c"]
    if aberto:
        raise RegraDeNegocioError("não é possível excluir mesa com pedido aberto")
    with transaction(conn):
        conn.execute("UPDATE pedidos SET mesa_id = NULL WHERE mesa_id = ?", (mesa_id,))
        conn.execute("DELETE FROM mesas WHERE id = ?", (mesa_id,))


def atualizar_status(conn: sqlite3.Connection, mesa_id: int, status: str) -> None:
    if status not in ("livre", "ocupada", "fechamento"):
        raise RegraDeNegocioError(f"status inválido: {status!r}")
    conn.execute("UPDATE mesas SET status = ? WHERE id = ?", (status, mesa_id))
