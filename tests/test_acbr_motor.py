import itertools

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


def test_emissao_concorrente_nao_intercala_sequencia(tmp_path):
    """Duas emissões simultâneas não podem intercalar etapas da sessão (lock de operação inteira)."""
    import threading
    import time

    from src.services.fiscal_service import StatusNota

    motor = AcbrMotor(caminho_lib=tmp_path / "fake.so")
    motor._lib = object()  # sentinela: _carregar_sem_lock retorna sem tocar a .so
    motor._inicializado = True
    motor._emitente_config = {}

    sequencia: list[tuple[int, str]] = []
    trava = threading.Lock()

    def chamar_falso(nome, *args):
        with trava:
            sequencia.append((threading.get_ident(), nome))
        if nome == "NFE_LimparLista":
            time.sleep(0.05)  # janela onde a outra thread tentaria intercalar
        return 0

    motor._chamar_sem_lock = chamar_falso
    motor._ultimo_retorno_sem_lock = lambda: (0, "Autorizado o uso da NF-e cStat 100")
    motor._ler_xml_gerado = lambda payload: "<xml/>"
    ini = tmp_path / "nota.ini"
    ini.write_text("[Geral]\n", encoding="utf-8")
    motor._payload_para_ini = lambda payload, contingencia=False: str(ini)

    resultados = {}

    def worker(tag):
        resultados[tag] = motor.emitir({})

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert all(r.status == StatusNota.AUTORIZADA for r in resultados.values())
    esperado = ["NFE_LimparLista", "NFE_CarregarINI", "NFE_Assinar", "NFE_Enviar"]
    threads_seq = [tid for tid, _ in sequencia]
    trocas = sum(1 for a, b in itertools.pairwise(threads_seq) if a != b)
    assert trocas == 1  # uma emissão inteira, depois a outra — sem intercalar
    metade = len(esperado)
    assert [n for _, n in sequencia[:metade]] == esperado
    assert [n for _, n in sequencia[metade:]] == esperado
