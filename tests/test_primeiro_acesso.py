"""Primeiro acesso: sem admin, cria-se o primeiro; depois, não se cria outro pelo setup."""

import pytest

from src.db import database
from src.domain.erros import ValidationError
from src.services.assistente import AssistentePrimeiroUso


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "pa.db")
    database.migrate(c)
    yield c
    c.close()


def test_sem_usuario_nao_tem_admin(conn):
    assert AssistentePrimeiroUso(conn).tem_admin() is False


def test_cria_primeiro_admin(conn):
    svc = AssistentePrimeiroUso(conn)
    svc.criar_admin("Jorge", "jorge", "senha-forte-123")
    assert svc.tem_admin() is True


def test_nao_cria_segundo_admin_pelo_setup(conn):
    svc = AssistentePrimeiroUso(conn)
    svc.criar_admin("Jorge", "jorge", "senha-forte-123")
    with pytest.raises(ValidationError):
        svc.criar_admin("Outro", "outro", "senha-forte-456")


def test_nome_obrigatorio(conn):
    with pytest.raises(ValidationError):
        AssistentePrimeiroUso(conn).criar_admin("   ", "jorge", "senha-forte-123")
