"""Repositório de categorias, produtos e adicionais."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from src.db.database import id_inserido, transaction
from src.domain.erros import DuplicateError, RegraDeNegocioError, ResourceNotFoundError

# ---------- Categorias ----------


@dataclass
class Categoria:
    id: int
    nome: str
    ordem: int
    setor_impressao: str


def criar_categoria(conn: sqlite3.Connection, nome: str, ordem: int = 0, setor_impressao: str = "cozinha") -> int:
    if setor_impressao not in ("cozinha", "bar", "nenhum"):
        raise RegraDeNegocioError(f"setor_impressao inválido: {setor_impressao!r}")
    cur = conn.execute(
        "INSERT INTO categorias (nome, ordem, setor_impressao) VALUES (?, ?, ?)",
        (nome, ordem, setor_impressao),
    )
    return id_inserido(cur)


def listar_categorias(conn: sqlite3.Connection) -> list[Categoria]:
    return [
        Categoria(id=r["id"], nome=r["nome"], ordem=r["ordem"], setor_impressao=r["setor_impressao"])
        for r in conn.execute("SELECT * FROM categorias ORDER BY ordem, nome")
    ]


def atualizar_categoria(
    conn: sqlite3.Connection, categoria_id: int, nome: str, setor_impressao: str = "cozinha", ordem: int = 0
) -> None:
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
            f"Não é possível excluir categoria com {n} produto(s) ativo(s). Desative os produtos primeiro."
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
    foto_path: str | None = None
    preco_grade_json: str | None = None
    estacao: str | None = None


def criar_produto(
    conn: sqlite3.Connection,
    categoria_id: int,
    nome: str,
    preco_centavos: int,
    ncm: str,
    csosn_ou_cst: str,
    codigo_interno: str | None = None,
    codigo_barras: str | None = None,
    unidade: str = "UN",
    cfop: str = "5102",
    origem: int = 0,
    aliquota_icms: float = 0.0,
    aliquota_pis: float = 0.0,
    aliquota_cofins: float = 0.0,
    cest: str | None = None,
    cst_ibs_cbs: str | None = None,
    c_class_trib: str | None = None,
    aliquota_ibs: float = 0.0,
    aliquota_cbs: float = 0.0,
    estacao: str | None = None,
) -> int:
    if preco_centavos <= 0:
        raise RegraDeNegocioError("preço deve ser maior que zero")
    if estacao and estacao not in ("cozinha", "bar", "caixa", "nenhum"):
        raise RegraDeNegocioError(f"estação inválida: {estacao!r}")
    try:
        cur = conn.execute(
            """INSERT INTO produtos
               (categoria_id, codigo_interno, codigo_barras, nome, unidade, preco_centavos,
                ncm, cest, cfop, origem, csosn_ou_cst, aliquota_icms, aliquota_pis, aliquota_cofins,
                cst_ibs_cbs, c_class_trib, aliquota_ibs, aliquota_cbs, estacao)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                categoria_id,
                codigo_interno,
                codigo_barras,
                nome,
                unidade,
                preco_centavos,
                ncm,
                cest,
                cfop,
                origem,
                csosn_ou_cst,
                aliquota_icms,
                aliquota_pis,
                aliquota_cofins,
                cst_ibs_cbs,
                c_class_trib,
                aliquota_ibs,
                aliquota_cbs,
                estacao or None,
            ),
        )
    except sqlite3.IntegrityError as e:
        if "UNIQUE" in str(e):
            raise DuplicateError(f"código interno ou de barras já existe: {codigo_interno or codigo_barras}") from None
        raise
    return id_inserido(cur)


def listar_produtos(
    conn: sqlite3.Connection, categoria_id: int | None = None, apenas_ativos: bool = True
) -> list[Produto]:
    sql = "SELECT * FROM produtos WHERE 1=1"
    params: list = []
    if categoria_id is not None:
        sql += " AND categoria_id = ?"
        params.append(categoria_id)
    if apenas_ativos:
        sql += " AND ativo = 1"
    sql += " ORDER BY nome"
    return [_row_para_produto(r) for r in conn.execute(sql, params)]


def buscar_produtos(
    conn: sqlite3.Connection, texto: str, categoria_id: int | None = None, limite: int = 50
) -> list[Produto]:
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
    row = conn.execute("SELECT * FROM produtos WHERE codigo_barras = ? AND ativo = 1", (codigo,)).fetchone()
    return _row_para_produto(row) if row else None


def desativar_produto(conn: sqlite3.Connection, produto_id: int) -> None:
    conn.execute("UPDATE produtos SET ativo = 0 WHERE id = ?", (produto_id,))


def atualizar_produto(
    conn: sqlite3.Connection,
    produto_id: int,
    nome: str,
    preco_centavos: int,
    ncm: str,
    csosn_ou_cst: str,
    cfop: str,
    codigo_interno: str | None = None,
    codigo_barras: str | None = None,
    unidade: str = "UN",
    cest: str | None = None,
    aliquota_icms: float = 0.0,
    aliquota_pis: float = 0.0,
    aliquota_cofins: float = 0.0,
    controla_estoque: int | None = None,
    custo_centavos: int | None = None,
    estacao: str | None = None,
) -> None:
    if preco_centavos <= 0:
        raise RegraDeNegocioError("preço deve ser maior que zero")
    if estacao and estacao not in ("cozinha", "bar", "caixa", "nenhum"):
        raise RegraDeNegocioError(f"estação inválida: {estacao!r}")
    with transaction(conn):
        updates = [
            "nome = ?",
            "preco_centavos = ?",
            "ncm = ?",
            "csosn_ou_cst = ?",
            "cfop = ?",
            "codigo_interno = ?",
            "codigo_barras = ?",
            "unidade = ?",
            "cest = ?",
            "aliquota_icms = ?",
            "aliquota_pis = ?",
            "aliquota_cofins = ?",
        ]
        values = [
            nome,
            preco_centavos,
            ncm,
            csosn_ou_cst,
            cfop,
            codigo_interno,
            codigo_barras,
            unidade,
            cest,
            aliquota_icms,
            aliquota_pis,
            aliquota_cofins,
        ]
        if controla_estoque is not None:
            updates.append("controla_estoque = ?")
            values.append(controla_estoque)
        if custo_centavos is not None:
            updates.append("custo_centavos = ?")
            values.append(custo_centavos)
        if estacao is not None:
            updates.append("estacao = ?")
            values.append(estacao or None)
        values.append(produto_id)
        conn.execute(
            f"UPDATE produtos SET {', '.join(updates)} WHERE id = ?",  # noqa: S608 — fragmentos fixos; valores via ?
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
        id=d["id"],
        categoria_id=d["categoria_id"],
        nome=d["nome"],
        preco_centavos=d["preco_centavos"],
        ativo=bool(d["ativo"]),
        codigo_interno=d["codigo_interno"],
        codigo_barras=d["codigo_barras"],
        unidade=d["unidade"],
        ncm=d["ncm"],
        cfop=d["cfop"],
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
        foto_path=d.get("foto_path"),
        preco_grade_json=d.get("preco_grade_json"),
        estacao=d.get("estacao"),
    )


# ---------- Adicionais ----------


@dataclass
class Adicional:
    id: int
    categoria_id: int | None
    nome: str
    preco_centavos: int
    ativo: bool
    grupo_id: int | None = None


def criar_adicional(
    conn: sqlite3.Connection, nome: str, preco_centavos: int = 0, categoria_id: int | None = None
) -> int:
    if preco_centavos < 0:
        raise RegraDeNegocioError("preço do adicional não pode ser negativo")
    cur = conn.execute(
        "INSERT INTO adicionais (categoria_id, nome, preco_centavos) VALUES (?, ?, ?)",
        (categoria_id, nome, preco_centavos),
    )
    return id_inserido(cur)


def atualizar_adicional(
    conn: sqlite3.Connection, adicional_id: int, nome: str, preco_centavos: int, categoria_id: int | None = None
) -> None:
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
        Adicional(
            id=r["id"],
            categoria_id=r["categoria_id"],
            nome=r["nome"],
            preco_centavos=r["preco_centavos"],
            ativo=bool(r["ativo"]),
            grupo_id=r["grupo_id"],
        )
        for r in rows
    ]


def desativar_adicional(conn: sqlite3.Connection, adicional_id: int) -> None:
    conn.execute("UPDATE adicionais SET ativo = 0 WHERE id = ?", (adicional_id,))


# ---------- Grade de preço (F-038) e foto (F-035) ----------


def _normalizar_grade(grade) -> dict[str, int] | None:
    """Valida/normaliza a grade: JSON/dict ``{"P": centavos, ...}`` -> dict ou None."""
    if grade is None:
        return None
    if isinstance(grade, str):
        texto = grade.strip()
        if not texto:
            return None
        try:
            grade = json.loads(texto)
        except json.JSONDecodeError:
            raise RegraDeNegocioError('grade de preço inválida: esperado JSON como {"P": 2990, "M": 3990}') from None
    if not isinstance(grade, dict):
        raise RegraDeNegocioError("grade de preço deve ser um objeto {tamanho: centavos}")
    normalizada: dict[str, int] = {}
    for chave_bruta, valor in grade.items():
        chave = str(chave_bruta).strip()
        if not chave or len(chave) > 20:
            raise RegraDeNegocioError(f"tamanho inválido na grade: {chave_bruta!r}")
        if isinstance(valor, bool) or not isinstance(valor, int):
            if isinstance(valor, float) and valor.is_integer():
                valor = int(valor)
            else:
                raise RegraDeNegocioError(f"preço da grade para '{chave}' deve ser centavos inteiros")
        if valor <= 0:
            raise RegraDeNegocioError(f"preço da grade para '{chave}' deve ser maior que zero")
        normalizada[chave] = valor
    return normalizada or None


def definir_grade_preco(conn: sqlite3.Connection, produto_id: int, grade) -> None:
    """Grava (ou limpa, com None/vazio) a grade de preço do produto."""
    obter_produto(conn, produto_id)  # levanta se não existir
    normalizada = _normalizar_grade(grade)
    conn.execute(
        "UPDATE produtos SET preco_grade_json = ? WHERE id = ?",
        (json.dumps(normalizada, sort_keys=True) if normalizada else None, produto_id),
    )


def preco_da_grade(produto: Produto, chave: str | None) -> int:
    """Preço pela chave da grade (P/M/G…); sem chave/sem grade, o preço base."""
    if not chave:
        return produto.preco_centavos
    grade = _normalizar_grade(produto.preco_grade_json) or {}
    if chave not in grade:
        raise RegraDeNegocioError(f"tamanho '{chave}' não está na grade do produto {produto.nome}")
    return grade[chave]


def definir_foto_path(conn: sqlite3.Connection, produto_id: int, caminho_relativo: str | None) -> None:
    """Grava o caminho relativo da foto (relativo ao data_dir), ou limpa com None."""
    obter_produto(conn, produto_id)  # levanta se não existir
    conn.execute("UPDATE produtos SET foto_path = ? WHERE id = ?", (caminho_relativo, produto_id))


# ---------- Grupos de modificadores (F-039) ----------


@dataclass
class GrupoModificador:
    id: int
    nome: str
    min_select: int
    max_select: int
    free_qty: int
    ativo: bool = True


def _validar_contadores_grupo(min_select: int, max_select: int, free_qty: int) -> None:
    if min_select < 0 or max_select < 0 or free_qty < 0:
        raise RegraDeNegocioError("contadores do grupo não podem ser negativos")
    if max_select < min_select:
        raise RegraDeNegocioError("max_select deve ser maior ou igual a min_select")
    if free_qty > max_select:
        raise RegraDeNegocioError("free_qty não pode exceder max_select")


def criar_grupo_modificador(
    conn: sqlite3.Connection, nome: str, min_select: int = 0, max_select: int = 1, free_qty: int = 0
) -> int:
    if not nome.strip():
        raise RegraDeNegocioError("nome do grupo é obrigatório")
    _validar_contadores_grupo(min_select, max_select, free_qty)
    try:
        cur = conn.execute(
            """INSERT INTO grupos_modificadores (nome, min_select, max_select, free_qty)
               VALUES (?, ?, ?, ?)""",
            (nome.strip(), min_select, max_select, free_qty),
        )
    except sqlite3.IntegrityError:
        raise DuplicateError(f"grupo de modificadores {nome!r} já existe") from None
    return id_inserido(cur)


def listar_grupos_modificadores(conn: sqlite3.Connection, apenas_ativos: bool = True) -> list[GrupoModificador]:
    sql = "SELECT * FROM grupos_modificadores"
    if apenas_ativos:
        sql += " WHERE ativo = 1"
    sql += " ORDER BY nome"
    return [
        GrupoModificador(
            id=r["id"],
            nome=r["nome"],
            min_select=r["min_select"],
            max_select=r["max_select"],
            free_qty=r["free_qty"],
            ativo=bool(r["ativo"]),
        )
        for r in conn.execute(sql)
    ]


def _contar_opcoes_grupo(conn: sqlite3.Connection, grupo_id: int) -> int:
    return conn.execute(
        "SELECT COUNT(*) AS c FROM adicionais WHERE grupo_id = ? AND ativo = 1",
        (grupo_id,),
    ).fetchone()["c"]


def _validar_regra_obrigatorios(conn: sqlite3.Connection, produto_id: int) -> None:
    """UX touch: grupos obrigatórios (min>0) do produto somam no máx. 6 opções."""
    rows = conn.execute(
        """SELECT g.id, g.nome, g.min_select FROM produto_grupos_modificadores pg
           JOIN grupos_modificadores g ON g.id = pg.grupo_id
           WHERE pg.produto_id = ? AND g.min_select > 0""",
        (produto_id,),
    ).fetchall()
    total = sum(_contar_opcoes_grupo(conn, r["id"]) for r in rows)
    if total > 6:
        nomes = ", ".join(r["nome"] for r in rows)
        raise RegraDeNegocioError(f"grupos obrigatórios ({nomes}) somam {total} opções; o máximo sem paginação é 6")


def vincular_grupo_produto(conn: sqlite3.Connection, produto_id: int, grupo_id: int, ordem: int = 0) -> None:
    obter_produto(conn, produto_id)  # levanta se não existir
    if conn.execute("SELECT 1 FROM grupos_modificadores WHERE id = ?", (grupo_id,)).fetchone() is None:
        raise ResourceNotFoundError(f"grupo id={grupo_id} não encontrado")
    with transaction(conn):
        conn.execute(
            """INSERT OR IGNORE INTO produto_grupos_modificadores
               (produto_id, grupo_id, ordem) VALUES (?, ?, ?)""",
            (produto_id, grupo_id, ordem),
        )
        _validar_regra_obrigatorios(conn, produto_id)


def atribuir_adicional_grupo(conn: sqlite3.Connection, adicional_id: int, grupo_id: int | None) -> None:
    if conn.execute("SELECT 1 FROM adicionais WHERE id = ?", (adicional_id,)).fetchone() is None:
        raise ResourceNotFoundError(f"adicional id={adicional_id} não encontrado")
    if (
        grupo_id is not None
        and conn.execute("SELECT 1 FROM grupos_modificadores WHERE id = ?", (grupo_id,)).fetchone() is None
    ):
        raise ResourceNotFoundError(f"grupo id={grupo_id} não encontrado")
    with transaction(conn):
        conn.execute("UPDATE adicionais SET grupo_id = ? WHERE id = ?", (grupo_id, adicional_id))
        if grupo_id is not None:
            produtos = conn.execute(
                "SELECT produto_id FROM produto_grupos_modificadores WHERE grupo_id = ?",
                (grupo_id,),
            ).fetchall()
            for r in produtos:
                _validar_regra_obrigatorios(conn, r["produto_id"])


def desvincular_grupo_produto(conn: sqlite3.Connection, produto_id: int, grupo_id: int) -> None:
    with transaction(conn):
        conn.execute(
            "DELETE FROM produto_grupos_modificadores WHERE produto_id = ? AND grupo_id = ?",
            (produto_id, grupo_id),
        )


def listar_adicionais_do_produto(conn: sqlite3.Connection, produto_id: int) -> list[Adicional]:
    """Adicionais ofertáveis do produto: os dos seus grupos + categoria/globais.

    Sem grupos vinculados, comportamento antigo (categoria + globais).
    Adicionais de categoria já agrupados num grupo não vinculado não entram
    (não foram ofertados para este produto). Dedup por id, grupos primeiro.
    """
    produto = obter_produto(conn, produto_id)
    grupos = listar_grupos_do_produto(conn, produto_id)
    da_categoria = listar_adicionais(conn, produto.categoria_id)
    if not grupos:
        return da_categoria
    rows = conn.execute(
        """SELECT a.* FROM adicionais a
           JOIN produto_grupos_modificadores pg ON pg.grupo_id = a.grupo_id
           WHERE pg.produto_id = ? AND a.ativo = 1 ORDER BY pg.ordem, a.nome""",
        (produto_id,),
    ).fetchall()
    resultado: list[Adicional] = []
    vistos: set[int] = set()
    for r in rows:
        resultado.append(
            Adicional(
                id=r["id"],
                categoria_id=r["categoria_id"],
                nome=r["nome"],
                preco_centavos=r["preco_centavos"],
                ativo=bool(r["ativo"]),
                grupo_id=r["grupo_id"],
            )
        )
        vistos.add(r["id"])
    for adv in da_categoria:
        if adv.grupo_id is None and adv.id not in vistos:
            resultado.append(adv)
            vistos.add(adv.id)
    return resultado


def listar_grupos_do_produto(conn: sqlite3.Connection, produto_id: int) -> list[dict]:
    """Grupos vinculados ao produto com seus adicionais (dicts p/ QML)."""
    rows = conn.execute(
        """SELECT g.id, g.nome, g.min_select, g.max_select, g.free_qty
           FROM produto_grupos_modificadores pg
           JOIN grupos_modificadores g ON g.id = pg.grupo_id
           WHERE pg.produto_id = ? AND g.ativo = 1
           ORDER BY pg.ordem, g.nome""",
        (produto_id,),
    ).fetchall()
    grupos: list[dict] = []
    for r in rows:
        advs = conn.execute(
            """SELECT id, nome, preco_centavos FROM adicionais
               WHERE grupo_id = ? AND ativo = 1 ORDER BY nome""",
            (r["id"],),
        ).fetchall()
        grupos.append(
            {
                "grupoId": r["id"],
                "nome": r["nome"],
                "minSelect": r["min_select"],
                "maxSelect": r["max_select"],
                "freeQty": r["free_qty"],
                "adicionais": [{"id": a["id"], "nome": a["nome"], "precoCentavos": a["preco_centavos"]} for a in advs],
            }
        )
    return grupos
