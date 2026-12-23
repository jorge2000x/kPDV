"""Serviço de relatórios: formato dos blocos da tela (banco vazio e com conexão real)."""

from __future__ import annotations

import pytest

from src.db import database
from src.services import relatorios_service


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "rel.db")
    database.migrate(c)
    yield c
    c.close()


def test_dashboard_banco_vazio_tem_todos_os_blocos(conn):
    dados = relatorios_service.relatorios_dashboard(conn, 7)
    assert set(dados) == {
        "faturamento",
        "curvaAbc",
        "ticketMedio",
        "vendasPeriodo",
        "vendasForma",
        "vendasOperador",
        "auditoria",
    }
    assert isinstance(dados["vendasPeriodo"], dict)
    assert dados["vendasPeriodo"]["total"] == "R$ 0,00"


def test_info_sistema_tem_contagens_mesmo_sem_tabelas_extras(conn):
    info = relatorios_service.info_sistema(conn)
    assert info["notas_contingencia"] == 0
    assert info["fila_pendente"] == 0
    assert "python" in info
