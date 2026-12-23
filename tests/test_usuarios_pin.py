"""PIN rápido de usuário: único entre usuários ativos e validado antes de gravar."""

import pytest

from src.db import database
from src.db.repos import usuarios as usuarios_repo
from src.domain.erros import DuplicateError, ValidationError


@pytest.fixture
def conn(tmp_path):
    c = database.connect(tmp_path / "pin.db")
    database.migrate(c)
    yield c
    c.close()


def test_pin_repetido_e_recusado(conn):
    a = usuarios_repo.criar(conn, "Ana", "ana", "senhaforte1", "caixa")
    b = usuarios_repo.criar(conn, "Bia", "bia", "senhaforte2", "garcom")
    usuarios_repo.definir_pin(conn, a, "1234")
    with pytest.raises(DuplicateError):
        usuarios_repo.definir_pin(conn, b, "1234")
    assert usuarios_repo.autenticar_pin(conn, "1234").id == a


def test_redefinir_o_proprio_pin_nao_conflita(conn):
    a = usuarios_repo.criar(conn, "Ana", "ana", "senhaforte1", "caixa")
    usuarios_repo.definir_pin(conn, a, "1234")
    usuarios_repo.definir_pin(conn, a, "1234")  # mesmo usuário
    assert usuarios_repo.pin_disponivel(conn, "1234", exceto_usuario_id=a)


def test_pin_invalido_nao_grava(conn):
    a = usuarios_repo.criar(conn, "Ana", "ana", "senhaforte1", "caixa")
    with pytest.raises(ValidationError):
        usuarios_repo.definir_pin(conn, a, "12")
    assert conn.execute("SELECT pin_hash FROM usuarios WHERE id = ?", (a,)).fetchone()[0] is None
