"""Seed idempotente de dados iniciais (fase M0, S-2).

Insere dados de infraestrutura (parâmetros padrão) de forma idempotente.
Roles e permissões são populados pela migration 014.
"""

from __future__ import annotations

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
        # Chave canônica (migração 002); código lê esta chave — não duplicar.
        ("taxa_servico_percentual", "10"),
    ]
    for chave, valor in params:
        conn.execute(
            "INSERT OR IGNORE INTO parametros (chave, valor) VALUES (?, ?)",
            (chave, valor),
        )


def executar_seed(conn: sqlite3.Connection) -> None:
    """Executa todos os seeds de forma idempotente."""
    with transaction(conn):
        seed_parametros_padrao(conn)
