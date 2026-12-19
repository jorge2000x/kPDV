"""Testes dos repositórios base (config_emitente, parametros, usuarios)."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import config_emitente, parametros, usuarios
from src.domain.erros import DuplicateError, RegraDeNegocioError


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


class TestConfigEmitente:
    def test_obter_cria_padrao(self, conn):
        cfg = config_emitente.obter(conn)
        assert cfg.id == 1
        assert cfg.uf == "PB"
        assert cfg.ambiente == 2
        assert cfg.serie_nfce == 1
        assert cfg.proximo_numero_nfce == 1

    def test_salvar_e_reler(self, conn):
        cfg = config_emitente.obter(conn)
        cfg.razao_social = "Restaurante Teste Ltda"
        cfg.cnpj = "12.345.678/0001-90"
        cfg.crt = 3
        config_emitente.salvar(conn, cfg)
        lido = config_emitente.obter(conn)
        assert lido.razao_social == "Restaurante Teste Ltda"
        assert lido.cnpj == "12.345.678/0001-90"
        assert lido.crt == 3

    def test_reservar_numero_atomico(self, conn):
        serie, numero = config_emitente.reservar_proximo_numero_nfce(conn)
        assert (serie, numero) == (1, 1)
        serie, numero = config_emitente.reservar_proximo_numero_nfce(conn)
        assert (serie, numero) == (1, 2)
        cfg = config_emitente.obter(conn)
        assert cfg.proximo_numero_nfce == 3


class TestParametros:
    def test_obter_com_padrao(self, conn):
        assert parametros.obter(conn, "inexistente") is None
        assert parametros.obter(conn, "inexistente", "padrao") == "padrao"
        assert parametros.obter_int(conn, "inexistente", 42) == 42

    def test_definir_e_obter(self, conn):
        parametros.definir(conn, "minha_chave", "meu_valor")
        assert parametros.obter(conn, "minha_chave") == "meu_valor"
        parametros.definir(conn, "minha_chave", "novo_valor")
        assert parametros.obter(conn, "minha_chave") == "novo_valor"

    def test_valores_default_da_migracao(self, conn):
        assert parametros.obter_int(conn, "taxa_servico_percentual") == 10
        assert parametros.obter_int(conn, "janela_cancelamento_nfce_min") == 30
        assert parametros.obter_int(conn, "limite_cpf_obrigatorio_centavos") == 50000

    def test_listar(self, conn):
        todos = parametros.listar(conn)
        assert "taxa_servico_percentual" in todos
        assert todos["taxa_servico_percentual"] == "10"


class TestUsuarios:
    def test_criar_e_autenticar(self, conn):
        uid = usuarios.criar(conn, "João Silva", "joao", "senha123", "caixa")
        assert uid > 0
        user = usuarios.autenticar(conn, "joao", "senha123")
        assert user is not None
        assert user.nome == "João Silva"
        assert user.papel == "caixa"
        assert user.ativo is True

    def test_autenticar_senha_errada(self, conn):
        usuarios.criar(conn, "Maria", "maria", "senha123", "admin")
        assert usuarios.autenticar(conn, "maria", "errada") is None

    def test_autenticar_login_inexistente(self, conn):
        assert usuarios.autenticar(conn, "naoexiste", "qualquer") is None

    def test_login_duplicado(self, conn):
        usuarios.criar(conn, "Ana", "ana", "senha123", "garcom")
        with pytest.raises(DuplicateError):
            usuarios.criar(conn, "Ana outra", "ana", "outrasenha123", "caixa")

    def test_papel_invalido(self, conn):
        with pytest.raises(RegraDeNegocioError):
            usuarios.criar(conn, "X", "x", "senha123", "superuser")

    def test_senha_curta(self, conn):
        with pytest.raises(RegraDeNegocioError):
            usuarios.criar(conn, "X", "x", "abc", "caixa")

    def test_desativar(self, conn):
        uid = usuarios.criar(conn, "Bob", "bob", "senha123", "caixa")
        assert usuarios.autenticar(conn, "bob", "senha123") is not None
        usuarios.desativar(conn, uid)
        assert usuarios.autenticar(conn, "bob", "senha123") is None

    def test_listar(self, conn):
        usuarios.criar(conn, "Carlos", "carlos", "senha123", "admin")
        usuarios.criar(conn, "Daniela", "daniela", "senha123", "garcom")
        lista = usuarios.listar(conn)
        assert len(lista) == 2
        nomes = {u.nome for u in lista}
        assert nomes == {"Carlos", "Daniela"}

    def test_hash_nao_e_texto_plano(self, conn):
        usuarios.criar(conn, "Eve", "eve", "supersecret", "admin")
        row = conn.execute("SELECT senha_hash FROM usuarios WHERE login = 'eve'").fetchone()
        assert "supersecret" not in row["senha_hash"]
        assert row["senha_hash"].startswith(("scrypt$", "argon2id$"))
