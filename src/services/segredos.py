"""Gerenciamento de segredos no keyring do sistema com fallback em arquivo 0600. Plano 12."""

from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger("kpdv.keyring")

try:
    import keyring
    _KEYRING_DISPONIVEL = True
except ImportError:
    _KEYRING_DISPONIVEL = False
    logger.warning("keyring não instalado — segredos ficarão em arquivo 0600")


def _arquivo_segredo(chave: str) -> Path:
    from src import config
    pasta = config.data_dir() / ".segredos"
    pasta.mkdir(parents=True, exist_ok=True)
    os.chmod(pasta, 0o700)
    return pasta / f"{chave}.secret"


def salvar_segredo(chave: str, valor: str) -> bool:
    """Salva segredo no keyring. Retorna True se salvo no keyring."""
    if not _KEYRING_DISPONIVEL:
        return False
    try:
        keyring.set_password("kpdv", chave, valor)
        return True
    except Exception as e:  # noqa: BLE001 — keyring pode levantar vários tipos de erro
        logger.warning(f"Falha ao salvar no keyring: {e}")
        return False


def obter_segredo(chave: str) -> str | None:
    """Obtém segredo do keyring. Retorna None se não disponível."""
    if not _KEYRING_DISPONIVEL:
        return None
    try:
        return keyring.get_password("kpdv", chave)
    except Exception as e:  # noqa: BLE001 — keyring pode levantar vários tipos de erro
        logger.warning(f"Falha ao ler do keyring: {e}")
        return None


def deletar_segredo(chave: str) -> None:
    if not _KEYRING_DISPONIVEL:
        return
    try:
        keyring.delete_password("kpdv", chave)
    except Exception as e:  # noqa: BLE001 — keyring pode levantar vários tipos de erro
        logger.debug(f"Falha ao deletar segredo {chave}: {e}")


def salvar_segredo_com_fallback(chave: str, valor: str) -> str:
    """Salva segredo no keyring ou em arquivo 0600. Retorna marcador."""
    if salvar_segredo(chave, valor):
        return f"keyring:{chave}"
    arq = _arquivo_segredo(chave)
    arq.write_text(valor, encoding="utf-8")
    os.chmod(arq, 0o600)
    return f"file:{chave}"


def obter_segredo_com_fallback(marcador: str | None) -> str | None:
    """Obtém segredo a partir do marcador (keyring: ou file:).

    Marcador sem prefixo é legado plaintext gravado direto no banco por
    versões antigas — devolvido como está para não perder o segredo; toda
    escrita nova usa ``salvar_segredo_com_fallback`` (keyring/arquivo 0600).
    Se o keyring não tiver o valor, tenta o arquivo de fallback de quebra.
    """
    if not marcador:
        return None
    if marcador.startswith("keyring:"):
        valor = obter_segredo(marcador.split(":", 1)[1])
        if valor is not None:
            return valor
        arq = _arquivo_segredo(marcador.split(":", 1)[1])
        return arq.read_text(encoding="utf-8") if arq.exists() else None
    if marcador.startswith("file:"):
        arq = _arquivo_segredo(marcador.split(":", 1)[1])
        return arq.read_text(encoding="utf-8") if arq.exists() else None
    return marcador


def salvar_senha_certificado(senha: str) -> str:
    """Salva senha do certificado A1. Retorna marcador para o banco."""
    return salvar_segredo_com_fallback("a1", senha)


def obter_senha_certificado(marcador: str | None) -> str | None:
    """Obtém senha do certificado a partir do marcador do banco."""
    return obter_segredo_com_fallback(marcador)


def salvar_csc_token(token: str) -> str:
    """Salva CSC token. Retorna marcador para o banco."""
    return salvar_segredo_com_fallback("csc_token", token)


def obter_csc_token(marcador: str | None) -> str | None:
    """Obtém CSC token a partir do marcador do banco."""
    return obter_segredo_com_fallback(marcador)
