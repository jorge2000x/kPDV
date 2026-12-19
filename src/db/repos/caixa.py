"""Repositório de caixa: turnos, sangria, suprimento e fechamento."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import transaction
from src.domain import caixa as caixa_domain
from src.domain.erros import RegraDeNegocioError, ResourceNotFoundError, StateError


@dataclass
class Turno:
    id: int
    usuario_abertura_id: int
    usuario_fechamento_id: int | None
    aberto_em: str
    fechado_em: str | None
    valor_inicial_centavos: int
    valor_fechamento_informado_centavos: int | None
    status: str  # 'aberto' | 'fechado'
    observacao_fechamento: str | None = None


def turno_aberto(conn: sqlite3.Connection) -> Turno | None:
    row = conn.execute("SELECT * FROM caixa_turnos WHERE status = 'aberto'").fetchone()
    return _row_para_turno(row) if row else None


def obter_turno(conn: sqlite3.Connection, turno_id: int) -> Turno:
    row = conn.execute("SELECT * FROM caixa_turnos WHERE id = ?", (turno_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"turno id={turno_id} não encontrado")
    return _row_para_turno(row)


def listar_turnos(conn: sqlite3.Connection, limite: int = 50) -> list[Turno]:
    return [
        _row_para_turno(r)
        for r in conn.execute("SELECT * FROM caixa_turnos ORDER BY id DESC LIMIT ?", (limite,))
    ]


def abrir_turno(conn: sqlite3.Connection, usuario_id: int, valor_inicial_centavos: int = 0) -> int:
    if valor_inicial_centavos < 0:
        raise RegraDeNegocioError("valor inicial não pode ser negativo")
    existente = turno_aberto(conn)
    if existente:
        raise StateError(f"já existe turno aberto (id={existente.id}) — feche-o primeiro")
    with transaction(conn):
        cur = conn.execute(
            "INSERT INTO caixa_turnos (usuario_abertura_id, valor_inicial_centavos) VALUES (?, ?)",
            (usuario_id, valor_inicial_centavos),
        )
    return cur.lastrowid


def registrar_movimento(conn: sqlite3.Connection, turno_id: int, tipo: str,
                         valor_centavos: int, motivo: str) -> int:
    if tipo not in ("suprimento", "sangria"):
        raise RegraDeNegocioError(f"tipo inválido: {tipo!r}")
    if valor_centavos <= 0:
        raise RegraDeNegocioError("valor deve ser positivo")
    if not motivo or not motivo.strip():
        raise RegraDeNegocioError("motivo é obrigatório")
    turno = obter_turno(conn, turno_id)
    if turno.status != "aberto":
        raise StateError(f"turno id={turno_id} está fechado")
    if tipo == "sangria":
        resumo = resumir_turno(conn, turno_id)
        if valor_centavos > resumo.dinheiro_esperado:
            raise RegraDeNegocioError(
                f"sangria ({valor_centavos}) excede o dinheiro esperado em caixa "
                f"({resumo.dinheiro_esperado})"
            )
    with transaction(conn):
        cur = conn.execute(
            "INSERT INTO caixa_movimentos (turno_id, tipo, valor_centavos, motivo) VALUES (?, ?, ?, ?)",
            (turno_id, tipo, valor_centavos, motivo),
        )
    return cur.lastrowid


def resumir_turno(conn: sqlite3.Connection, turno_id: int) -> caixa_domain.ResumoCaixa:
    turno = obter_turno(conn, turno_id)
    pagamentos = conn.execute(
        """SELECT pg.* FROM pagamentos pg JOIN pedidos p ON p.id = pg.pedido_id
           WHERE p.turno_id = ?""",
        (turno_id,),
    ).fetchall()
    movements = conn.execute(
        "SELECT * FROM caixa_movimentos WHERE turno_id = ?", (turno_id,)
    ).fetchall()
    pedidos = conn.execute("SELECT * FROM pedidos WHERE turno_id = ?", (turno_id,)).fetchall()
    notas = conn.execute(
        """SELECT n.* FROM notas_fiscais n JOIN pedidos p ON p.id = n.pedido_id
           WHERE p.turno_id = ?""",
        (turno_id,),
    ).fetchall()
    return caixa_domain.resumir(
        valor_inicial=turno.valor_inicial_centavos,
        pagamentos=[dict(p) for p in pagamentos],
        movements=[dict(m) for m in movements],
        pedidos=[dict(p) for p in pedidos],
        notas=[dict(n) for n in notas],
    )


def pedidos_abertos_do_turno(conn: sqlite3.Connection, turno_id: int) -> list[dict]:
    return [
        {"id": r["id"], "mesa_id": r["mesa_id"], "tipo": r["tipo"], "total_centavos": r["total_centavos"]}
        for r in conn.execute(
            "SELECT id, mesa_id, tipo, total_centavos FROM pedidos WHERE turno_id = ? AND status = 'aberto'",
            (turno_id,),
        )
    ]


def fechar_turno(conn: sqlite3.Connection, turno_id: int, usuario_id: int,
                  valor_contado_centavos: int, observacao: str | None = None) -> dict:
    """Fecha o turno. Diferença ≠ 0 exige observação."""
    turno = obter_turno(conn, turno_id)
    if turno.status != "aberto":
        raise StateError(f"turno id={turno_id} já está fechado")
    abertos = pedidos_abertos_do_turno(conn, turno_id)
    if abertos:
        mesas = [p["mesa_id"] for p in abertos if p["mesa_id"]]
        raise StateError(
            f"não é possível fechar: {len(abertos)} pedido(s) aberto(s)"
            + (f" em mesa(s) {mesas}" if mesas else "")
        )
    resumo = resumir_turno(conn, turno_id)
    diferenca = resumo.diferenca(valor_contado_centavos)
    if diferenca != 0 and not (observacao and observacao.strip()):
        raise RegraDeNegocioError(
            f"diferença de {diferenca} centavos exige justificativa (observacao)"
        )
    with transaction(conn):
        conn.execute(
            """UPDATE caixa_turnos SET status = 'fechado', fechado_em = datetime('now','localtime'),
               usuario_fechamento_id = ?, valor_fechamento_informado_centavos = ?,
               observacao_fechamento = ? WHERE id = ?""",
            (usuario_id, valor_contado_centavos, observacao, turno_id),
        )
    return {
        "resumo": resumo,
        "valor_contado": valor_contado_centavos,
        "diferenca": diferenca,
    }


def _row_para_turno(row: sqlite3.Row) -> Turno:
    return Turno(
        id=row["id"], usuario_abertura_id=row["usuario_abertura_id"],
        usuario_fechamento_id=row["usuario_fechamento_id"],
        aberto_em=row["aberto_em"], fechado_em=row["fechado_em"],
        valor_inicial_centavos=row["valor_inicial_centavos"],
        valor_fechamento_informado_centavos=row["valor_fechamento_informado_centavos"],
        status=row["status"],
        observacao_fechamento=row["observacao_fechamento"] if "observacao_fechamento" in row.keys() else None,  # noqa: SIM118 — sqlite3.Row não suporta `in` direto
    )


# ─────────────────────────────────────────────────────────────────────────────
# Extrato e histórico
# ─────────────────────────────────────────────────────────────────────────────

def listar_movimentos_turno(conn: sqlite3.Connection, turno_id: int) -> list[dict]:
    """Lista sangrias e suprimentos do turno em ordem cronológica."""
    rows = conn.execute(
        """SELECT tipo, valor_centavos, motivo, criado_em
           FROM caixa_movimentos WHERE turno_id = ? ORDER BY criado_em""",
        (turno_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def listar_despesas_turno(conn: sqlite3.Connection, turno_id: int) -> list[dict]:
    """Lista despesas do turno em ordem cronológica."""
    rows = conn.execute(
        """SELECT categoria, descricao, valor_centavos, pago_em
           FROM despesas_caixa WHERE turno_id = ? ORDER BY pago_em""",
        (turno_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def listar_turnos_fechados(conn: sqlite3.Connection, limite: int = 15) -> list[dict]:
    """Lista os últimos turnos fechados com diferença."""
    rows = conn.execute(
        """SELECT ct.id, ct.aberto_em, ct.fechado_em, ct.valor_inicial_centavos,
                  ct.valor_fechamento_informado_centavos, u.nome AS operador
           FROM caixa_turnos ct
           LEFT JOIN usuarios u ON u.id = ct.usuario_fechamento_id
           WHERE ct.status = 'fechado'
           ORDER BY ct.fechado_em DESC LIMIT ?""",
        (limite,),
    ).fetchall()
    resultado = []
    for r in rows:
        resumo = resumir_turno(conn, r["id"])
        informado = r["valor_fechamento_informado_centavos"] or 0
        diferenca = informado - resumo.dinheiro_esperado
        resultado.append({
            "id": r["id"],
            "aberto_em": r["aberto_em"],
            "fechado_em": r["fechado_em"],
            "operador": r["operador"] or "—",
            "diferenca_centavos": diferenca,
        })
    return resultado


def pedidos_abertos_contagem(conn: sqlite3.Connection, turno_id: int) -> int:
    """Retorna quantidade de pedidos ainda abertos no turno."""
    row = conn.execute(
        "SELECT COUNT(*) AS n FROM pedidos WHERE turno_id = ? AND status = 'aberto'",
        (turno_id,),
    ).fetchone()
    return row["n"] if row else 0
