"""Serviço de pagamentos do caixa (M4/P-4): parciais, cancelamento e fechamento.

A lógica transacional vive em ``db/repos/pedidos`` (mesmas tabelas do fechamento
atual); este serviço é o ponto único que a UI usa para registrar/cancelar
pagamentos e para concluir o fechamento local, marcando ``fiscal_pending``
para o M5 consumir a fila fiscal.
"""

from __future__ import annotations

import sqlite3

from src.db.repos import pedidos as pedidos_repo
from src.domain import pagamento as pgto


def registrar_pagamento(conn: sqlite3.Connection, pedido_id: int,
                        pagamento: pgto.Pagamento,
                        usuario_id: int | None = None) -> dict:
    """Lança um pagamento (parcial ou final) no pedido em pré-conta/pagamento."""
    return pedidos_repo.pagar_parcial(conn, pedido_id, pagamento, usuario_id)


def cancelar_pagamento(conn: sqlite3.Connection, pagamento_id: int,
                       usuario_id: int | None, motivo: str,
                       papel: str = "caixa") -> dict:
    """Cancela pagamento confirmado por engano (permissão + auditoria)."""
    return pedidos_repo.cancelar_pagamento(
        conn, pagamento_id, usuario_id, motivo, papel
    )


def soma_confirmada(conn: sqlite3.Connection, pedido_id: int) -> int:
    return pedidos_repo.soma_paga_confirmada(conn, pedido_id)


def listar_pagamentos(conn: sqlite3.Connection, pedido_id: int) -> list[dict]:
    return pedidos_repo.listar_pagamentos(conn, pedido_id)


def close_if_settled(conn: sqlite3.Connection, pedido_id: int,
                     usuario_id: int | None = None) -> dict:
    """Se confirmados quitam o total, fecha localmente com fiscal_pending (P-4)."""
    return pedidos_repo.finalizar_se_quitado(conn, pedido_id, usuario_id)
