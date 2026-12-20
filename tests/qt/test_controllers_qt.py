"""Controllers com Qt real (pytest-qt / qtbot): sinais e slots do primeiro acesso.

Roda só no job qml do CI (PySide6 real + pytest-qt). Fora dele o módulo é pulado.
"""

from __future__ import annotations

import pytest

pytest.importorskip("pytestqt")  # módulo do pytest-qt (o plugin se chama "qt")
pytestmark = pytest.mark.qt


@pytest.fixture
def conn_migrado(tmp_path):
    from src.db import database

    c = database.connect(tmp_path / "setup.db")
    database.migrate(c)
    yield c
    c.close()


def test_precisa_admin_em_banco_vazio(qtbot, conn_migrado):
    from src.controllers.setup_controller import SetupController

    ctrl = SetupController(conn_migrado)
    assert ctrl.precisaAdmin is True


def test_senhas_diferentes_emitem_erro(qtbot, conn_migrado):
    from src.controllers.setup_controller import SetupController

    ctrl = SetupController(conn_migrado)
    with qtbot.waitSignal(ctrl.erro, timeout=2000) as bloqueio:
        ctrl.criarAdmin("Ana", "ana", "senha-1", "senha-2")
    assert bloqueio.args == ["As senhas não conferem"]


def test_criar_admin_emite_sucesso_e_encerra_primeiro_acesso(qtbot, conn_migrado):
    from src.controllers.setup_controller import SetupController

    ctrl = SetupController(conn_migrado)
    with qtbot.waitSignal(ctrl.adminCriado, timeout=2000):
        ctrl.criarAdmin("Ana", "ana", "senha-forte-1", "senha-forte-1")
    assert ctrl.precisaAdmin is False


def test_segundo_admin_e_recusado_com_erro(qtbot, conn_migrado):
    from src.controllers.setup_controller import SetupController

    ctrl = SetupController(conn_migrado)
    ctrl.criarAdmin("Ana", "ana", "senha-forte-1", "senha-forte-1")
    with qtbot.waitSignal(ctrl.erro, timeout=2000) as bloqueio:
        ctrl.criarAdmin("Bia", "bia", "senha-forte-2", "senha-forte-2")
    assert "já existe um administrador" in bloqueio.args[0]


def test_parse_dinheiro_respeita_separador_de_milhar(qtbot, conn_migrado):
    """Regressão: '1.234,56' virava R$ 1,23 quando o QML só trocava a vírgula."""
    from src.controllers.cadastros_controller import CadastrosController

    ctrl = CadastrosController(conn_migrado)
    assert ctrl.parseDinheiro("1.234,56") == 123456
    assert ctrl.parseDinheiro("12,5") == 1250
    assert ctrl.parseDinheiro("") == 0
    assert ctrl.parseDinheiro("abc") == 0
