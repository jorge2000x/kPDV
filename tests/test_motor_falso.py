"""Testes com MotorFalso — emissão, contingência, reconciliação, cancelamento (fase 3, passo 7)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import mesas as mesas_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import pagamento as pgto
from src.services.motores.falso import MotorFalso


@pytest.fixture
def conn():
    c = database.connect(":memory:")
    database.migrate(c)
    yield c
    c.close()


@pytest.fixture
def setup(conn):
    uid = usuarios_repo.criar(conn, "Test", "test", "senha12345", "admin")
    tid = caixa_repo.abrir_turno(conn, uid, valor_inicial_centavos=10000)
    cat = produtos_repo.criar_categoria(conn, "Test", setor_impressao="cozinha")
    prod = produtos_repo.criar_produto(conn, cat, "Produto", 1000, "12345678", "102")
    mid = mesas_repo.criar_mesa(conn, 1, "Mesa 1")
    pid = pedidos_repo.abrir_pedido(conn, "salao", tid, mesa_id=mid)
    pedidos_repo.adicionar_item(conn, pid, prod, Decimal(1), 1000)
    pedidos_repo.recalcular(conn, pid)
    pedidos_repo.fechar_pedido(conn, pid, [pgto.Pagamento("dinheiro", 1000)])
    return {"uid": uid, "tid": tid, "pid": pid}


class TestMotorFalsoEmissao:
    def test_emitir_autorizada(self, conn, setup):
        """MotorFalso retorna autorizada quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"
        resultado = motor.emitir({"numero": 1, "serie": 1})
        assert resultado.status.value == "autorizada"
        assert len(resultado.chave_acesso) == 44
        assert resultado.protocolo is not None

    def test_emitir_rejeitada(self, conn, setup):
        """MotorFalso retorna rejeitada quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "rejeitada"
        resultado = motor.emitir({"numero": 1, "serie": 1})
        assert resultado.status.value == "rejeitada"
        assert resultado.codigo_status_sefaz == "999"

    def test_emitir_erro_rede(self, conn, setup):
        """MotorFalso retorna erro de rede quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "erro_rede"
        resultado = motor.emitir({"numero": 1, "serie": 1})
        assert resultado.status.value == "contingencia"
        assert resultado.erro_de_rede is True

    def test_emitir_contingencia(self, conn, setup):
        """MotorFalso retorna contingência quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "contingencia"
        resultado = motor.emitir({"numero": 1, "serie": 1}, contingencia=True)
        assert resultado.status.value == "contingencia"
        assert resultado.erro_de_rede is True


class TestMotorFalsoCancelamento:
    def test_cancelar_autorizada(self, conn, setup):
        """Cancelamento é autorizado quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"
        resultado = motor.cancelar("1" * 44, "141000000000001", " JUSTIFICATIVA TESTE ")
        assert resultado.status.value == "cancelada"
        assert resultado.codigo_status_sefaz == "135"

    def test_cancelar_rejeitado(self, conn, setup):
        """Cancelamento é rejeitado quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "rejeitada"
        resultado = motor.cancelar("1" * 44, "141000000000001", "JUST")
        assert resultado.status.value == "rejeitada"


class TestMotorFalsoInutilizacao:
    def test_inutilizar_autorizada(self, conn, setup):
        """Inutilização é autorizada quando configurado."""
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"
        resultado = motor.inutilizar(1, 1, 10, "JUSTIFICATIVA TESTE")
        assert resultado.status.value == "inutilizada"
        assert resultado.codigo_status_sefaz == "102"


class TestMotorFalsoReenvio:
    def test_transmitir_contingencia_autorizada(self, conn, setup):
        """Reenvio de contingência autorizado."""
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"
        resultado = motor.transmitir_contingencia("<NFe>...</NFe>")
        assert resultado.status.value == "autorizada"

    def test_transmitir_duplicada(self, conn, setup):
        """Reenvio retorna cStat 204 (duplicidade)."""
        motor = MotorFalso()
        motor.proximo_resultado = "duplicada"
        resultado = motor.transmitir_contingencia("<NFe>...</NFe>")
        assert resultado.codigo_status_sefaz == "204"

    def test_status_servico_online(self, conn, setup):
        """Status do serviço online."""
        motor = MotorFalso()
        resultado = motor.status_servico()
        assert resultado.codigo_status_sefaz == "107"

    def test_status_servico_offline(self, conn, setup):
        """Status do serviço offline (erro de rede)."""
        motor = MotorFalso()
        motor.proximo_resultado = "erro_rede"
        resultado = motor.status_servico()
        assert resultado.erro_de_rede is True


class TestMotorFalsoConsultar:
    def test_consultar_autorizada(self, conn, setup):
        """Consulta retorna autorizada."""
        motor = MotorFalso()
        motor.proximo_resultado = "autorizada"
        resultado = motor.consultar("1" * 44)
        assert resultado.status.value == "autorizada"

    def test_consultar_nao_encontrada(self, conn, setup):
        """Consulta retorna rejeitada quando não encontrada."""
        motor = MotorFalso()
        motor.proximo_resultado = "rejeitada"
        resultado = motor.consultar("1" * 44)
        assert resultado.status.value == "rejeitada"


class TestMotorFalsoChamadas:
    def test_registra_chamadas(self, conn, setup):
        """MotorFalso registra todas as chamadas."""
        motor = MotorFalso()
        motor.emitir({})
        motor.cancelar("x", "y", "z")
        motor.inutilizar(1, 1, 2, "just")
        motor.status_servico()
        motor.consultar("x")
        assert "emitir" in motor.chamadas
        assert "cancelar" in motor.chamadas
        assert "inutilizar" in motor.chamadas
        assert "status_servico" in motor.chamadas
        assert "consultar" in motor.chamadas
