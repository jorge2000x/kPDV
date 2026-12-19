"""Testes dos planos 12 (segurança) e 13 (backup, logs, exportação)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

import pytest

from src.db import database
from src.domain import seguranca as seg
from src.domain.erros import RegraDeNegocioError, ValidationError
from src.services import backup_service, exportacao_xml, logging_config

NOW = datetime(2026, 12, 18, 14, 0, 0)


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


class TestSeguranca:
    def test_hash_e_verificar_senha(self):
        h = seg.hash_senha("minhasenha")
        # Argon2id quando a lib está presente; scrypt legado como fallback
        assert h.startswith(("scrypt$", "argon2id$"))
        assert seg.verificar_senha("minhasenha", h) is True
        assert seg.verificar_senha("errada", h) is False

    def test_hash_pin(self):
        h = seg.hash_pin("1234")
        assert seg.verificar_senha("1234", h) is True
        with pytest.raises(ValidationError):
            seg.hash_pin("12")  # muito curto
        with pytest.raises(ValidationError):
            seg.hash_pin("abcdef")  # não numérico

    def test_tentativas_login_bloqueio(self):
        tent = seg.TentativasLogin()
        for _ in range(5):
            tent.registrar_falha(NOW)
        assert tent.esta_bloqueado(NOW) is True
        assert tent.esta_bloqueado(NOW + timedelta(minutes=2)) is False

    def test_tentativas_reset_apos_sucesso(self):
        tent = seg.TentativasLogin()
        tent.registrar_falha(NOW)
        tent.registrar_falha(NOW)
        tent.registrar_sucesso()
        assert tent.contador == 0
        assert tent.bloqueado_ate is None

    def test_exigir_papel_permitido(self):
        seg.exigir_papel("fechar_comanda", "caixa")  # não levanta
        seg.exigir_papel("lancar_item", "garcom")  # não levanta

    def test_exigir_papel_negado(self):
        with pytest.raises(RegraDeNegocioError):
            seg.exigir_papel("fechar_comanda", "garcom")
        with pytest.raises(RegraDeNegocioError):
            seg.exigir_papel("config_fiscal", "caixa")

    def test_pode(self):
        assert seg.pode("emitir_nfce", "caixa") is True
        assert seg.pode("emitir_nfce", "garcom") is False
        assert seg.pode("cadastros", "admin") is True

    def test_validar_certificado_ok(self):
        info = seg.InfoCertificado(
            cnpj="12345678000190",
            validade_ate=NOW + timedelta(days=365),
            alias="teste",
        )
        alertas = seg.validar_certificado(info, "12345678000190", NOW)
        assert alertas == []

    def test_validar_certificado_cnpj_diferente(self):
        info = seg.InfoCertificado(
            cnpj="98765432000100",
            validade_ate=NOW + timedelta(days=365),
            alias="teste",
        )
        alertas = seg.validar_certificado(info, "12345678000190", NOW)
        assert len(alertas) == 1
        assert "difere" in alertas[0]

    def test_validar_certificado_vencido(self):
        info = seg.InfoCertificado(
            cnpj="12345678000190",
            validade_ate=NOW - timedelta(days=1),
            alias="teste",
        )
        alertas = seg.validar_certificado(info, "12345678000190", NOW)
        assert any("VENCIDO" in a for a in alertas)

    def test_validar_certificado_vence_em_breve(self):
        info = seg.InfoCertificado(
            cnpj="12345678000190",
            validade_ate=NOW + timedelta(days=15),
            alias="teste",
        )
        alertas = seg.validar_certificado(info, "12345678000190", NOW)
        assert any("renove" in a for a in alertas)

    def test_validar_cnpj_valido(self):
        assert seg.validar_cnpj("11.222.333/0001-81") is True
        assert seg.validar_cnpj("11.222.333/0001-82") is False
        assert seg.validar_cnpj("123") is False

    def test_validar_cpf_valido(self):
        assert seg.validar_cpf("123.456.789-09") is True
        assert seg.validar_cpf("123.456.789-00") is False
        assert seg.validar_cpf("111.111.111-11") is False  # todos iguais


class TestBackupService:
    def test_backup_db(self, conn, tmp_path):
        destino = backup_service.backup_db(conn, tmp_path / "backup")
        assert destino.exists()
        assert backup_service.verificar_integridade(destino) is True

    def test_copiar_xmls_novos(self, tmp_path):
        origem = tmp_path / "xml_origem"
        destino = tmp_path / "xml_destino"
        origem.mkdir()
        (origem / "nota1.xml").write_text("<nota>1</nota>")
        (origem / "nota2.xml").write_text("<nota>2</nota>")
        copiados = backup_service.copiar_xmls_novos(origem, destino)
        assert copiados == 2
        assert (destino / "nota1.xml").exists()
        # Segunda chamada: nada a copiar
        copiados = backup_service.copiar_xmls_novos(origem, destino)
        assert copiados == 0

    def test_rotacionar_backups(self, tmp_path):
        for i in range(25):
            (tmp_path / f"pdv-20260101-00000{i}.db").touch()
        removidos = backup_service.rotacionar_backups(tmp_path, diarios=7, semanais=4, mensais=12)
        restantes = len(list(tmp_path.glob("pdv-*.db")))
        assert restantes == 23  # 7+4+12 = 23
        assert removidos == 2


class TestLoggingConfig:
    def test_filtro_segredos_mascara_senha(self):
        filtro = logging_config.FiltroSegredos()
        record = logging.LogRecord("test", logging.INFO, "", 0, "senha=supersecret123", (), None)
        resultado = filtro.filter(record)
        assert resultado is True
        assert "supersecret123" not in record.msg
        assert "***MASKED***" in record.msg

    def test_filtro_segredos_mascara_csc(self):
        filtro = logging_config.FiltroSegredos()
        record = logging.LogRecord("test", logging.INFO, "", 0, "csc_token=abc123xyz", (), None)
        filtro.filter(record)
        assert "abc123xyz" not in record.msg

    def test_filtro_segredos_mascara_chave_acesso(self):
        filtro = logging_config.FiltroSegredos()
        chave = "A" * 44  # chave de acesso NFC-e
        record = logging.LogRecord("test", logging.INFO, "", 0, f"chave={chave}", (), None)
        filtro.filter(record)
        assert chave not in record.msg
        assert "***CHAVE***" in record.msg


class TestExportacaoXml:
    def test_exportar_mes_cria_zip(self, conn, tmp_path):
        # Insere dados de teste
        conn.execute(
            "INSERT INTO pedidos (tipo, total_centavos) VALUES ('balcao', 1990)"
        )
        pedido_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute(
            """INSERT INTO notas_fiscais (pedido_id, serie, numero, ambiente, status, emitida_em)
               VALUES (?, 1, 1, 2, 'autorizada', '2026-12-18 14:00:00')""",
            (pedido_id,),
        )
        zip_path = exportacao_xml.exportar_mes(conn, "2026-12", tmp_path)
        assert zip_path.exists()
        assert zip_path.name == "nfce-2026-12.zip"
        import zipfile
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            assert "resumo.csv" in names

    def test_gerar_pacote_suporte(self, conn, tmp_path):
        zip_path = exportacao_xml.gerar_pacote_suporte(conn, tmp_path)
        assert zip_path.exists()
        assert zip_path.name.startswith("suporte-")
        import zipfile
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            assert "info.txt" in names
            info = zf.read("info.txt").decode()
            assert "kPDV" in info
            assert "Python" in info
