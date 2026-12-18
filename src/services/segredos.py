"""Gerenciamento de segredos no keyring do sistema. Plano 12."""

from __future__ import annotations

import logging

logger = logging.getLogger("kpdv.keyring")

try:
    import keyring
    _KEYRING_DISPONIVEL = True
except ImportError:
    _KEYRING_DISPONIVEL = False
    logger.warning("keyring não instalado — segredos ficarão em arquivo 0600")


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


def salvar_senha_certificado(senha: str) -> str:
    """Salva senha do certificado A1. Retorna marcador para o banco.

    Se keyring disponível: salva no keyring e retorna 'keyring:a1'.
    Senão: retorna None (chamador deve salvar em arquivo 0600).
    """
    if salvar_segredo("a1", senha):
        return "keyring:a1"
    return None  # fallback: arquivo 0600


def obter_senha_certificado(marcador: str | None) -> str | None:
    """Obtém senha do certificado a partir do marcador do banco."""
    if marcador == "keyring:a1":
        return obter_segredo("a1")
    return None  # marcador não reconhecido ou fallback em arquivo
