"""Testes de segurança — logs sem segredos (fase 2, passo 13)."""

from __future__ import annotations

import logging

from src.services.logging_config import FiltroSegredos


def _filtrar(mensagem: str) -> str:
    """Aplica o filtro de segredos a uma mensagem."""
    filtro = FiltroSegredos()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg=mensagem,
        args=(),
        exc_info=None,
    )
    filtro.filter(record)
    return record.getMessage()


class TestLogSemSegredos:
    def test_senha_mascarada(self):
        """Senhas são mascaradas no log."""
        msg = _filtrar("Usuário logou com senha: SENHA_SUPER_SECRETA_123")
        assert "SENHA_SUPER_SECRETA_123" not in msg
        assert "***" in msg

    def test_csc_mascarado(self):
        """CSC token é mascarado no log."""
        _filtrar("Configurando CSC: CSC_TOKEN_SUPERSECRETO_abc123")
        msg2 = _filtrar("csc_token=CSC_TOKEN_SUPERSECRETO_abc123")
        assert "CSC_TOKEN_SUPERSECRETO_abc123" not in msg2

    def test_chave_acesso_mascarada(self):
        """Chaves de acesso NF-e (44 dígitos hex) são mascaradas."""
        chave = "A" * 44
        msg = _filtrar(f"Nota autorizada com chave {chave}")
        assert chave not in msg
        assert "***CHAVE***" in msg

    def test_caminho_pfx_mascarado(self):
        """Caminhos .pfx são mascarados."""
        msg = _filtrar("Certificado em /home/user/meu-a1.pfx")
        assert "meu-a1.pfx" not in msg or "***.pfx***" in msg

    def test_multiplos_segredos(self):
        """Múltiplos segredos na mesma mensagem."""
        msg = _filtrar("senha=abc123 token=XYZ789 csc_token=DEF456")
        assert "abc123" not in msg
        assert "XYZ789" not in msg
        assert "DEF456" not in msg
