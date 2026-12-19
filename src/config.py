"""Diretórios locais (XDG) e configuração TOML do kPDV.

Tudo fica em ``$XDG_DATA_HOME/pdv-restaurante`` (padrão ``~/.local/share/pdv-restaurante``).

Precedência do diretório de dados: variável de ambiente ``KPDV_DATA_DIR`` >
``[geral] data_dir`` do TOML > padrão XDG. O arquivo TOML é localizado por
``KPDV_CONFIG_TOML`` ou, nesta ordem: ``<data_dir>/config.toml``,
``./config.local.toml`` (git-ignorado) e ``./config.toml`` (padrão versionado).
"""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR_NAME = "pdv-restaurante"
_RAIZ_REPO = Path(__file__).resolve().parent.parent


def _candidatos_toml_raiz() -> list[Path]:
    """Arquivos TOML independentes de ``data_dir`` (raiz do repo / env)."""
    candidatos: list[Path] = []
    env = os.environ.get("KPDV_CONFIG_TOML")
    if env:
        candidatos.append(Path(env).expanduser())
    candidatos.append(_RAIZ_REPO / "config.local.toml")
    candidatos.append(_RAIZ_REPO / "config.toml")
    return candidatos


def _ler_toml(caminho: Path) -> dict:
    try:
        import tomllib
    except ImportError:  # pragma: no cover — tomllib é stdlib desde 3.11
        return {}
    try:
        with open(caminho, "rb") as f:
            return tomllib.load(f)
    except Exception:  # noqa: BLE001 — TOML inválido não pode derrubar o app
        return {}


def _toml_da_raiz() -> dict:
    for caminho in _candidatos_toml_raiz():
        if caminho.exists():
            return _ler_toml(caminho)
    return {}


def data_dir() -> Path:
    override = os.environ.get("KPDV_DATA_DIR")
    if override:
        return Path(override).expanduser()
    geral = _toml_da_raiz().get("geral")
    if isinstance(geral, dict) and geral.get("data_dir"):
        return Path(str(geral["data_dir"])).expanduser()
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
    """Carrega a configuração TOML efetiva (primeiro arquivo que existir).

    Ordem: ``KPDV_CONFIG_TOML`` > ``<data_dir>/config.toml`` >
    ``./config.local.toml`` > ``./config.toml`` (padrão versionado).
    Retorna ``{}`` se nenhum existir ou se estiver inválido.
    """
    env = os.environ.get("KPDV_CONFIG_TOML")
    if env:
        caminho = Path(env).expanduser()
        return _ler_toml(caminho) if caminho.exists() else {}
    for caminho in (
        config_toml_path(),
        _RAIZ_REPO / "config.local.toml",
        _RAIZ_REPO / "config.toml",
    ):
        if caminho.exists():
            return _ler_toml(caminho)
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
