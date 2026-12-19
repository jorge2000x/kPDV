"""Matriz de permissões persistida (roles/permissions) — tela de permissões M1/C-2.

Fonte da verdade em runtime continua ``seguranca.exigir_papel``: com ``conn``,
ela consulta estas tabelas para as chaves do catálogo granular
(``seguranca.PERMISSAO_CATALOGO``); sem linha no banco, vale a matriz hardcoded.
"""

from __future__ import annotations

import sqlite3

from src.db.database import transaction
from src.domain import seguranca as seg
from src.domain.erros import ValidationError

_ORDEM_PAPEIS = {"admin": 0, "caixa": 1, "gerente": 2, "garcom": 3}


def listar_papeis(conn: sqlite3.Connection) -> list[str]:
    """Papéis cadastrados na matriz (fallback: papéis de domínio)."""
    try:
        rows = conn.execute("SELECT nome FROM roles").fetchall()
    except sqlite3.Error:
        return list(seg.PAPEIS)
    nomes = [r["nome"] for r in rows] or list(seg.PAPEIS)
    return sorted(nomes, key=lambda n: _ORDEM_PAPEIS.get(n, 99))


def listar_matriz(conn: sqlite3.Connection) -> list[dict]:
    """Uma linha por permissão do catálogo: ``{chave, descricao, papeis: {papel: bool}}``."""
    papeis = listar_papeis(conn)
    atribuidas: dict[str, set[str]] = {}
    catalogo_banco: dict[str, str] = {}
    try:
        for r in conn.execute(
            """SELECT p.chave, p.descricao, r.nome AS papel
               FROM permissions p
               LEFT JOIN role_permissions rp ON rp.permission_id = p.id
               LEFT JOIN roles r ON r.id = rp.role_id"""
        ):
            catalogo_banco[r["chave"]] = r["descricao"] or r["chave"]
            if r["papel"]:
                atribuidas.setdefault(r["chave"], set()).add(r["papel"])
    except sqlite3.Error:
        pass

    matriz: list[dict] = []
    for chave, acao in seg.PERMISSAO_CATALOGO.items():
        if chave in catalogo_banco:
            permitidos = atribuidas.get(chave, set())
        else:
            permitidos = set(seg.PERMISSOES.get(acao, set()))
        matriz.append({
            "chave": chave,
            "descricao": catalogo_banco.get(chave, chave),
            "papeis": {papel: papel in permitidos for papel in papeis},
        })
    return matriz


def definir_permissao(conn: sqlite3.Connection, chave: str, papel: str,
                      permitido: bool) -> None:
    """Liga/desliga uma permissão do catálogo para um papel (tela de matriz)."""
    if chave not in seg.PERMISSAO_CATALOGO:
        raise ValidationError(f"permissão fora do catálogo: {chave!r}")
    if papel not in listar_papeis(conn):
        raise ValidationError(f"papel inválido: {papel!r}")
    with transaction(conn):
        row_role = conn.execute(
            "SELECT id FROM roles WHERE nome = ?", (papel,)
        ).fetchone()
        if row_role is None:
            cur = conn.execute("INSERT INTO roles (nome) VALUES (?)", (papel,))
            role_id = cur.lastrowid
        else:
            role_id = row_role["id"]
        row_perm = conn.execute(
            "SELECT id FROM permissions WHERE chave = ?", (chave,)
        ).fetchone()
        if row_perm is None:
            cur = conn.execute(
                "INSERT INTO permissions (chave, descricao) VALUES (?, ?)", (chave, chave)
            )
            perm_id = cur.lastrowid
        else:
            perm_id = row_perm["id"]
        if permitido:
            conn.execute(
                "INSERT OR IGNORE INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
                (role_id, perm_id),
            )
        else:
            conn.execute(
                "DELETE FROM role_permissions WHERE role_id = ? AND permission_id = ?",
                (role_id, perm_id),
            )
