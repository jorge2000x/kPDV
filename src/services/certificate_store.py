"""Certificado digital A1 e CSC por ambiente (M5/F-2, F-059).

- ``A1KeyProvider``: caminho/senha do .pfx (senha resolvida do keyring).
- ``A3KeyProvider``: interface para leitor A3/token (provider alternativo do
  MVP) — implementação concreta por hardware fica fora do escopo.
- ``analisar_certificado``: validade/CNPJ via ``openssl pkcs12`` (sem prompt:
  stdin DEVNULL + senha passada por argumento apenas local).
- ``resolver_csc``: CSC do ambiente atual (homologação×produção) com
  fallback para as colunas legadas de ``config_emitente``.
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol

from src import config
from src.db.repos import config_emitente as config_repo
from src.domain.erros import ValidationError
from src.services import segredos


class KeyProvider(Protocol):
    """Fonte do certificado para o motor fiscal (A1 arquivo ou A3 leitor)."""

    def caminho_pfx(self) -> str | None: ...
    def senha_pfx(self) -> str | None: ...


@dataclass
class A1KeyProvider:
    """Provider A1: arquivo .pfx protegido + senha no keyring (padrão kPDV)."""

    cfg: config_repo.ConfigEmitente

    def caminho_pfx(self) -> str | None:
        return self.cfg.caminho_certificado_a1

    def senha_pfx(self) -> str | None:
        return segredos.obter_senha_certificado(self.cfg.senha_certificado_a1)


@dataclass
class A3KeyProvider:
    """Provider A3 (leitor/token): o hardware provê caminho+senha em runtime."""

    caminho: str | None = None
    senha: str | None = None

    def caminho_pfx(self) -> str | None:
        return self.caminho

    def senha_pfx(self) -> str | None:
        return self.senha


def _openssl_pfx_ok(caminho: Path, senha: str) -> bool | None:
    """Lê o .pfx com o openssl e a senha (via env, nunca no argv).

    Retorna True/False, ou None se o openssl não estiver instalado (não dá para
    validar: é diferente de senha errada). PFX legado (RC2/3DES) exige ``-legacy``
    no OpenSSL 3; tenta com e sem a opção.
    """
    openssl = shutil.which("openssl")
    if openssl is None:
        return None
    for extra in ([], ["-legacy"]):
        try:
            proc = subprocess.run(  # noqa: S603 — lista de argumentos, sem shell
                [openssl, "pkcs12", *extra, "-in", str(caminho), "-nokeys", "-passin", f"env:{_VAR_SENHA_PFX}"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                stdin=subprocess.DEVNULL,
                env={**os.environ, _VAR_SENHA_PFX: senha},
            )
        except (OSError, subprocess.SubprocessError):
            return False
        if proc.returncode == 0:
            return True
    return False


def importar_certificado_a1(conn: sqlite3.Connection, caminho_origem: str | Path, senha: str) -> Path:
    """Copia o .pfx para ``data_dir/certificados`` (0600) e guarda a senha no keyring.

    A senha é validada contra o arquivo antes de copiar: errada/corrompido
    levanta ValidationError e nada é gravado.
    """
    origem = Path(caminho_origem).expanduser()
    if not origem.is_file():
        raise ValidationError(f"arquivo de certificado não encontrado: {origem}")
    if origem.suffix.lower() != ".pfx":
        raise ValidationError("certificado A1 deve ser arquivo .pfx")
    valido = _openssl_pfx_ok(origem, senha)
    if valido is None:
        raise ValidationError("openssl não encontrado: instale o pacote openssl para validar o certificado")
    if not valido:
        raise ValidationError("senha do certificado inválida ou arquivo corrompido")
    cert_dir = config.data_dir() / "certificados"
    cert_dir.mkdir(parents=True, exist_ok=True)
    destino = cert_dir / origem.name
    shutil.copy2(origem, destino)
    os.chmod(destino, 0o600)
    marcador = segredos.salvar_senha_certificado(senha)
    cfg = config_repo.obter(conn)
    cfg.caminho_certificado_a1 = str(destino)
    cfg.senha_certificado_a1 = marcador
    config_repo.salvar(conn, cfg)
    return destino


_VAR_SENHA_PFX = "KPDV_PFX_SENHA"


def analisar_certificado(caminho: str | Path | None, senha: str = "") -> dict:
    """Extrai validade/CNPJ do A1 via openssl. Nunca levanta: falha = tudo None."""
    resultado: dict = {"vencimento": None, "cnpj": None, "alias": None}
    if not caminho or not Path(caminho).exists():
        return resultado
    openssl = shutil.which("openssl")
    if openssl is None:
        return resultado
    try:
        # A senha vai por variável de ambiente do subprocesso (-passin env:...),
        # para não aparecer em argv (visível via `ps`). Nunca é logada.
        ambiente = {**os.environ, _VAR_SENHA_PFX: senha}
        proc = subprocess.run(  # noqa: S603 — lista de argumentos, sem shell
            [openssl, "pkcs12", "-in", str(caminho), "-nokeys", "-passin", f"env:{_VAR_SENHA_PFX}"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
            stdin=subprocess.DEVNULL,
            env=ambiente,
        )
        if proc.returncode != 0:
            proc = subprocess.run(  # noqa: S603 — lista de argumentos, sem shell
                [openssl, "pkcs12", "-in", str(caminho), "-nokeys"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        if proc.returncode != 0:
            return resultado
        for linha in proc.stdout.splitlines():
            if "notAfter" in linha:
                try:
                    texto = " ".join(linha.split("=", 1)[1].split())
                    resultado["vencimento"] = datetime.strptime(texto, "%b %d %H:%M:%S %Y %Z")
                except (ValueError, IndexError):
                    pass
            elif "friendlyName" in linha and "=" in linha:
                resultado["alias"] = linha.split("=", 1)[1].strip() or None
            match_cnpj = re.search(r"CNPJ[:=]\s*([0-9.\-/]{14,18})", linha)
            if match_cnpj:
                resultado["cnpj"] = "".join(c for c in match_cnpj.group(1) if c.isdigit())
    except (OSError, subprocess.SubprocessError):
        pass
    return resultado


def dias_para_vencer(vencimento: datetime | None) -> int | None:
    if vencimento is None:
        return None
    return (vencimento - datetime.now()).days


def resolver_csc(conn: sqlite3.Connection, ambiente: int) -> tuple[str, str]:
    """(csc_id, csc_token) do ambiente (2=homolog, 1=prod) com fallback legado."""
    from src.db.repos import parametros as parametros_repo

    cfg = config_repo.obter(conn)
    sufixo = "homolog" if ambiente == 2 else "prod"
    csc_id = parametros_repo.obter(conn, f"csc_id_{sufixo}") or cfg.csc_id or ""
    marcador = parametros_repo.obter(conn, f"csc_token_{sufixo}") or cfg.csc_token
    csc_token = segredos.obter_csc_token(marcador) or ""
    return csc_id, csc_token
