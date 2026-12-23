"""Seed idempotente de dados iniciais (fase M0, S-2).

Insere dados de infraestrutura (parâmetros padrão) de forma idempotente.
Roles e permissões são populados pela migration 014.
"""

from __future__ import annotations

import os
import sqlite3

from src.db.database import transaction


def seed_parametros_padrao(conn: sqlite3.Connection) -> None:
    """Insere parâmetros padrão se ainda não existirem."""
    params = [
        ("desconto_grande_percentual", "10"),
        ("limite_cpf_obrigatorio_centavos", "50000"),
        ("janela_cancelamento_nfce_min", "30"),
        ("prazo_transmissao_contingencia_h", "24"),
        ("intervalo_reenvio_contingencia_s", "300"),
        ("emitir_nfce_automatico", "0"),
        ("caixa_cego_ativo", "1"),
        ("terminal_mostrar_taxa_padrao", "1"),
        ("qr_versao3", "0"),  # NT 2025.001: QR v3 dispensa CSC (1=ligado)
        # Chave canônica (migração 002); código lê esta chave — não duplicar.
        ("taxa_servico_percentual", "10"),
    ]
    for chave, valor in params:
        conn.execute(
            "INSERT OR IGNORE INTO parametros (chave, valor) VALUES (?, ?)",
            (chave, valor),
        )


def seed_cardapio_demo(conn: sqlite3.Connection) -> None:
    """Cardápio demo completo de restaurante exemplo (gate M1) — idempotente.

    Carregado apenas com ``KPDV_SEED_DEMO=1`` (nunca em produção por padrão):
    4 categorias, 8 produtos (pizzas com grade P/M/G), adicionais e 2 grupos
    de modificadores — "Ponto da carne" obrigatório (min=1) no X-Burguer.
    """
    from src.db.repos import produtos as produtos_repo

    categorias = {
        nome: _categoria_id(conn, nome, setor, ordem)
        for nome, setor, ordem in [
            ("Pizzas", "cozinha", 1),
            ("Lanches", "cozinha", 2),
            ("Bebidas", "bar", 3),
            ("Sobremesas", "cozinha", 4),
        ]
    }
    produtos_demo = [
        ("Pizzas", "Pizza Margherita", 3990, "DEMO-PIZ-MAR", '{"G": 4990, "M": 3990, "P": 2990}'),
        ("Pizzas", "Pizza Calabresa", 4490, "DEMO-PIZ-CAL", '{"G": 5490, "M": 4490, "P": 3490}'),
        ("Lanches", "X-Burguer", 1990, "DEMO-LAN-XB", None),
        ("Lanches", "X-Salada", 2290, "DEMO-LAN-XS", None),
        ("Bebidas", "Refrigerante Lata", 500, "DEMO-BEB-REF", None),
        ("Bebidas", "Suco Natural", 800, "DEMO-BEB-SUC", None),
        ("Bebidas", "Milkshake", 1490, "DEMO-BEB-MIL", None),
        ("Sobremesas", "Pudim de Leite", 1200, "DEMO-SOB-PUD", None),
    ]
    ids_produtos: dict[str, int] = {}
    for categoria_nome, nome, preco, codigo, grade in produtos_demo:
        pid = _produto_id_demo(conn, produtos_repo, categorias[categoria_nome], nome, preco, codigo)
        ids_produtos[nome] = pid
        if grade:
            produtos_repo.definir_grade_preco(conn, pid, grade)

    grupo_ponto = _grupo_id(conn, produtos_repo, "Ponto da carne", 1, 1, 0)
    grupo_adicionais = _grupo_id(conn, produtos_repo, "Adicionais", 0, 9, 0)
    for nome_ad, preco_ad, grupo in [
        ("Ao ponto", 0, grupo_ponto),
        ("Bem passado", 0, grupo_ponto),
        ("Mal passado", 0, grupo_ponto),
        ("Queijo extra", 300, grupo_adicionais),
        ("Bacon crocante", 400, grupo_adicionais),
        ("Molho da casa", 0, grupo_adicionais),
    ]:
        _adicional_demo(conn, produtos_repo, nome_ad, preco_ad, grupo)

    for nome_pizza in ("Pizza Margherita", "Pizza Calabresa"):
        produtos_repo.vincular_grupo_produto(conn, ids_produtos[nome_pizza], grupo_adicionais)
    for nome_lanche in ("X-Burguer", "X-Salada"):
        produtos_repo.vincular_grupo_produto(conn, ids_produtos[nome_lanche], grupo_ponto)
        produtos_repo.vincular_grupo_produto(conn, ids_produtos[nome_lanche], grupo_adicionais)


def _categoria_id(conn, nome: str, setor: str, ordem: int) -> int:
    row = conn.execute("SELECT id FROM categorias WHERE nome = ?", (nome,)).fetchone()
    if row:
        return row["id"]
    from src.db.repos import produtos as produtos_repo

    return produtos_repo.criar_categoria(conn, nome, ordem, setor)


def _produto_id_demo(conn, produtos_repo, categoria_id: int, nome: str, preco: int, codigo: str) -> int:
    row = conn.execute("SELECT id FROM produtos WHERE codigo_interno = ?", (codigo,)).fetchone()
    if row:
        return row["id"]
    return produtos_repo.criar_produto(
        conn,
        categoria_id,
        nome,
        preco,
        "21069090",
        "102",
        codigo_interno=codigo,
        unidade="UN",
        cfop="5102",
    )


def _grupo_id(conn, produtos_repo, nome: str, minimo: int, maximo: int, livre: int) -> int:
    row = conn.execute("SELECT id FROM grupos_modificadores WHERE nome = ?", (nome,)).fetchone()
    if row:
        return row["id"]
    return produtos_repo.criar_grupo_modificador(conn, nome, minimo, maximo, livre)


def _adicional_demo(conn, produtos_repo, nome: str, preco: int, grupo_id: int) -> int:
    row = conn.execute("SELECT id FROM adicionais WHERE nome = ?", (nome,)).fetchone()
    adicional_id = row["id"] if row else produtos_repo.criar_adicional(conn, nome, preco)
    produtos_repo.atribuir_adicional_grupo(conn, adicional_id, grupo_id)
    return adicional_id


def executar_seed(conn: sqlite3.Connection) -> None:
    """Executa todos os seeds de forma idempotente."""
    with transaction(conn):
        seed_parametros_padrao(conn)
        if os.environ.get("KPDV_SEED_DEMO") == "1":
            seed_cardapio_demo(conn)
