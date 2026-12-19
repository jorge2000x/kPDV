"""Foto de produto (F-035): cópia redimensionada WebP máx. 512px em ``photos/``.

Usa Pillow sob demanda (import preguiçoso): sem a lib, a operação falha com
erro de validação claro em vez de derrubar o cadastro. O banco guarda só o
caminho relativo ``photos/produto-<id>.webp`` (relativo ao data_dir).
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from src import config
from src.db.repos import produtos as produtos_repo
from src.domain.erros import ValidationError

MAX_PIXELS = 512


def caminho_foto(produto: produtos_repo.Produto) -> Path | None:
    """Caminho absoluto da foto do produto, se houver."""
    if not produto.foto_path:
        return None
    return config.data_dir() / produto.foto_path


def salvar_foto_produto(conn: sqlite3.Connection, produto_id: int,
                        caminho_origem: str | Path) -> str:
    """Copia/redimensiona a imagem para ``photos/produto-<id>.webp`` e grava no banco.

    Retorna o caminho relativo gravado. Levanta ``ValidationError`` para
    arquivo inexistente/imagem inválida/Pillow ausente e
    ``ResourceNotFoundError`` para produto inexistente.
    """
    try:
        from PIL import Image
    except ImportError:
        raise ValidationError(
            "Pillow não instalado — instale com: pip install pillow"
        ) from None

    origem = Path(caminho_origem).expanduser()
    if not origem.is_file():
        raise ValidationError(f"arquivo de foto não encontrado: {origem}")

    produtos_repo.obter_produto(conn, produto_id)  # levanta se não existir

    pasta = config.data_dir() / "photos"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"produto-{produto_id}.webp"
    temporario = pasta / f".produto-{produto_id}.tmp.webp"
    try:
        with Image.open(origem) as img:
            redimensionada = img.convert("RGB")
            redimensionada.thumbnail((MAX_PIXELS, MAX_PIXELS))
            redimensionada.save(temporario, "WEBP", quality=82)
    except Exception as exc:  # noqa: BLE001 — qualquer falha de decode vira validação
        temporario.unlink(missing_ok=True)
        raise ValidationError(f"imagem inválida ou ilegível: {origem.name}") from exc
    os.replace(temporario, destino)

    relativo = f"photos/produto-{produto_id}.webp"
    produtos_repo.definir_foto_path(conn, produto_id, relativo)
    return relativo
