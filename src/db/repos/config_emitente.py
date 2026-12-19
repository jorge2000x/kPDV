"""Repositório de config_emitente (singleton id=1)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from src.db.database import transaction


@dataclass
class ConfigEmitente:
    id: int = 1
    razao_social: str = ""
    nome_fantasia: str = ""
    cnpj: str = ""
    inscricao_estadual: str = ""
    crt: int = 1
    uf: str = "PB"
    codigo_municipio_ibge: str = ""
    municipio: str = ""
    logradouro: str = ""
    numero: str = ""
    bairro: str = ""
    cep: str = ""
    ambiente: int = 2
    serie_nfce: int = 1
    proximo_numero_nfce: int = 1
    csc_id: str | None = None
    csc_token: str | None = None
    caminho_certificado_a1: str | None = None
    senha_certificado_a1: str | None = None
    impressora_caixa_tipo: str = "tcp"
    impressora_caixa_destino: str | None = None
    impressora_cozinha_tipo: str = "tcp"
    impressora_cozinha_destino: str | None = None
    impressora_bar_tipo: str = "tcp"
    impressora_bar_destino: str | None = None
    serie_nfe: int = 1
    proximo_numero_nfe: int = 1
    nfe_habilitada: int = 0


_CAMPOS = [f.name for f in ConfigEmitente.__dataclass_fields__.values() if f.name != "id"]

# Valores mínimos para satisfaiser NOT NULL na inserção inicial.
_DADOS_MINIMOS = {
    "razao_social": "A DEFINIR",
    "nome_fantasia": "A DEFINIR",
    "cnpj": "00.000.000/0001-00",
    "inscricao_estadual": "ISENTO",
    "crt": 1,
    "codigo_municipio_ibge": "0000000",
    "municipio": "",
    "logradouro": "A DEFINIR",
    "numero": "0",
    "bairro": "A DEFINIR",
    "cep": "00000-000",
}


def _inserir_padrao(conn: sqlite3.Connection) -> None:
    cols = ["id"] + list(_DADOS_MINIMOS.keys())
    vals = [1] + list(_DADOS_MINIMOS.values())
    placeholders = ", ".join("?" for _ in cols)
    conn.execute(
        f"INSERT OR IGNORE INTO config_emitente ({', '.join(cols)}) VALUES ({placeholders})",
        vals,
    )


def obter(conn: sqlite3.Connection) -> ConfigEmitente:
    """Retorna a configuração do emitente. Cria linha padrão se não existir."""
    row = conn.execute("SELECT * FROM config_emitente WHERE id = 1").fetchone()
    if row is None:
        with transaction(conn):
            _inserir_padrao(conn)
        row = conn.execute("SELECT * FROM config_emitente WHERE id = 1").fetchone()
    return ConfigEmitente(**{k: row[k] for k in row.keys()})  # noqa: SIM118 — sqlite3.Row não é iterável


def salvar(conn: sqlite3.Connection, dados: ConfigEmitente) -> None:
    """Upsert da configuração (sempre id=1)."""
    sets = ", ".join(f"{c} = :{c}" for c in _CAMPOS)
    params = {c: getattr(dados, c) for c in _CAMPOS}
    params["id"] = 1
    with transaction(conn):
        conn.execute(
            f"INSERT INTO config_emitente (id, {', '.join(_CAMPOS)}) "
            f"VALUES (:id, {', '.join(':' + c for c in _CAMPOS)}) "
            f"ON CONFLICT(id) DO UPDATE SET {sets}",
            params,
        )


def reservar_proximo_numero_nfce(conn: sqlite3.Connection) -> tuple[int, int]:
    """Reserva (serie, numero) de forma atômica. Retorna os valores ANTES do incremento."""
    with transaction(conn):
        row = conn.execute(
            "SELECT serie_nfce, proximo_numero_nfce FROM config_emitente WHERE id = 1"
        ).fetchone()
        if row is None:
            _inserir_padrao(conn)
            row = conn.execute(
                "SELECT serie_nfce, proximo_numero_nfce FROM config_emitente WHERE id = 1"
            ).fetchone()
        serie, numero = row["serie_nfce"], row["proximo_numero_nfce"]
        conn.execute(
            "UPDATE config_emitente SET proximo_numero_nfce = proximo_numero_nfce + 1 WHERE id = 1"
        )
    return serie, numero


def reservar_proximo_numero_nfe(conn: sqlite3.Connection) -> tuple[int, int]:
    """Reserva (serie_nfe, proximo_numero_nfe) de forma atômica. Retorna os valores ANTES."""
    with transaction(conn):
        row = conn.execute(
            "SELECT serie_nfe, proximo_numero_nfe FROM config_emitente WHERE id = 1"
        ).fetchone()
        if row is None:
            _inserir_padrao(conn)
            row = conn.execute(
                "SELECT serie_nfe, proximo_numero_nfe FROM config_emitente WHERE id = 1"
            ).fetchone()
        serie, numero = row["serie_nfe"], row["proximo_numero_nfe"]
        conn.execute(
            "UPDATE config_emitente SET proximo_numero_nfe = proximo_numero_nfe + 1 WHERE id = 1"
        )
    return serie, numero
