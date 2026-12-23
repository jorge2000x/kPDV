"""Testes do repositório de notas fiscais (plano 08/09)."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import notas
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain.erros import ResourceNotFoundError, StateError


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture()
def setup_completo(conn):
    uid = usuarios_repo.criar(conn, "Operador", "op", "senha123", "caixa")
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    cid = produtos_repo.criar_categoria(conn, "Lanches")
    pid = produtos_repo.criar_produto(conn, cid, "X-Burguer", 1990, "16810100", "102")
    pedido_id = pedidos_repo.abrir_pedido(conn, "balcao", tid)
    from decimal import Decimal

    pedidos_repo.adicionar_item(conn, pedido_id, pid, Decimal(1), 1990)
    pedidos_repo.recalcular(conn, pedido_id)
    return {"pedido_id": pedido_id, "turno_id": tid, "usuario_id": uid}


class TestNotasRepo:
    def test_criar_pendente(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], serie=1, numero=1, ambiente=2)
        nota = notas.obter_nota(conn, nid)
        assert nota.status == "pendente"
        assert nota.serie == 1
        assert nota.numero == 1
        assert nota.ambiente == 2
        assert nota.tipo_emissao == 1

    def test_obter_por_pedido(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        nota = notas.obter_nota_por_pedido(conn, setup_completo["pedido_id"])
        assert nota.id == nid

    def test_atualizar_autorizada(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_autorizada(
            conn,
            nid,
            chave_acesso="12345678901234567890123456789012345678901234",
            protocolo="123456789012345",
            url_qrcode="https://sefaz.pb.gov.br/qrcode",
            caminho_xml="/tmp/nota.xml",
        )
        nota = notas.obter_nota(conn, nid)
        assert nota.status == "autorizada"
        assert nota.codigo_status_sefaz == "100"
        assert nota.chave_acesso is not None
        assert nota.protocolo is not None

    def test_atualizar_rejeitada(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_rejeitada(conn, nid, cstat="204", motivo="Duplicate NF-e")
        nota = notas.obter_nota(conn, nid)
        assert nota.status == "rejeitada"
        assert nota.codigo_status_sefaz == "204"
        assert nota.tentativas_envio == 1

    def test_atualizar_contingencia(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_contingencia(conn, nid, chave_acesso="contingencia123", caminho_xml="/tmp/cont.xml")
        nota = notas.obter_nota(conn, nid)
        assert nota.status == "contingencia"
        assert nota.tipo_emissao == 9

    def test_listar_por_status(self, conn, setup_completo):
        nid1 = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_autorizada(conn, nid1, "chave1", "proc1", None, "/tmp/1.xml")
        notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 2, 2)
        notas_atualizadas = notas.listar_notas(conn, status="autorizada")
        assert len(notas_atualizadas) == 1
        assert notas_atualizadas[0].id == nid1

    def test_notas_pendentes_reconciliar(self, conn, setup_completo):
        notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 2, 2)
        pendentes = notas.notas_pendentes_reconciliar(conn)
        assert len(pendentes) == 2

    def test_notas_contingencia_para_reenviar(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_contingencia(conn, nid, "chave", "/tmp/xml")
        para_reenviar = notas.notas_contingencia_para_reenviar(conn)
        assert len(para_reenviar) == 1
        assert para_reenviar[0].id == nid

    def test_cancelar_nota(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        notas.atualizar_autorizada(conn, nid, "chave", "proc", None, "/tmp/xml")
        notas.cancelar_nota(
            conn,
            nid,
            justificativa="Erro na emissão",
            protocolo_cancelamento="proc_cancel",
            caminho_xml_cancelamento="/tmp/cancel.xml",
        )
        nota = notas.obter_nota(conn, nid)
        assert nota.status == "cancelada"
        assert nota.justificativa_cancelamento == "Erro na emissão"

    def test_cancelar_nota_pendente_erro(self, conn, setup_completo):
        nid = notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 1, 2)
        with pytest.raises(StateError):
            notas.cancelar_nota(
                conn,
                nid,
                justificativa="x",
                protocolo_cancelamento="y",
                caminho_xml_cancelamento="z",
            )

    def test_inutilizar_numeracao(self, conn, setup_completo):
        # Cria notas pendentes nos números 5 e 6
        notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 5, 2)
        notas.criar_pendente(conn, setup_completo["pedido_id"], 1, 6, 2)
        iid = notas.inutilizar_numeracao(
            conn,
            serie=1,
            numero_inicial=5,
            numero_final=6,
            ambiente=2,
            justificativa="Numeração pulada",
        )
        assert iid > 0
        notas_inutilizadas = notas.listar_notas(conn, status="inutilizada")
        assert len(notas_inutilizadas) == 2

    def test_obter_inexistente(self, conn):
        with pytest.raises(ResourceNotFoundError):
            notas.obter_nota(conn, 999)
