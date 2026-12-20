"""Restauração de backup em duas fases, segura com o app fechado.

1. Com o app aberto: valida o backup, faz snapshot consistente do banco atual
   (backup API do SQLite, inclui o WAL) e deixa o backup em ``restore-pendente``.
   O banco vivo não é tocado: a conexão aberta continuaria apontando para o arquivo antigo.
2. No próximo start, antes de qualquer conexão: troca o banco pelo pendente e remove
   ``pdv.db-wal``/``-shm`` do banco antigo (um WAL órfão seria reaplicado sobre o restaurado).
"""

from __future__ import annotations

import logging
import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

from src.domain.erros import RegraDeNegocioError
from src.services import backup_service

logger = logging.getLogger("kpdv")

PENDENTE = "pdv.restore-pendente.db"


def snapshot_pre_restauracao(conn: sqlite3.Connection, data_dir: Path) -> Path:
    """Cópia consistente do banco atual (inclui o WAL), antes de qualquer restauração."""
    destino = data_dir / f"pdv-pre-restore-{datetime.now().strftime('%Y%m%d-%H%M%S')}.db"
    alvo = sqlite3.connect(destino)
    try:
        conn.backup(alvo)
    finally:
        alvo.close()
    return destino


def preparar(origem: Path, data_dir: Path) -> Path:
    """Valida o backup e o deixa pronto para ser aplicado no próximo start."""
    if not origem.exists():
        raise RegraDeNegocioError(f"Arquivo não encontrado: {origem}")
    if not backup_service.verificar_integridade(origem):
        raise RegraDeNegocioError("Backup corrompido — integridade falhou")
    pendente = data_dir / PENDENTE
    tmp = data_dir / f".{PENDENTE}.tmp"
    shutil.copy2(origem, tmp)
    if not backup_service.verificar_integridade(tmp):
        tmp.unlink(missing_ok=True)
        raise RegraDeNegocioError("Backup temporário corrompido — integridade falhou")
    os.replace(tmp, pendente)
    return pendente


def aplicar_pendente(data_dir: Path) -> str | None:
    """Chamar ANTES de abrir o banco. Troca o banco pelo restaurado, se houver pendência."""
    pendente = data_dir / PENDENTE
    if not pendente.exists():
        return None
    if not backup_service.verificar_integridade(pendente):
        pendente.unlink(missing_ok=True)
        logger.error("restauração pendente descartada: backup com integridade inválida")
        return None
    db = data_dir / "pdv.db"
    for sufixo in ("-wal", "-shm"):
        (data_dir / f"pdv.db{sufixo}").unlink(missing_ok=True)
    os.replace(pendente, db)
    logger.warning("backup restaurado na inicialização")
    return "Backup restaurado na inicialização."
