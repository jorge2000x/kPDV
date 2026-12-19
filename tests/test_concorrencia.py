"""Testes de concorrência para reservas atômicas de número NFC-e. Plano 02/08."""

from __future__ import annotations

import threading

from src.db import database
from src.db.repos import config_emitente


def test_reserva_numero_concorrente(tmp_path):
    """20 threads reservando número simultaneously devem gerar 20 números distintos."""
    db_path = tmp_path / "concorrencia.db"
    conn = database.connect(db_path)
    database.migrate(conn)
    conn.close()

    resultados: list[tuple[int, int]] = []
    erros: list[Exception] = []
    lock = threading.Lock()

    def worker():
        try:
            conn_thread = database.connect(db_path)
            serie, numero = config_emitente.reservar_proximo_numero_nfce(conn_thread)
            with lock:
                resultados.append((serie, numero))
            conn_thread.close()
        except Exception as e:  # noqa: BLE001 — captures semua erro na thread de teste
            with lock:
                erros.append(e)

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(erros) == 0, f"Erros de concorrência: {erros}"
    assert len(resultados) == 20
    numeros = [n for _, n in resultados]
    assert len(set(numeros)) == 20, f"Números duplicados: {numeros}"
    assert sorted(numeros) == list(range(1, 21)), f"Números não sequenciais: {sorted(numeros)}"


def test_fechar_pedido_atomico(tmp_path):
    """Fechar pedido com mesa deve ser atômico — não deixa estado híbrido."""
    from decimal import Decimal

    from src.db.repos import caixa as caixa_repo
    from src.db.repos import mesas as mesas_repo
    from src.db.repos import pedidos as pedidos_repo
    from src.db.repos import produtos as produtos_repo
    from src.db.repos import usuarios as usuarios_repo
    from src.domain import pagamento as pgto

    db_path = tmp_path / "atomico.db"
    conn = database.connect(db_path)
    database.migrate(conn)

    uid = usuarios_repo.criar(conn, "Op", "op", "senha123", "caixa")
    tid = caixa_repo.abrir_turno(conn, uid, 10000)
    mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
    cid = produtos_repo.criar_categoria(conn, "Lanches")
    pid = produtos_repo.criar_produto(conn, cid, "Item", 1000, "00000000", "102")
    pedido_id = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mid)
    pedidos_repo.adicionar_item(conn, pedido_id, pid, Decimal(1), 1000)
    pedidos_repo.recalcular(conn, pedido_id)

    # Fecha o pedido
    resultado = pedidos_repo.fechar_pedido(conn, pedido_id, [pgto.Pagamento("dinheiro", 1000)])
    assert resultado.quitado

    # Verifica estado final consistente
    pedido = pedidos_repo.obter_pedido(conn, pedido_id)
    assert pedido.status == "fechado"
    mesa = mesas_repo.obter_mesa(conn, mid)
    assert mesa.status == "livre"

    conn.close()
