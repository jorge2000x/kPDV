"""Repositório de clientes PJ/PF para NF-e modelo 55."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.domain.erros import ValidationError


@dataclass
class Cliente:
    id: int
    tipo: str  # 'PF' ou 'PJ'
    cpf_cnpj: str
    nome_razao_social: str
    nome_fantasia: str | None
    indicador_ie: int
    inscricao_estadual: str | None
    telefone: str | None
    email: str | None
    cep: str | None
    logradouro: str | None
    numero: str | None
    complemento: str | None
    bairro: str | None
    municipio: str | None
    codigo_municipio_ibge: str | None
    uf: str


def _row_para_cliente(row: sqlite3.Row) -> Cliente:
    return Cliente(
        id=row["id"],
        tipo=row["tipo"],
        cpf_cnpj=row["cpf_cnpj"],
        nome_razao_social=row["nome_razao_social"],
        nome_fantasia=row["nome_fantasia"],
        indicador_ie=row["indicador_ie"],
        inscricao_estadual=row["inscricao_estadual"],
        telefone=row["telefone"],
        email=row["email"],
        cep=row["cep"],
        logradouro=row["logradouro"],
        numero=row["numero"],
        complemento=row["complemento"],
        bairro=row["bairro"],
        municipio=row["municipio"],
        codigo_municipio_ibge=row["codigo_municipio_ibge"],
        uf=row["uf"],
    )


def _validar_documento(tipo: str, doc: str) -> str:
    digitos = "".join(c for c in doc if c.isdigit())
    if tipo == "PF" and len(digitos) != 11:
        raise ValidationError("CPF deve ter 11 dígitos")
    if tipo == "PJ" and len(digitos) != 14:
        raise ValidationError("CNPJ deve ter 14 dígitos")
    return digitos


def criar(
    conn: sqlite3.Connection,
    tipo: str,
    cpf_cnpj: str,
    nome_razao_social: str,
    nome_fantasia: str | None = None,
    indicador_ie: int = 9,
    inscricao_estadual: str | None = None,
    telefone: str | None = None,
    email: str | None = None,
    cep: str | None = None,
    logradouro: str | None = None,
    numero: str | None = None,
    complemento: str | None = None,
    bairro: str | None = None,
    municipio: str | None = None,
    codigo_municipio_ibge: str | None = None,
    uf: str = "PB",
) -> Cliente:
    if tipo not in ("PF", "PJ"):
        raise ValidationError("tipo deve ser 'PF' ou 'PJ'")
    if not nome_razao_social.strip():
        raise ValidationError("nome/razão social é obrigatório")
    doc = _validar_documento(tipo, cpf_cnpj)
    cursor = conn.execute(
        """INSERT INTO clientes
           (tipo, cpf_cnpj, nome_razao_social, nome_fantasia, indicador_ie,
            inscricao_estadual, telefone, email, cep, logradouro, numero,
            complemento, bairro, municipio, codigo_municipio_ibge, uf)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            tipo,
            doc,
            nome_razao_social.strip(),
            nome_fantasia,
            indicador_ie,
            inscricao_estadual,
            telefone,
            email,
            cep,
            logradouro,
            numero,
            complemento,
            bairro,
            municipio,
            codigo_municipio_ibge,
            uf,
        ),
    )
    row = conn.execute("SELECT * FROM clientes WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return _row_para_cliente(row)


def obter_por_id(conn: sqlite3.Connection, cliente_id: int) -> Cliente | None:
    row = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    return _row_para_cliente(row) if row else None


def buscar_por_documento(conn: sqlite3.Connection, cpf_cnpj: str) -> Cliente | None:
    digitos = "".join(c for c in cpf_cnpj if c.isdigit())
    row = conn.execute("SELECT * FROM clientes WHERE cpf_cnpj = ?", (digitos,)).fetchone()
    return _row_para_cliente(row) if row else None


def listar(conn: sqlite3.Connection, limite: int = 100) -> list[Cliente]:
    rows = conn.execute("SELECT * FROM clientes ORDER BY nome_razao_social LIMIT ?", (limite,)).fetchall()
    return [_row_para_cliente(r) for r in rows]


def buscar_por_nome(conn: sqlite3.Connection, termo: str, limite: int = 20) -> list[Cliente]:
    rows = conn.execute(
        "SELECT * FROM clientes WHERE nome_razao_social LIKE ? ORDER BY nome_razao_social LIMIT ?",
        (f"%{termo}%", limite),
    ).fetchall()
    return [_row_para_cliente(r) for r in rows]


_CAMPOS_ATUALIZAVEIS = {
    "tipo",
    "cpf_cnpj",
    "nome_razao_social",
    "nome_fantasia",
    "indicador_ie",
    "inscricao_estadual",
    "telefone",
    "email",
    "cep",
    "logradouro",
    "numero",
    "complemento",
    "bairro",
    "municipio",
    "codigo_municipio_ibge",
    "uf",
}


def atualizar(
    conn: sqlite3.Connection,
    cliente_id: int,
    **campos,
) -> Cliente:
    if not campos:
        raise ValidationError("nenhum campo para atualizar")
    invalidos = set(campos) - _CAMPOS_ATUALIZAVEIS
    if invalidos:
        raise ValidationError(f"campos inválidos para atualizar: {sorted(invalidos)}")
    sets = ", ".join(f"{k} = ?" for k in campos)
    valores = [*list(campos.values()), cliente_id]
    conn.execute(f"UPDATE clientes SET {sets} WHERE id = ?", valores)  # noqa: S608 — colunas só de allowlist; valores via ?
    row = conn.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    if row is None:
        raise ValidationError(f"cliente {cliente_id} não encontrado")
    return _row_para_cliente(row)


def remover(conn: sqlite3.Connection, cliente_id: int) -> None:
    conn.execute("DELETE FROM clientes WHERE id = ?", (cliente_id,))
