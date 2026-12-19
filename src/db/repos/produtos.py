"""Repositório de categorias, produtos e adicionais."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import transaction
from src.domain.erros import DuplicateError, RegraDeNegocioError, ResourceNotFoundError

# ---------- Categorias ----------

@dataclass
class Categoria:
    id: int
    nome: str
    ordem: int
    setor_impressao: str


def criar_categoria(conn: sqlite3.Connection, nome: str, ordem: int = 0,
                     setor_impressao: str = "cozinha") -> int:
    if setor_impressao not in ("cozinha", "bar", "nenhum"):
        raise RegraDeNegocioError(f"setor_impressao inválido: {setor_impressao!r}")
    cur = conn.execute(
        "INSERT INTO categorias (nome, ordem, setor_impressao) VALUES (?, ?, ?)",
        (nome, ordem, setor_impressao),
    )
    return cur.lastrowid


def listar_categorias(conn: sqlite3.Connection) -> list[Categoria]:
    return [
        Categoria(id=r["id"], nome=r["nome"], ordem=r["ordem"], setor_impressao=r["setor_impressao"])
        for r in conn.execute("SELECT * FROM categorias ORDER BY ordem, nome")
    ]


def atualizar_categoria(conn: sqlite3.Connection, categoria_id: int, nome: str,
                        setor_impressao: str = "cozinha", ordem: int = 0) -> None:
    if setor_impressao not in ("cozinha", "bar", "nenhum"):
        raise RegraDeNegocioError(f"setor_impressao inválido: {setor_impressao!r}")
    if not nome.strip():
        raise RegraDeNegocioError("nome é obrigatório")
    with transaction(conn):
        conn.execute(
            "UPDATE categorias SET nome = ?, setor_impressao = ?, ordem = ? WHERE id = ?",
            (nome.strip(), setor_impressao, ordem, categoria_id),
        )


def reordenar_categorias(conn: sqlite3.Connection, ids_em_ordem: list[int]) -> None:
    with transaction(conn):
        for i, cid in enumerate(ids_em_ordem):
            conn.execute("UPDATE categorias SET ordem = ? WHERE id = ?", (i, cid))


def excluir_categoria(conn: sqlite3.Connection, categoria_id: int) -> None:
    n = conn.execute(
        "SELECT COUNT(*) AS c FROM produtos WHERE categoria_id = ? AND ativo = 1",
        (categoria_id,),
    ).fetchone()["c"]
    if n > 0:
        raise RegraDeNegocioError(
            f"Não é possível excluir categoria com {n} produto(s) ativo(s). "
            "Desative os produtos primeiro."
        )
    conn.execute("DELETE FROM categorias WHERE id = ?", (categoria_id,))


# ---------- Produtos ----------

@dataclass
class Produto:
    id: int
    categoria_id: int
    nome: str
    preco_centavos: int
    ativo: bool
    codigo_interno: str | None
    codigo_barras: str | None
    unidade: str
    ncm: str
    cfop: str
    csosn_ou_cst: str
    cest: str | None = None
    origem: int = 0
    aliquota_icms: float = 0.0
    aliquota_pis: float = 0.0
    aliquota_cofins: float = 0.0
    cst_ibs_cbs: str | None = None
    c_class_trib: str | None = None
    aliquota_ibs: float = 0.0
    aliquota_cbs: float = 0.0
    controla_estoque: int = 0
    custo_centavos: int = 0


def criar_produto(conn: sqlite3.Connection, categoria_id: int, nome: str,
                   preco_centavos: int, ncm: str, csosn_ou_cst: str,
                   codigo_interno: str | None = None, codigo_barras: str | None = None,
                   unidade: str = "UN", cfop: str = "5102", origem: int = 0,
                   aliquota_icms: float = 0.0, aliquota_pis: float = 0.0,
                   aliquota_cofins: float = 0.0, cest: str | None = None,
                   cst_ibs_cbs: str | None = None, c_class_trib: str | None = None,
                   aliquota_ibs: float = 0.0, aliquota_cbs: float = 0.0) -> int:
    if preco_centavos <= 0:
        raise RegraDeNegocioError("preço deve ser maior que zero")
    try:
        cur = conn.execute(
            """INSERT INTO produtos
               (categoria_id, codigo_interno, codigo_barras, nome, unidade, preco_centavos,
                ncm, cest, cfop, origem, csosn_ou_cst, aliquota_icms, aliquota_pis, aliquota_cofins,
                cst_ibs_cbs, c_class_trib, aliquota_ibs, aliquota_cbs)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (categoria_id, codigo_interno, codigo_barras, nome, unidade, preco_centavos,
             ncm, cest, cfop, origem, csosn_ou_cst, aliquota_icms, aliquota_pis, aliquota_cofins,
             cst_ibs_cbs, c_class_trib, aliquota_ibs, aliquota_cbs),
        )
    except sqlite3.IntegrityError as e:
        if "UNIQUE" in str(e):
            raise DuplicateError(f"código interno ou de barras já existe: {codigo_interno or codigo_barras}") from None
        raise
    return cur.lastrowid


def listar_produtos(conn: sqlite3.Connection, categoria_id: int | None = None,
                     apenas_ativos: bool = True) -> list[Produto]:
    sql = "SELECT * FROM produtos WHERE 1=1"
    params: list = []
    if categoria_id is not None:
        sql += " AND categoria_id = ?"
        params.append(categoria_id)
    if apenas_ativos:
        sql += " AND ativo = 1"
    sql += " ORDER BY nome"
    return [_row_para_produto(r) for r in conn.execute(sql, params)]


def buscar_produtos(conn: sqlite3.Connection, texto: str, categoria_id: int | None = None,
                     limite: int = 50) -> list[Produto]:
    """Busca por nome, código interno ou código de barras (case-insensitive)."""
    like = f"%{texto}%"
    sql = (
        "SELECT * FROM produtos WHERE ativo = 1 AND ("
        " nome LIKE ? COLLATE NOCASE OR"
        " codigo_interno LIKE ? COLLATE NOCASE OR"
        " codigo_barras LIKE ? COLLATE NOCASE)"
    )
    params: list = [like, like, like]
    if categoria_id is not None:
        sql += " AND categoria_id = ?"
        params.append(categoria_id)
    sql += " ORDER BY nome LIMIT ?"
    params.append(limite)
    return [_row_para_produto(r) for r in conn.execute(sql, params)]


def por_codigo_barras(conn: sqlite3.Connection, codigo: str) -> Produto | None:
    row = conn.execute(
        "SELECT * FROM produtos WHERE codigo_barras = ? AND ativo = 1", (codigo,)
    ).fetchone()
    return _row_para_produto(row) if row else None


def desativar_produto(conn: sqlite3.Connection, produto_id: int) -> None:
    conn.execute("UPDATE produtos SET ativo = 0 WHERE id = ?", (produto_id,))


def atualizar_produto(conn: sqlite3.Connection, produto_id: int, nome: str,
                      preco_centavos: int, ncm: str, csosn_ou_cst: str, cfop: str,
                      codigo_interno: str | None = None, codigo_barras: str | None = None,
                      unidade: str = "UN", cest: str | None = None,
                      aliquota_icms: float = 0.0, aliquota_pis: float = 0.0,
                      aliquota_cofins: float = 0.0,
                      controla_estoque: int | None = None,
                      custo_centavos: int | None = None) -> None:
    if preco_centavos <= 0:
        raise RegraDeNegocioError("preço deve ser maior que zero")
    with transaction(conn):
        updates = [
            "nome = ?", "preco_centavos = ?", "ncm = ?", "csosn_ou_cst = ?",
            "cfop = ?", "codigo_interno = ?", "codigo_barras = ?", "unidade = ?",
            "cest = ?", "aliquota_icms = ?", "aliquota_pis = ?", "aliquota_cofins = ?",
        ]
        values = [
            nome, preco_centavos, ncm, csosn_ou_cst, cfop,
            codigo_interno, codigo_barras, unidade, cest,
            aliquota_icms, aliquota_pis, aliquota_cofins,
        ]
        if controla_estoque is not None:
            updates.append("controla_estoque = ?")
            values.append(controla_estoque)
        if custo_centavos is not None:
            updates.append("custo_centavos = ?")
            values.append(custo_centavos)
        values.append(produto_id)
        conn.execute(
            f"UPDATE produtos SET {', '.join(updates)} WHERE id = ?",
            values,
        )


def obter_produto(conn: sqlite3.Connection, produto_id: int) -> Produto:
    row = conn.execute("SELECT * FROM produtos WHERE id = ?", (produto_id,)).fetchone()
    if row is None:
        raise ResourceNotFoundError(f"produto id={produto_id} não encontrado")
    return _row_para_produto(row)


def _row_para_produto(row: sqlite3.Row) -> Produto:
    d = dict(row)
    return Produto(
        id=d["id"], categoria_id=d["categoria_id"], nome=d["nome"],
        preco_centavos=d["preco_centavos"], ativo=bool(d["ativo"]),
        codigo_interno=d["codigo_interno"], codigo_barras=d["codigo_barras"],
        unidade=d["unidade"], ncm=d["ncm"], cfop=d["cfop"],
        csosn_ou_cst=d["csosn_ou_cst"],
        cest=d.get("cest"),
        origem=d.get("origem", 0),
        aliquota_icms=d.get("aliquota_icms", 0.0),
        aliquota_pis=d.get("aliquota_pis", 0.0),
        aliquota_cofins=d.get("aliquota_cofins", 0.0),
        cst_ibs_cbs=d.get("cst_ibs_cbs"),
        c_class_trib=d.get("c_class_trib"),
        aliquota_ibs=d.get("aliquota_ibs", 0.0),
        aliquota_cbs=d.get("aliquota_cbs", 0.0),
        controla_estoque=d.get("controla_estoque", 0),
        custo_centavos=d.get("custo_centavos", 0),
    )


# ---------- Adicionais ----------

@dataclass
class Adicional:
    id: int
    categoria_id: int | None
    nome: str
    preco_centavos: int
    ativo: bool


def criar_adicional(conn: sqlite3.Connection, nome: str, preco_centavos: int = 0,
                     categoria_id: int | None = None) -> int:
    if preco_centavos < 0:
        raise RegraDeNegocioError("preço do adicional não pode ser negativo")
    cur = conn.execute(
        "INSERT INTO adicionais (categoria_id, nome, preco_centavos) VALUES (?, ?, ?)",
        (categoria_id, nome, preco_centavos),
    )
    return cur.lastrowid


def atualizar_adicional(conn: sqlite3.Connection, adicional_id: int, nome: str,
                        preco_centavos: int, categoria_id: int | None = None) -> None:
    if preco_centavos < 0:
        raise RegraDeNegocioError("preço do adicional não pode ser negativo")
    if not nome.strip():
        raise RegraDeNegocioError("nome é obrigatório")
    with transaction(conn):
        conn.execute(
            "UPDATE adicionais SET nome = ?, preco_centavos = ?, categoria_id = ? WHERE id = ?",
            (nome.strip(), preco_centavos, categoria_id, adicional_id),
        )


def listar_adicionais(conn: sqlite3.Connection, categoria_id: int | None = None) -> list[Adicional]:
    """Se categoria_id dado, inclui adicionais dessa categoria + os globais (NULL)."""
    if categoria_id is not None:
        rows = conn.execute(
            "SELECT * FROM adicionais WHERE ativo = 1 AND (categoria_id = ? OR categoria_id IS NULL) ORDER BY nome",
            (categoria_id,),
        )
    else:
        rows = conn.execute("SELECT * FROM adicionais WHERE ativo = 1 ORDER BY nome")
    return [
        Adicional(id=r["id"], categoria_id=r["categoria_id"], nome=r["nome"],
                   preco_centavos=r["preco_centavos"], ativo=bool(r["ativo"]))
        for r in rows
    ]


def desativar_adicional(conn: sqlite3.Connection, adicional_id: int) -> None:
    conn.execute("UPDATE adicionais SET ativo = 0 WHERE id = ?", (adicional_id,))
