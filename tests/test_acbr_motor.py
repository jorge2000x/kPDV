import pytest

from src.services.motores.acbr import AcbrLibError, AcbrMotor, localizar_biblioteca


def test_localiza_lib_em_kpdv_libs_dir(tmp_path, monkeypatch):
    (tmp_path / "libacbrnfe64.so").write_bytes(b"")
    monkeypatch.setenv("KPDV_LIBS_DIR", str(tmp_path))
    assert localizar_biblioteca() == tmp_path / "libacbrnfe64.so"


def test_sem_lib_retorna_none(tmp_path, monkeypatch):
    monkeypatch.setenv("KPDV_LIBS_DIR", str(tmp_path))
    resultado = localizar_biblioteca()
    if resultado is not None:  # há uma .so real em libs/ nesta máquina
        assert resultado.parent != tmp_path
        pytest.skip("lib real presente em libs/")
    assert resultado is None


def test_carregar_sem_lib_da_erro_claro(tmp_path, monkeypatch):
    monkeypatch.setenv("KPDV_LIBS_DIR", str(tmp_path))
    motor = AcbrMotor(caminho_lib=None)
    if motor.disponivel:  # há uma .so real em libs/ nesta máquina
        pytest.skip("lib real presente")
    with pytest.raises(AcbrLibError, match="não encontrada"):
        motor.carregar()


def test_arquivo_invalido_nao_carrega(tmp_path):
    falsa = tmp_path / "libacbrnfe64.so"
    falsa.write_bytes(b"isto nao e um ELF")
    with pytest.raises(AcbrLibError, match="Falha ao carregar"):
        AcbrMotor(caminho_lib=falsa).carregar()


@pytest.mark.parametrize("metodo", ["emitir", "transmitir_contingencia", "cancelar", "inutilizar", "status_servico"])
def test_contrato_motor_fiscal_exposto(metodo):
    assert callable(getattr(AcbrMotor, metodo))


def test_emitir_sem_lib_retorna_rejeitada():
    """Sem a .so, emitir deve retornar REJEITADA com mensagem clara (não NotImplementedError)."""
    from src.services.fiscal_service import StatusNota
    motor = AcbrMotor(caminho_lib=None)
    resultado = motor.emitir({})
    assert resultado.status == StatusNota.REJEITADA
    assert "ACBrLib" in resultado.motivo_sefaz or "não encontrada" in resultado.motivo_sefaz
