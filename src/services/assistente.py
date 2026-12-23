"""Assistente de primeiro uso — setup inicial do kPDV. Plano 12."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from src.db.repos import config_emitente as config_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import seguranca as seg
from src.domain.erros import ValidationError


@dataclass
class PassoAssistente:
    titulo: str
    descricao: str
    concluido: bool = False


class AssistentePrimeiroUso:
    """Gerencia o setup inicial em etapas.

    Etapas:
    1. Criar usuário admin
    2. Dados do emitente
    3. Ambiente (homologação por padrão)
    4. Certificado A1
    5. CSC
    6. Impressoras
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def passo_atual(self) -> PassoAssistente:
        cfg = config_repo.obter(self._conn)
        tem_admin = self.tem_admin()
        tem_emitente = cfg.razao_social and cfg.razao_social != "A DEFINIR"
        tem_certificado = bool(cfg.caminho_certificado_a1)
        tem_csc = bool(cfg.csc_id)

        if not tem_admin:
            return PassoAssistente("Usuário admin", "Crie o primeiro usuário administrador")
        if not tem_emitente:
            return PassoAssistente("Dados do emitente", "Informe CNPJ, IE e endereço")
        if not tem_certificado:
            return PassoAssistente("Certificado A1", "Importe o arquivo .pfx")
        if not tem_csc:
            return PassoAssistente("CSC", "Configure o CSC da SEFAZ")
        return PassoAssistente("Concluído", "Setup inicial completo")

    def tem_admin(self) -> bool:
        return any(u.papel == "admin" for u in usuarios_repo.listar(self._conn))

    def criar_admin(self, nome: str, login: str, senha: str) -> int:
        # Só o primeiro acesso cria admin: depois disso, a criação passa pela tela de usuários
        if self.tem_admin():
            raise ValidationError("já existe um administrador cadastrado")
        if not nome.strip():
            raise ValidationError("informe o nome do administrador")
        if len(login) < 3:
            raise ValidationError("login deve ter pelo menos 3 caracteres")
        return usuarios_repo.criar(self._conn, nome.strip(), login, senha, "admin")

    def salvar_emitente(self, dados: dict) -> None:
        if not seg.validar_cnpj(dados.get("cnpj", "")):
            raise ValidationError(f"CNPJ inválido: {dados.get('cnpj')}")
        atual = config_repo.obter(self._conn)
        cfg = config_repo.ConfigEmitente(
            razao_social=dados["razao_social"],
            nome_fantasia=dados.get("nome_fantasia", dados["razao_social"]),
            cnpj=dados["cnpj"],
            inscricao_estadual=dados.get("inscricao_estadual", "ISENTO"),
            crt=dados.get("crt", 1),
            uf=dados.get("uf", "PB"),
            codigo_municipio_ibge=dados.get("codigo_municipio_ibge", "2507507"),
            logradouro=dados.get("logradouro", ""),
            numero=dados.get("numero", "0"),
            bairro=dados.get("bairro", ""),
            cep=dados.get("cep", ""),
            ambiente=2,  # homologação por padrão
        )
        # Preserva o que o assistente não edita (certificado, CSC, numeração,
        # impressoras) — antes os defaults apagavam a configuração existente.
        cfg.proximo_numero_nfce = atual.proximo_numero_nfce
        cfg.csc_id = atual.csc_id
        cfg.csc_token = atual.csc_token
        cfg.caminho_certificado_a1 = atual.caminho_certificado_a1
        cfg.senha_certificado_a1 = atual.senha_certificado_a1
        cfg.impressora_caixa_tipo = atual.impressora_caixa_tipo
        cfg.impressora_caixa_destino = atual.impressora_caixa_destino
        cfg.impressora_cozinha_tipo = atual.impressora_cozinha_tipo
        cfg.impressora_cozinha_destino = atual.impressora_cozinha_destino
        cfg.impressora_bar_tipo = getattr(atual, "impressora_bar_tipo", "tcp")
        cfg.impressora_bar_destino = getattr(atual, "impressora_bar_destino", None)
        cfg.serie_nfe = atual.serie_nfe
        cfg.proximo_numero_nfe = atual.proximo_numero_nfe
        cfg.nfe_habilitada = atual.nfe_habilitada
        config_repo.salvar(self._conn, cfg)

    def salvar_certificado(self, caminho_pfx: Path, senha: str) -> None:
        from src.services import segredos

        if not caminho_pfx.exists():
            raise FileNotFoundError(f"arquivo não encontrado: {caminho_pfx}")
        # Copia para data_dir/certificados/ com 0600
        from src import config

        cert_dir = config.data_dir() / "certificados"
        cert_dir.mkdir(parents=True, exist_ok=True)
        destino = cert_dir / caminho_pfx.name
        import shutil

        shutil.copy2(caminho_pfx, destino)
        import os

        os.chmod(destino, 0o600)
        # Salva senha no keyring
        marcador = segredos.salvar_senha_certificado(senha)
        cfg = config_repo.obter(self._conn)
        cfg.caminho_certificado_a1 = str(destino)
        cfg.senha_certificado_a1 = marcador  # 'keyring:a1' ou None
        config_repo.salvar(self._conn, cfg)

    def salvar_csc(self, csc_id: str, csc_token: str) -> None:
        from src.services import segredos

        cfg = config_repo.obter(self._conn)
        cfg.csc_id = csc_id
        # Token vai para o keyring (marcador no banco) — nunca em claro.
        cfg.csc_token = segredos.salvar_csc_token(csc_token)
        config_repo.salvar(self._conn, cfg)

    def concluir(self) -> bool:
        passo = self.passo_atual()
        return passo.titulo == "Concluído"
