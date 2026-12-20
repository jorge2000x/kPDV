"""O contrato MotorFiscal cobre o caminho NF-e 55: motor indisponível rejeita, não quebra."""

from __future__ import annotations

from src.services.fiscal_service import StatusNota
from src.services.motores import MotorIndisponivel
from src.services.motores.falso import MotorFalso


def test_motor_indisponivel_rejeita_nfe55_sem_excecao():
    resultado = MotorIndisponivel().emitir_nfe55({})
    assert resultado.status == StatusNota.REJEITADA
    assert "indisponível" in resultado.motivo_sefaz


def test_motor_falso_implementa_nfe55():
    motor = MotorFalso()
    resultado = motor.emitir_nfe55({})
    assert resultado.status in StatusNota
