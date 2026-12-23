"""Exceções de domínio do kPDV.

Repositórios e services levantam estas exceções em vez de `sqlite3.IntegrityError`
ou `ValueError` genéricos, para que a UI possa mostrar mensagens úteis em PT-BR.
"""

from __future__ import annotations


class RegraDeNegocioError(Exception):
    """Erro de regra de negócio (validação, estado inválido, etc.)."""


class ResourceNotFoundError(RegraDeNegocioError):
    """Entidade não encontrada."""


class DuplicateError(RegraDeNegocioError):
    """Violação de unicidade (código já existe, login já existe, etc.)."""


class ValidationError(RegraDeNegocioError):
    """Dados inválidos (NCM, CFOP, valor monetário, etc.)."""


class StateError(RegraDeNegocioError):
    """Operação inválida para o estado atual (caixa fechado, nota autorizada, etc.)."""


class InvalidTransitionError(StateError):
    """Transição de estado inválida na máquina de estados do pedido/item (M2/V-1)."""


# Nome curto usado na especificação (§8.3 V-1).
InvalidTransition = InvalidTransitionError
