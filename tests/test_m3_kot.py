"""Gate M3: roteamento por estação, KOT numerado/snapshot, fila com fallback."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import fila_impressao as fila
from src.db.repos import kots as kots_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.services import escpos_layout as lay


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "m3.db")
    database.migrate(c)
    yield c
    c.close()


def _pedido_com_itens(conn):
    uid = usuarios_repo.criar(conn, "Garçom", "garcom1", "senha-garcom", "garcom")
    turno = caixa_repo.abrir_turno(conn, uid, 0)
    cat_cozinha = produtos_repo.criar_categoria(conn, "Chapa", 1, "cozinha")
    cat_bar = produtos_repo.criar_categoria(conn, "Bar", 2, "bar")
    burger = produtos_repo.criar_produto(
        conn,
        cat_cozinha,
        "X-Burguer",
        1990,
        "21069090",
        "102",
        codigo_interno="XB-1",
        estacao="cozinha",
    )
    suco = produtos_repo.criar_produto(conn, cat_bar, "Suco", 800, "33029000", "102", codigo_interno="SUC-1")
    # Produto com estação própria vence o setor da categoria (cozinha -> bar)
    shake = produtos_repo.criar_produto(
        conn,
        cat_cozinha,
        "Milkshake",
        1490,
        "21069090",
        "102",
        codigo_interno="MIL-1",
        estacao="bar",
    )
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno)
    ids = {}
    ids["burger"] = pedidos_repo.adicionar_item(
        conn,
        pid,
        burger,
        Decimal(1),
        1990,
        observacao="sem cebola",
        adicionais=[{"adicional_id": None, "nome": "Queijo extra", "preco_centavos": 300}],
    )
    ids["suco"] = pedidos_repo.adicionar_item(conn, pid, suco, Decimal("0.5"), 800)
    ids["shake"] = pedidos_repo.adicionar_item(conn, pid, shake, Decimal(1), 1490)
    return uid, pid, ids


def test_roteamento_produto_vence_categoria(conn):
    _uid, pid, ids = _pedido_com_itens(conn)
    grupos = pedidos_repo.listar_itens_nao_impressos(conn, pid)
    por_setor = {g["setor"]: [it["item_id"] for it in g["itens"]] for g in grupos}
    assert por_setor["cozinha"] == [ids["burger"]]
    assert sorted(por_setor["bar"]) == sorted([ids["suco"], ids["shake"]])
    # Envio parcial selecionável: só o shake
    selecionados = pedidos_repo.listar_itens_nao_impressos(conn, pid, [ids["shake"]])
    assert len(selecionados) == 1 and selecionados[0]["setor"] == "bar"


def test_kot_numeracao_sequencial_por_estacao_dia(conn):
    _uid, pid, _ids = _pedido_com_itens(conn)
    k1_id, k1 = kots_repo.criar_kot(conn, pid, "cozinha")
    _k2_id, k2 = kots_repo.criar_kot(conn, pid, "cozinha")
    _kb_id, kb = kots_repo.criar_kot(conn, pid, "bar")
    assert (k1, k2, kb) == (1, 2, 1)
    assert kots_repo.obter_kot(conn, k1_id)["numero"] == 1
    assert kots_repo.registrar_reimpressao(conn, k1_id) == 1
    assert kots_repo.registrar_reimpressao(conn, k1_id) == 2
    do_dia = kots_repo.listar_do_dia(conn)
    assert {k["numero"] for k in do_dia if k["estacao"] == "cozinha"} == {1, 2}


def test_envio_grava_kot_estacao_hora(conn):
    _uid, pid, ids = _pedido_com_itens(conn)
    kot_id, _numero = kots_repo.criar_kot(conn, pid, "cozinha")
    pedidos_repo.marcar_itens_impressos(conn, [ids["burger"]], kot_id=kot_id, estacao="cozinha")
    item = pedidos_repo.obter_pedido(conn, pid).itens[0]
    assert item.impresso_cozinha is True
    assert item.pronto_em is None  # envio != pronto
    row = conn.execute(
        "SELECT kot_id, estacao_envio, enviado_em FROM itens_pedido WHERE id = ?",
        (ids["burger"],),
    ).fetchone()
    assert row["kot_id"] == kot_id and row["estacao_envio"] == "cozinha"
    assert row["enviado_em"] is not None
    assert [i["item_id"] for i in kots_repo.itens_do_kot(conn, kot_id)] == [ids["burger"]]


# ---------- Snapshot do template (K-1) ----------


def test_snapshot_kot_cabecalho_completo():
    b = lay.montar_kot(
        "5",
        "12:30",
        [
            {
                "quantidade": "0.5",
                "produto": "Pizza Margherita",
                "observacao": "sem cebola",
                "adicionais": [{"nome": "Queijo extra", "preco_centavos": 300}],
            },
            {"quantidade": "1", "produto": "1/2 Pizza Calabresa + 1/2 Margherita", "observacao": "", "adicionais": []},
        ],
        garcom="Maria",
        ticket="5-01",
        kot_numero=7,
        estacao="cozinha",
    )
    txt = b.decode("cp860")
    assert "COMANDA" in txt
    assert "Mesa: 5" in txt
    assert "Comanda: 5-01" in txt
    assert "Garçom: Maria" in txt or ("Gar" in txt and "Maria" in txt)
    assert "Hora: 12:30" in txt
    assert "Itens: 2" in txt
    assert "KOT COZINHA Nº 0007" in txt
    assert "0.5x" in txt
    assert "1/2 PIZZA CALABRESA + 1/2 MARGHERITA" in txt  # nome em maiúsculas no KOT
    assert "OBS: SEM CEBOLA" in txt
    # Mesa em altura dupla e modificador em negrito
    assert b"\x1d!\x01" in b  # GS ! 1 -> altura 2
    assert b"\x1bE\x01" in b  # ESC E 1 (negrito) antes dos adicionais
    assert b"+ Queijo extra" in b  # adicional mantém o case do cadastro
    assert b.index(b"\x1bE\x01") < b.index(b"+ Queijo")


def test_snapshot_kot_reimpressao_no_topo():
    b = lay.montar_kot(
        "5",
        "12:30",
        [{"quantidade": "1", "produto": "Pizza", "observacao": "", "adicionais": []}],
        kot_numero=3,
        estacao="bar",
        reimpressao=2,
    )
    assert b.index(b"REIMPRESS") < b.index(b"Mesa:")
    assert b"KOT BAR" in b


# ---------- Fila: retry 2/10/30, morto e fallback (K-2) ----------


def _job(conn, destino="cozinha"):
    jid = fila.enfileirar(conn, destino, b"KOT")
    fila.reservar_job(conn, jid)
    return conn.execute("SELECT * FROM fila_impressao WHERE id = ?", (jid,)).fetchone()


def test_retry_esgota_e_marca_morto(conn):
    assert fila.BACKOFF_SEGUNDOS == [2, 10, 30] and fila.MAX_TENTATIVAS == 3

    def falhar(_conteudo):
        raise ConnectionError("impressora offline")

    for tentativa in (1, 2, 3):
        row = (
            _job(conn)
            if tentativa == 1
            else conn.execute("SELECT * FROM fila_impressao WHERE destino = 'cozinha'").fetchone()
        )
        job = fila._row_para_job(row)
        fila.reservar_job(conn, job.id) if tentativa > 1 else None
        resultado = fila.processar_job(conn, job, falhar)
        assert resultado == "erro"
        conn.execute("UPDATE fila_impressao SET proxima_tentativa_em = NULL")
    assert fila.contar_mortos(conn) == 1
    assert fila.jobs_prontos(conn, "cozinha") == []
    assert fila.reenfileirar_mortos(conn) == 1
    assert fila.contar_mortos(conn) == 0
    job = fila.jobs_prontos(conn, "cozinha")[0]
    assert job.tentativas == 0


def test_fallback_aciona_so_na_terceira_falha(conn):
    chamadas = {"primario": 0, "fallback": 0}

    def primario_falha(_c):
        chamadas["primario"] += 1
        raise ConnectionError("principal fora")

    def fallback_ok(_c):
        chamadas["fallback"] += 1

    # 1ª/2ª tentativa: fallback NÃO é usado
    jid = fila.enfileirar(conn, "cozinha", b"KOT")
    for _ in range(2):
        row = conn.execute("SELECT * FROM fila_impressao WHERE id = ?", (jid,)).fetchone()
        job = fila._row_para_job(row)
        fila.reservar_job(conn, jid)
        assert fila.processar_job(conn, job, primario_falha, fallback_ok) == "erro"
    assert chamadas["fallback"] == 0

    # 3ª tentativa (tentativas=2): principal falha -> fallback imprime e registra
    row = conn.execute("SELECT * FROM fila_impressao WHERE id = ?", (jid,)).fetchone()
    job = fila._row_para_job(row)
    assert job.tentativas == 2
    fila.reservar_job(conn, jid)
    assert fila.processar_job(conn, job, primario_falha, fallback_ok) == "fallback"
    assert chamadas["fallback"] == 1
    row = conn.execute("SELECT status, usou_fallback FROM fila_impressao WHERE id = ?", (jid,)).fetchone()
    assert row["status"] == "impresso" and row["usou_fallback"] == 1
