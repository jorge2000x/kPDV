"""Diretórios locais (XDG) do kPDV.

Tudo fica em ``$XDG_DATA_HOME/pdv-restaurante`` (padrão ``~/.local/share/pdv-restaurante``).
Sobrescreva com a variável ``KPDV_DATA_DIR`` (útil em testes e instalações em outro disco).
"""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = "pdv-restaurante"


def data_dir() -> Path:
    override = os.environ.get("KPDV_DATA_DIR")
    if override:
        return Path(override).expanduser()
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / APP_DIR_NAME


def db_path() -> Path:
    return data_dir() / "pdv.db"


def xml_dir(ano_mes: str | None = None) -> Path:
    """Pasta dos XMLs fiscais; ``ano_mes`` no formato ``AAAA-MM``."""
    base = data_dir() / "xml"
    return base / ano_mes if ano_mes else base


def backup_dir() -> Path:
    return data_dir() / "backup"


def log_dir() -> Path:
    return data_dir() / "logs"


def ensure_dirs() -> None:
    """Cria a árvore de diretórios; a pasta de dados fica restrita ao usuário (0700)."""
    root = data_dir()
    root.mkdir(parents=True, exist_ok=True)
    os.chmod(root, 0o700)
    for sub in (xml_dir(), backup_dir(), log_dir()):
        sub.mkdir(parents=True, exist_ok=True)


def config_toml_path() -> Path:
    """Caminho do arquivo de configuração TOML local."""
    return data_dir() / "config.toml"


def carregar_config_toml() -> dict:
    """Carrega configuração TOML do diretório de dados.

    Fase M0, S-5: lê config.toml do data_dir. Retorna dict vazio se não existir.
    Sobrescreve com variável KPDV_CONFIG_TOML.
    """
    try:
        import tomllib
    except ImportError:
        return {}
    path = Path(os.environ.get("KPDV_CONFIG_TOML", config_toml_path()))
    if not path.exists():
        return {}
    try:
        with open(path, "rb") as f:
            return tomllib.load(f)
    except Exception:  # noqa: BLE001 — config inválida retorna vazio
        return {}


def obter_config(chave: str, padrao=None):
    """Obtém valor de configuração TOML por chave pontuada (ex.: 'impressora.caixa')."""
    config = carregar_config_toml()
    partes = chave.split(".")
    valor = config
    for parte in partes:
        if isinstance(valor, dict) and parte in valor:
            valor = valor[parte]
        else:
            return padrao
    return valor
