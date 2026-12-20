"""Validação do layout da mesa (posição/tamanho/setor) no repositório."""

import math

import pytest

from src.db import database
from src.db.repos import mesas as mesas_repo
from src.domain.erros import ValidationError


@pytest.fixture
def conn(tmp_path):
    c = database.connect(tmp_path / "layout.db")
    database.migrate(c)
    yield c
    c.close()


def _mesa(conn):
    return mesas_repo.criar_mesa(conn, 1, "Mesa 1")


@pytest.mark.parametrize(
    "x,y,w,h",
    [
        (0, 0, 0, 100),
        (0, 0, 100, 0),
        (-1, 0, 100, 100),
        (0, -5, 100, 100),
        (math.nan, 0, 100, 100),
        (0, 0, math.inf, 100),
    ],
)
def test_layout_invalido_rejeitado(conn, x, y, w, h):
    mesa_id = _mesa(conn)
    with pytest.raises(ValidationError):
        mesas_repo.atualizar_layout(conn, mesa_id, x, y, w, h, "Salão")


def test_layout_valido_gravado(conn):
    mesa_id = _mesa(conn)
    mesas_repo.atualizar_layout(conn, mesa_id, 10, 20, 120, 80, "Varanda")
    row = conn.execute("SELECT x, y, w, h, area FROM mesas WHERE id = ?", (mesa_id,)).fetchone()
    assert (row[0], row[1], row[2], row[3], row[4]) == (10, 20, 120, 80, "Varanda")
