"""Estilo do Qt Quick Controls: Breeze (org.kde.desktop) precisa prevalecer."""

from src.ui.estilo import ESTILO_PADRAO, MODULO_ESTILO, VARIAVEL, aplicar_estilo, raiz_com_modulo_estilo


def test_forca_breeze_mesmo_com_fusion_exportado():
    ambiente = {VARIAVEL: "Fusion"}
    assert aplicar_estilo(ambiente) == ESTILO_PADRAO
    assert ambiente[VARIAVEL] == ESTILO_PADRAO


def test_define_quando_ausente():
    ambiente: dict[str, str] = {}
    aplicar_estilo(ambiente)
    assert ambiente[VARIAVEL] == ESTILO_PADRAO


def test_override_explicito_para_testes():
    ambiente = {"KPDV_ESTILO_QML": "Fusion"}
    assert aplicar_estilo(ambiente) == "Fusion"


def test_acha_raiz_que_tem_o_modulo(tmp_path):
    sem = tmp_path / "sem"
    com = tmp_path / "com"
    (com / MODULO_ESTILO).mkdir(parents=True)
    assert raiz_com_modulo_estilo([sem, com]) == com


def test_sem_modulo_em_nenhuma_raiz(tmp_path):
    assert raiz_com_modulo_estilo([tmp_path / "x", tmp_path / "y"]) is None
