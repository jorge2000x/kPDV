"""Regras do CSC da NFC-e (domínio puro, sem Qt)."""

from __future__ import annotations

import pytest

from src.domain.csc import validar_csc


def test_token_novo_substitui_o_salvo():
    assert validar_csc("000001", "token-novo", tem_token_salvo=True) is True


def test_token_vazio_mantem_o_salvo_ao_trocar_so_o_id():
    # Regressão: salvar só o CSC ID apagava o token gravado.
    assert validar_csc("000002", "", tem_token_salvo=True) is False


def test_token_so_com_espacos_conta_como_vazio():
    assert validar_csc("000002", "   ", tem_token_salvo=True) is False


def test_primeiro_cadastro_exige_token():
    with pytest.raises(ValueError, match="CSC Token"):
        validar_csc("000001", "", tem_token_salvo=False)


def test_csc_id_vazio_recusado():
    with pytest.raises(ValueError, match="CSC ID"):
        validar_csc("  ", "token", tem_token_salvo=True)
