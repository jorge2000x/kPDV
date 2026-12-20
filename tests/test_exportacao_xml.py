"""Exportação para o contador e pacote de suporte: arquivos saem com conteúdo esperado."""

from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from src.db import database
from src.services import exportacao_xml as exp


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "exp.db")
    database.migrate(c)
    yield c
    c.close()


def test_exportar_mes_sem_notas_gera_arquivo(conn, tmp_path):
    destino = exp.exportar_mes(conn, "2026-12", tmp_path / "saida")
    assert isinstance(destino, Path)
    assert destino.exists()
    assert destino.suffix == ".zip"
    with zipfile.ZipFile(destino) as z:
        assert z.namelist(), "pacote mensal deve conter ao menos um arquivo de índice"


def test_fechamento_contador_gera_arquivo(conn, tmp_path):
    destino = exp.fechamento_contador(conn, "2026-12", tmp_path / "saida")
    assert destino.exists()


def test_pacote_suporte_nao_inclui_segredos(conn, tmp_path):
    destino = exp.gerar_pacote_suporte(conn, tmp_path / "saida")
    assert destino.exists()
    with zipfile.ZipFile(destino) as z:
        nomes = " ".join(z.namelist()).lower()
        assert "keyring" not in nomes
        for nome in z.namelist():
            if nome.endswith((".txt", ".csv", ".json", ".log")):
                conteudo = z.read(nome).decode("utf-8", "replace").lower()
                assert "senha_certificado" not in conteudo
