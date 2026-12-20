"""Importador de XML de NF-e de fornecedor para entrada de estoque (Fase 4).

Parse seguro com defusedxml: DTD/entidades externas (XXE) são recusadas. Dependência obrigatória.
Previne importação duplicada via chave_nfe UNIQUE.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from defusedxml import ElementTree as SafeET

from src.db.database import id_inserido, transaction
from src.db.repos import estoque_repo
from src.domain.erros import ValidationError

NS = {"nfe": "http://www.portalfiscal.inf.br/nfe"}


@dataclass
class ItemCompra:
    codigo_fornecedor: str
    descricao: str
    quantidade: float
    valor_unitario_centavos: int
    ncm: str
    cfop: str


@dataclass
class DadosCompra:
    chave_nfe: str
    numero_nfe: str
    serie: str
    emitida_em: str
    fornecedor_cnpj: str
    fornecedor_nome: str
    valor_total_centavos: int
    itens: list[ItemCompra]


def _para_centavos(valor_str: str) -> int:
    """Valor da NF-e (ponto decimal, até 4 casas) em centavos, meio para cima (CLAUDE.md)."""
    from decimal import ROUND_HALF_UP, Decimal

    return int((Decimal(valor_str) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def parse_xml_nfe(caminho: Path) -> DadosCompra:
    """Parse seguro de XML de NF-e de fornecedor."""
    try:
        tree = SafeET.parse(caminho)
    except Exception as e:
        raise ValidationError(f"XML inválido ou malformado: {e}") from e

    root = tree.getroot()
    inf_nfe = root.find(".//nfe:infNFe", NS)
    if inf_nfe is None:
        raise ValidationError("XML não contém infNFe")

    ide = inf_nfe.find("nfe:ide", NS)
    emit = inf_nfe.find("nfe:emit", NS)
    total = inf_nfe.find("nfe:total/nfe:ICMSTot", NS)
    det_list = inf_nfe.findall("nfe:det", NS)

    if ide is None or emit is None or total is None:
        raise ValidationError("XML incompleto (falta ide, emit ou total)")

    chave = inf_nfe.get("Id", "").replace("NFe", "")
    if not chave or len(chave) != 44:
        raise ValidationError(f"Chave de acesso inválida: {chave!r}")

    itens = []
    for det in det_list:
        prod = det.find("nfe:prod", NS)
        if prod is None:
            continue
        itens.append(
            ItemCompra(
                codigo_fornecedor=prod.findtext("nfe:cProd", default="", namespaces=NS),
                descricao=prod.findtext("nfe:xProd", default="", namespaces=NS),
                quantidade=float(prod.findtext("nfe:qCom", default="0", namespaces=NS)),
                valor_unitario_centavos=_para_centavos(prod.findtext("nfe:vUnCom", default="0", namespaces=NS)),
                ncm=prod.findtext("nfe:NCM", default="", namespaces=NS),
                cfop=prod.findtext("nfe:CFOP", default="", namespaces=NS),
            )
        )

    return DadosCompra(
        chave_nfe=chave,
        numero_nfe=ide.findtext("nfe:nNF", default="", namespaces=NS),
        serie=ide.findtext("nfe:serie", default="", namespaces=NS),
        emitida_em=ide.findtext("nfe:dhEmi", default="", namespaces=NS),
        fornecedor_cnpj=emit.findtext("nfe:CNPJ", default="", namespaces=NS),
        fornecedor_nome=emit.findtext("nfe:xNome", default="", namespaces=NS),
        valor_total_centavos=_para_centavos(total.findtext("nfe:vNF", default="0", namespaces=NS)),
        itens=itens,
    )


def importar_compra(
    conn: sqlite3.Connection,
    caminho_xml: Path,
    usuario_id: int,
    mapeamento: dict[str, tuple[int, float]] | None = None,
) -> int:
    """Importa XML de compra e dá entrada no estoque.

    `mapeamento`: dict {codigo_fornecedor: (insumo_id, fator_conversao)}
    Retorna o id da compra importada.
    Retorna ValidationError se a chave já foi importada.
    """
    dados = parse_xml_nfe(caminho_xml)

    # Previne duplicata
    existing = conn.execute("SELECT id FROM compras_xml WHERE chave_nfe = ?", (dados.chave_nfe,)).fetchone()
    if existing:
        raise ValidationError(f"XML já importado (chave {dados.chave_nfe[:16]}...)")

    with transaction(conn):
        # Cria ou busca fornecedor
        forn = conn.execute("SELECT id FROM fornecedores WHERE cnpj = ?", (dados.fornecedor_cnpj,)).fetchone()
        if forn:
            fornecedor_id = forn["id"]
        else:
            cursor = conn.execute(
                "INSERT INTO fornecedores (cnpj, razao_social) VALUES (?, ?)",
                (dados.fornecedor_cnpj, dados.fornecedor_nome),
            )
            fornecedor_id = cursor.lastrowid

        # Registra a compra
        cursor = conn.execute(
            """INSERT INTO compras_xml
               (fornecedor_id, chave_nfe, numero_nfe, serie, emitida_em,
                valor_total_centavos, caminho_xml, usuario_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                fornecedor_id,
                dados.chave_nfe,
                dados.numero_nfe,
                dados.serie,
                dados.emitida_em,
                dados.valor_total_centavos,
                str(caminho_xml),
                usuario_id,
            ),
        )
        compra_id = id_inserido(cursor)

        # Dá entrada no estoque para cada item mapeado
        mapeamentos = mapeamento or {}
        for item in dados.itens:
            if item.codigo_fornecedor not in mapeamentos:
                continue
            insumo_id, fator = mapeamentos[item.codigo_fornecedor]
            quantidade_entrada = item.quantidade * fator
            estoque_repo.registrar_movimentacao(
                conn,
                insumo_id,
                "entrada_compra",
                quantidade_entrada,
                custo_unitario_centavos=item.valor_unitario_centavos,
                referencia_tipo="compra",
                referencia_id=compra_id,
                usuario_id=usuario_id,
                motivo=f"Compra NF-e {dados.numero_nfe}",
            )
            # Atualiza CMP
            estoque_repo.atualizar_custo_medio(
                conn,
                insumo_id,
                quantidade_entrada,
                item.valor_unitario_centavos,
            )

    return compra_id


def listar_mapeamentos(conn: sqlite3.Connection, fornecedor_cnpj: str) -> dict[str, tuple[int, float]]:
    """Retorna mappings {codigo_fornecedor: (insumo_id, fator_conversao)}."""
    rows = conn.execute(
        """SELECT codigo_produto_fornecedor, insumo_id, fator_conversao
           FROM compras_mapeamento_produtos WHERE fornecedor_cnpj = ?""",
        (fornecedor_cnpj,),
    ).fetchall()
    return {r["codigo_produto_fornecedor"]: (r["insumo_id"], r["fator_conversao"]) for r in rows}


def salvar_mapeamento(
    conn: sqlite3.Connection,
    fornecedor_cnpj: str,
    codigo_fornecedor: str,
    insumo_id: int,
    fator_conversao: float = 1.0,
) -> None:
    conn.execute(
        """INSERT INTO compras_mapeamento_produtos
           (fornecedor_cnpj, codigo_produto_fornecedor, insumo_id, fator_conversao)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(fornecedor_cnpj, codigo_produto_fornecedor) DO UPDATE SET
           insumo_id = excluded.insumo_id, fator_conversao = excluded.fator_conversao""",
        (fornecedor_cnpj, codigo_fornecedor, insumo_id, fator_conversao),
    )
