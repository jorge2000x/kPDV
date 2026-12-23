"""Regras do CSC (Código de Segurança do Contribuinte) da NFC-e."""

from __future__ import annotations


def validar_csc(csc_id: str, token_novo: str, tem_token_salvo: bool) -> bool:
    """Valida o CSC informado e diz se o token deve ser gravado.

    Retorna ``True`` quando o token informado deve substituir o salvo e
    ``False`` quando o campo de token ficou vazio e o token atual deve ser
    mantido (caso comum: trocar só o CSC ID).

    Levanta ``ValueError`` com mensagem para o usuário quando o CSC ID está
    vazio ou quando não há token salvo nem token informado.
    """
    if not csc_id.strip():
        raise ValueError("Informe o CSC ID")
    if token_novo.strip():
        return True
    if not tem_token_salvo:
        raise ValueError("Informe o CSC Token")
    return False
