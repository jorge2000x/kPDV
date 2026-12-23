"""Janelas de período dos filtros de Notas (domínio puro)."""

from __future__ import annotations

from datetime import date

import pytest

from src.domain.periodo import intervalo_periodo


def test_todos_nao_filtra():
    assert intervalo_periodo("todos", date(2026, 12, 20)) is None


def test_hoje_cobre_so_o_dia():
    assert intervalo_periodo("hoje", date(2026, 12, 20)) == ("2026-12-20", "2026-12-21")


def test_7d_inclui_hoje_e_seis_dias_antes():
    assert intervalo_periodo("7d", date(2026, 12, 20)) == ("2026-12-14", "2026-12-21")


def test_mes_atual():
    assert intervalo_periodo("mes_atual", date(2026, 12, 20)) == ("2026-12-01", "2027-01-01")


def test_mes_anterior_em_janeiro_volta_para_dezembro_do_ano_anterior():
    assert intervalo_periodo("mes_anterior", date(2026, 1, 15)) == ("2025-12-01", "2026-01-01")


def test_mes_anterior_em_marco_considera_fevereiro_com_28_dias():
    assert intervalo_periodo("mes_anterior", date(2026, 3, 5)) == ("2026-02-01", "2026-03-01")


def test_periodo_desconhecido_recusado():
    with pytest.raises(ValueError):
        intervalo_periodo("ontem", date(2026, 12, 20))
