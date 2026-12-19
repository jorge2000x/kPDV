"""Backup consistente do SQLite + XMLs. Plano 13."""

from __future__ import annotations

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from src import config
from src.db import database


def backup_db(conn: sqlite3.Connection, diretorio: Path | None = None) -> Path:
    """Cria backup do banco com API .backup do SQLite. Retorna o caminho."""
    diretorio = diretorio or (config.data_dir() / "backup")
    diretorio.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    destino = diretorio / f"pdv-{timestamp}.db"
    database.backup(conn, destino)
    return destino


def verificar_integridade(caminho: Path) -> bool:
    """Abre a cópia e roda PRAGMA integrity_check. Retorna True se ok."""
    try:
        conn = sqlite3.connect(str(caminho))
        row = conn.execute("PRAGMA integrity_check").fetchone()
        conn.close()
        return row is not None and row[0] == "ok"
    except sqlite3.Error:
        return False


def listar_backups(diretorio: Path | None = None) -> list[dict]:
    """Lista backups com nome, data, tamanho e status de integridade."""
    diretorio = diretorio or config.backup_dir()
    if not diretorio.exists():
        return []
    backups = sorted(diretorio.glob("pdv-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [
        {
            "caminho": str(b),
            "nome": b.name,
            "data": datetime.fromtimestamp(b.stat().st_mtime).isoformat(),
            "tamanho": b.stat().st_size,
            "integridade": "ok" if verificar_integridade(b) else "corrompido",
        }
        for b in backups
    ]


def copiar_xmls_novos(origem: Path, destino: Path) -> int:
    """Copia XMLs de origem para destino que ainda não estão lá (compara nome)."""
    if not origem.exists():
        return 0
    destino.mkdir(parents=True, exist_ok=True)
    copiados = 0
    nomes_destino = {p.name for p in destino.glob("*.xml")}
    for xml in origem.rglob("*.xml"):
        if xml.name not in nomes_destino:
            alvo = destino / xml.relative_to(origem)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(xml, alvo)
            copiados += 1
    return copiados


def rotacionar_backups(diretorio: Path, diarios: int = 7,
                        semanais: int = 4, mensais: int = 12) -> int:
    """Remove backups antigos além da retenção. Retorna quantidade removida."""
    backups = sorted(diretorio.glob("pdv-*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    total_manter = diarios + semanais + mensais
    removidos = 0
    for old in backups[total_manter:]:
        old.unlink()
        removidos += 1
    return removidos


def backup_completo(conn: sqlite3.Connection, destino_externo: Path | None = None) -> dict:
    """Backup de ponta a ponta (fase 2, passo 9).

    1. Snapshot do SQLite
    2. Cópia de XMLs novos para destino externo (se informado)
    3. Verificação de integridade
    4. Rotação de backups antigos
    Retorna dict com resultados.
    """
    resultado: dict[str, Any] = {"backup_db": None, "xmls_copiados": 0, "integridade": False, "rotacionados": 0}
    
    # 1. Backup do banco
    path = backup_db(conn)
    resultado["backup_db"] = str(path)
    
    # 2. Copia XMLs para destino externo
    if destino_externo:
        xml_origem = config.data_dir() / "xml"
        xml_destino = destino_externo / "xml"
        resultado["xmls_copiados"] = copiar_xmls_novos(xml_origem, xml_destino)
        # Copia também o DB para o destino externo
        shutil.copy2(path, destino_externo / path.name)
    
    # 3. Verificação de integridade
    resultado["integridade"] = verificar_integridade(path)
    
    # 4. Rotação
    resultado["rotacionados"] = rotacionar_backups(config.backup_dir())
    
    return resultado


def restaurar(arquivo: Path, data_dir: Path | None = None) -> Path:
    """Restaura um backup. Guarda o banco atual como .antes-restore antes de substituir."""
    data_dir = data_dir or config.data_dir()
    db_atual = data_dir / "pdv.db"
    if not arquivo.exists():
        raise FileNotFoundError(f"backup não encontrado: {arquivo}")
    if not verificar_integridade(arquivo):
        raise ValueError("backup com integridade inválida")
    if db_atual.exists():
        backup_atual = data_dir / "pdv.antes-restore.db"
        shutil.copy2(db_atual, backup_atual)
    shutil.copy2(arquivo, db_atual)
    conn = database.connect(db_atual)
    database.migrate(conn)
    conn.close()
    return db_atual
