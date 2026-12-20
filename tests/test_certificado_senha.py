"""A senha do PFX nunca pode aparecer em argv (visível via `ps`)."""

from __future__ import annotations

import subprocess

import pytest

from src.services import certificate_store


def test_senha_pfx_nao_vai_no_argv(monkeypatch, tmp_path):
    pfx = tmp_path / "cert.pfx"
    pfx.write_bytes(b"x")
    senha = "segredo-muito-unico-123"
    capturados: list[tuple[list[str], dict]] = []

    def fake_run(args, **kwargs):
        capturados.append((list(args), kwargs))
        return subprocess.CompletedProcess(args, 1, stdout="", stderr="")

    monkeypatch.setattr(certificate_store.shutil, "which", lambda _n: "/usr/bin/openssl")
    monkeypatch.setattr(certificate_store.subprocess, "run", fake_run)

    certificate_store.analisar_certificado(pfx, senha)

    assert capturados, "openssl deveria ter sido chamado"
    for args, _ in capturados:
        assert all(senha not in a for a in args), "senha vazou para argv"
    primeiro_args, primeiro_kwargs = capturados[0]
    assert "env:KPDV_PFX_SENHA" in primeiro_args
    assert primeiro_kwargs["env"]["KPDV_PFX_SENHA"] == senha


@pytest.mark.parametrize("caminho", [None, ""])
def test_sem_caminho_nao_chama_openssl(monkeypatch, caminho):
    def nao_deve_chamar(*_a, **_k):
        raise AssertionError("não deveria chamar subprocess")

    monkeypatch.setattr(certificate_store.subprocess, "run", nao_deve_chamar)
    assert certificate_store.analisar_certificado(caminho, "x")["cnpj"] is None
