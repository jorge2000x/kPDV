"""Testes de escpos_layout (bytes puros) e fila_impressao (repo)."""

from __future__ import annotations

import pytest

from src.db import database
from src.db.repos import fila_impressao as fila
from src.services import escpos_layout as lay
from src.services.printer_service import ErroImpressao, TcpTransporte, UsbTransporte


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "test.db")
    database.migrate(c)
    yield c
    c.close()


class TestEscposLayout:
    def test_inicializar(self):
        assert lay.inicializar() == b"\x1b@"

    def test_negrito(self):
        assert lay.negrito(True) == b"\x1bE\x01"
        assert lay.negrito(False) == b"\x1bE\x00"

    def test_tamanho(self):
        # largura=2, altura=2 → n = (1<<4)|1 = 0x11
        assert lay.tamanho(2, 2) == b"\x1d!\x11"

    def test_alinhar(self):
        assert lay.alinhar(lay.ALIGN_CENTER) == b"\x1ba\x01"

    def test_linha_preenchimento(self):
        result = lay.linha("Item", "R$ 10,00", largura=48)
        # "Item" (4) + espaços + "R$ 10,00" (8) = 48
        assert b"Item" in result
        assert b"R$ 10,00" in result
        assert result.endswith(b"\n")
        #कुल comprimento da linha (sem LF) = 48
        assert len(result.rstrip(b"\n")) == 48

    def test_codificacao_acentos_cp860(self):
        result = lay.texto("açãé", codepage="cp860")
        # cp860 codifica esses caracteres em bytes single
        assert len(result) == 4
        assert result.decode("cp860") == "açãé"

    def test_codificacao_fallback(self):
        # Caractere não mapeável vira '?'
        result = lay.texto("emoji 🎉", codepage="cp860")
        assert b"?" in result

    def test_qr_code_estrutura(self):
        result = lay.qr_code("https://exemplo.com")
        assert result.startswith(b"\x1d(k")  # GS ( k
        assert b"https://exemplo.com" in result

    def test_corte_parcial(self):
        assert lay.corte_parcial() == b"\x1dV\x01"

    def test_comanda_cabecalho(self):
        result = lay.comanda_cabecalho("Mesa 1", "14:30", garcom="João", via=2)
        assert b"COMANDA" in result
        assert "2ª VIA".encode("cp860") in result
        assert b"Mesa 1" in result
        assert b"Jo" in result  # João em cp860

    def test_comanda_item_normal(self):
        result = lay.comanda_item("2", "X-Burguer", observacao="sem cebola",
                                   adicionais=[("Bacon", 500)])
        assert b"2x" in result
        assert b"X-BURGUER" in result
        assert b"Bacon" in result
        assert b"SEM CEBOLA" in result

    def test_comanda_item_cancelado(self):
        result = lay.comanda_item("1", "Item", cancelado=True)
        assert "CANCELADO".encode("cp860") in result

    def test_comanda_rodape_tem_corte(self):
        result = lay.comanda_rodape()
        assert result.endswith(lay.corte_parcial() + lay.alimentacao(2))


class TestFilaImpressao:
    def test_enfileirar_e_ler(self, conn):
        jid = fila.enfileirar(conn, "cozinha", b"\x1b@teste")
        jobs = fila.proximos_pendentes(conn, "cozinha")
        assert len(jobs) == 1
        assert jobs[0].id == jid
        assert jobs[0].conteudo_escpos == b"\x1b@teste"
        assert jobs[0].status == "pendente"

    def test_destino_invalido(self, conn):
        with pytest.raises(ValueError):
            fila.enfileirar(conn, "invalid", b"data")

    def test_fifo_por_destino(self, conn):
        fila.enfileirar(conn, "cozinha", b"job1")
        fila.enfileirar(conn, "cozinha", b"job2")
        fila.enfileirar(conn, "caixa", b"job3")
        jobs = fila.proximos_pendentes(conn, "cozinha")
        assert [j.conteudo_escpos for j in jobs] == [b"job1", b"job2"]

    def test_marcar_impresso(self, conn):
        jid = fila.enfileirar(conn, "caixa", b"data")
        fila.marcar_impresso(conn, jid)
        assert fila.proximos_pendentes(conn, "caixa") == []
        assert fila.contar_pendentes(conn) == 0

    def test_registrar_erro_incrementa_tentativas(self, conn):
        jid = fila.enfileirar(conn, "cozinha", b"data")
        fila.registrar_erro(conn, jid, "timeout")
        fila.registrar_erro(conn, jid, "recusado")
        jobs = fila.proximos_pendentes(conn, "cozinha")
        assert len(jobs) == 1  # erro ainda aparece como reprocessável
        assert jobs[0].tentativas == 2
        assert jobs[0].ultimo_erro == "recusado"
        assert jobs[0].status == "erro"

    def test_reenfileirar(self, conn):
        jid = fila.enfileirar(conn, "cozinha", b"data")
        fila.registrar_erro(conn, jid, "erro")
        fila.reenfileirar(conn, jid)
        jobs = fila.proximos_pendentes(conn, "cozinha")
        assert jobs[0].status == "pendente"
        assert jobs[0].tentativas == 0
        assert jobs[0].ultimo_erro is None

    def test_contar_pendentes_por_destino(self, conn):
        fila.enfileirar(conn, "cozinha", b"a")
        fila.enfileirar(conn, "cozinha", b"b")
        fila.enfileirar(conn, "caixa", b"c")
        assert fila.contar_pendentes(conn) == 3
        assert fila.contar_pendentes(conn, "cozinha") == 2
        assert fila.contar_pendentes(conn, "caixa") == 1

    def test_listar_erros(self, conn):
        jid = fila.enfileirar(conn, "cozinha", b"data")
        fila.registrar_erro(conn, jid, "sem papel")
        erros = fila.listar_erros(conn)
        assert len(erros) == 1
        assert erros[0].ultimo_erro == "sem papel"


class TestTransportes:
    def test_tcp_timeout_ou_recusa(self):
        # Porta provavelmente fechada
        t = TcpTransporte("127.0.0.1", porta=1, timeout=0.5)
        with pytest.raises(ErroImpressao):
            t.enviar(b"teste")

    def test_usb_device_inexistente(self, tmp_path):
        # Usa caminho em tmp_path para não tocar em /dev
        caminho = str(tmp_path / "nao-existe-xyz")
        t = UsbTransporte(caminho)
        with pytest.raises(ErroImpressao) as exc_info:
            t.enviar(b"teste")
        assert "não encontrado" in str(exc_info.value).lower()
        # Garante que nenhum arquivo foi criado
        assert not (tmp_path / "nao-existe-xyz").exists()

    def test_usb_nao_cria_arquivo_comum(self, tmp_path):
        """UsbTransporte não deve criar arquivo comum — só device character."""
        caminho = str(tmp_path / "fake_usb")
        # Cria um arquivo comum (não device)
        with open(caminho, "w") as f:
            f.write("fake")
        t = UsbTransporte(caminho)
        with pytest.raises(ErroImpressao, match="device character"):
            t.enviar(b"teste")

    def test_transporte_por_config_tcp(self):
        from src.services.printer_service import transporte_por_config
        t = transporte_por_config("tcp", "192.168.1.50:9100")
        assert isinstance(t, TcpTransporte)
        assert t.host == "192.168.1.50"
        assert t.porta == 9100

    def test_transporte_por_config_usb(self):
        from src.services.printer_service import transporte_por_config
        t = transporte_por_config("usb", "/dev/usb/lp0")
        assert isinstance(t, UsbTransporte)
        assert t.caminho == "/dev/usb/lp0"

    def test_transporte_por_config_invalido(self):
        from src.services.printer_service import transporte_por_config
        with pytest.raises(ErroImpressao):
            transporte_por_config("wifi", "qualquer")
