"""Estilo do Qt Quick Controls: Breeze (org.kde.desktop) precisa prevalecer."""

from src.ui.estilo import ESTILO_PADRAO, VARIAVEL, aplicar_estilo, estilo_ok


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


def test_detecta_fallback_para_fusion():
    assert estilo_ok("org.kde.desktop")
    assert estilo_ok("  ORG.KDE.DESKTOP ")
    assert not estilo_ok("Fusion")
    assert not estilo_ok("")
