"""Gate M5: UF SP/PE/PB, CSC por ambiente, certificado, DANFE/QR, cancelamento."""

from __future__ import annotations

import hashlib
import time
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.db import database
from src.db.repos import caixa as caixa_repo
from src.db.repos import config_emitente as config_repo
from src.db.repos import parametros as parametros_repo
from src.db.repos import pedidos as pedidos_repo
from src.db.repos import produtos as produtos_repo
from src.db.repos import usuarios as usuarios_repo
from src.domain import validacao_fiscal
from src.domain.contingencia import NotaCancelamentoInfo, pode_cancelar
from src.domain.pagamento import Pagamento
from src.domain.rejeicoes import enriquecer_motivo, traduzir_rejeicao
from src.services import certificate_store, danfe_layout
from src.services import escpos_layout as lay
from src.services.fiscal_uf import UFS, endpoint_autorizador, obter_uf_config
from src.services.fiscal_worker import montar_url_qr_contingencia


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    monkeypatch.setenv("KPDV_DATA_DIR", str(tmp_path))
    c = database.connect(tmp_path / "m5.db")
    database.migrate(c)
    yield c
    c.close()


# ---------- UF config (SP referência + PE/PB) ----------


def test_ufs_sp_pe_pb_configuradas():
    assert set(UFS) == {"SP", "PE", "PB"}
    assert {uf: cfg.codigo_uf for uf, cfg in UFS.items()} == {"SP": 35, "PE": 26, "PB": 25}
    for uf, cfg in UFS.items():
        assert cfg.uf == uf
        assert cfg.url_qr(1).startswith("http") and cfg.url_qr(2).startswith("http")
        assert cfg.janela_cancelamento_min == 30
        assert cfg.permite_contingencia is True
    # Limites de CPF/CNPJ do guia: PB R$ 500 (rejeição 750), PE R$ 10.000
    assert UFS["PB"].limite_cpf_centavos == 50000
    assert UFS["PE"].limite_cpf_centavos == 1000000
    # PE/PB autorizam pela SVRS nos dois ambientes
    assert endpoint_autorizador("PE", "autorizacao", 1).endswith("NFeAutorizacao4.asmx")
    assert "nfce-homologacao.svrs.rs.gov.br" in endpoint_autorizador("PB", "evento", 2)
    assert endpoint_autorizador("SP", "autorizacao", 1) == ""  # SP resolve via ACBrLib
    desconhecida = obter_uf_config("ZZ")
    assert desconhecida.janela_cancelamento_min == 30
    assert obter_uf_config("sp").uf == "SP"


def test_janela_cancelamento_por_uf():
    autorizada = datetime(2026, 12, 19, 12, 0, 0)
    info = NotaCancelamentoInfo(status="autorizada", autorizada_em=autorizada, papel="caixa")
    for uf in ("SP", "PE", "PB"):
        janela = obter_uf_config(uf).janela_cancelamento_min
        pode, _ = pode_cancelar(info, autorizada + timedelta(minutes=20), janela_min=janela)
        assert pode is True
        pode, motivo = pode_cancelar(info, autorizada + timedelta(minutes=31), janela_min=janela)
        assert pode is False and "fora da janela" in motivo
    # Parametrizada: janela maior da UF permitiria o mesmo instante
    pode, _ = pode_cancelar(info, autorizada + timedelta(minutes=45), janela_min=60)
    assert pode is True


# ---------- Rejeições ----------


def test_rejeicoes_traduzidas_para_acao():
    texto = traduzir_rejeicao("236", "Rejeicao: divergencia de vProd")
    assert "236" in texto or "divergencia" in texto.lower()
    assert "ação:" in texto and "preços" in texto
    assert enriquecer_motivo("9999", "Erro qualquer") == "Erro qualquer"
    assert enriquecer_motivo("204", "").startswith("Duplicidade")


def test_sugerir_tributacao_por_regime():
    assert validacao_fiscal.sugerir_tributacao(1) == "102"
    assert validacao_fiscal.sugerir_tributacao(2) == "102"
    assert validacao_fiscal.sugerir_tributacao(3) == "00"
    assert validacao_fiscal.validar_csosn_cst("102", 1) == "102"
    with pytest.raises(Exception):  # noqa: B017 — ValidationError de domínio
        validacao_fiscal.validar_csosn_cst("00", 1)


# ---------- CSC por ambiente ----------


def test_csc_por_ambiente_com_fallback_legado(conn):
    cfg = config_repo.obter(conn)
    cfg.csc_id = "000009"
    cfg.csc_token = "keyring:csc_token"  # marcador legado (sem keyring -> None)
    config_repo.salvar(conn, cfg)
    parametros_repo.definir(conn, "csc_id_homolog", "000002")
    parametros_repo.definir(conn, "csc_token_homolog", "file:csc_token")

    csc_id, _token = certificate_store.resolver_csc(conn, 2)
    assert csc_id == "000002"  # homologação da tabela de parâmetros vence
    csc_id_prod, _ = certificate_store.resolver_csc(conn, 1)
    assert csc_id_prod == "000009"  # produção cai para a coluna legada


# ---------- Certificado ----------


def test_importar_certificado_a1(conn, tmp_path):
    import shutil
    import subprocess

    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("openssl não disponível")
    # .pfx falso é rejeitado na validação da senha (nada é gravado)
    falso = tmp_path / "falso.pfx"
    falso.write_bytes(b"fake-pfx")
    with pytest.raises(Exception, match="inválida|corrompido"):
        certificate_store.importar_certificado_a1(conn, falso, "senha-teste")

    # .pfx real gerado para o teste: importa, copia 0600 e guarda marcador
    cert = tmp_path / "cert-teste.pem"
    chave = tmp_path / "chave-teste.pem"
    subprocess.run(
        [
            openssl,
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-keyout",
            str(chave),
            "-out",
            str(cert),
            "-days",
            "365",
            "-subj",
            "/CN=Teste/CNPJ=12345678000190",
        ],
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
    )
    origem = tmp_path / "cert-teste.pfx"
    subprocess.run(
        [
            openssl,
            "pkcs12",
            "-export",
            "-out",
            str(origem),
            "-inkey",
            str(chave),
            "-in",
            str(cert),
            "-passout",
            "pass:senha-teste",
        ],
        capture_output=True,
        check=True,
        stdin=subprocess.DEVNULL,
    )
    destino = certificate_store.importar_certificado_a1(conn, origem, "senha-teste")
    assert destino.exists() and destino.name == "cert-teste.pfx"
    assert (destino.stat().st_mode & 0o777) == 0o600
    cfg = config_repo.obter(conn)
    assert cfg.caminho_certificado_a1 == str(destino)
    assert cfg.senha_certificado_a1  # marcador keyring:/file:, nunca a senha crua
    assert "senha-teste" not in (cfg.senha_certificado_a1 or "")


def test_analisar_certificado_ilegivel_nao_levanta(tmp_path):
    info = certificate_store.analisar_certificado(tmp_path / "nao-existe.pfx")
    assert info == {"vencimento": None, "cnpj": None, "alias": None}


# ---------- DANFE / QR contingência ----------

_CHAVE = "35261212345678000190650010000001231000012345"


def _danfe(ambiente=1, contingencia=False, url_qr=None):
    return danfe_layout.danfe_nfce(
        emitente={"razao_social": "Loja Teste", "cnpj": "12345678000190", "ie": "123"},
        nota={"numero": 123, "serie": 1, "ambiente": ambiente, "emitida_em": "19/12/2026 12:00"},
        itens=[
            {
                "codigo": "1",
                "descricao": "Pizza",
                "qtd": "1",
                "unidade": "UN",
                "valor_unit": "39.90",
                "valor_total": "39.90",
            }
        ],
        pagamentos=[{"forma": "dinheiro", "valor": "39.90", "troco": "0.00"}],
        totais={"vProd": "39.90", "vDesc": "0.00", "vOutro": "0.00", "vNF": "39.90"},
        chave_acesso=_CHAVE,
        protocolo="135260000000001",
        url_qrcode=url_qr,
        contingencia=contingencia,
    )


def test_danfe_homologacao_e_barcode():
    txt = _danfe(ambiente=2).decode("cp860")
    assert "EMITIDO EM AMBIENTE DE HOMOLOGAÇÃO" in txt
    assert "SEM VALOR FISCAL" in txt
    b = _danfe(ambiente=1)
    assert "SEM VALOR FISCAL" not in b.decode("cp860")
    assert b"\x1dkI" in b  # GS k 73 (Code128) com a chave


def test_danfe_contingencia_frase():
    txt = _danfe(contingencia=True).decode("cp860")
    assert "EMITIDA EM CONTINGÊNCIA" in txt
    assert "PENDENTE DE TRANSMISSÃO" in txt


_XML_ASSINADO = (
    '<NFe xmlns="http://www.portalfiscal.inf.br/nfe">'
    '<infNFe Id="NFe35261212345678000190650010000001231000012345" versao="4.00">'
    "<ide><tpAmb>2</tpAmb><dhEmi>2026-12-19T12:00:00-03:00</dhEmi></ide>"
    "</infNFe>"
    "<Signature><SignedInfo><Reference><Transforms><Transform>"
    "<DigestValue>abcDEF123+/=</DigestValue>"
    "</Transform></Transforms></Reference></SignedInfo></Signature>"
    "</NFe>"
)


@pytest.mark.parametrize("uf", ["SP", "PE", "PB"])
def test_qr_contingencia_por_uf(uf):
    payload = {"ambiente": 2, "totais": {"vNF": "39.90"}}
    url = montar_url_qr_contingencia(_XML_ASSINADO, payload, "000002", "token-secreto", obter_uf_config(uf))
    esperado_hash = hashlib.sha1(f"{_CHAVE}000002token-secreto".encode(), usedforsecurity=False).hexdigest().upper()
    # Formato pipe NT 2025.001: ?p=chave|2|tpAmb|idCSC|hash|dhEmi|vNF|vICMS|digVal
    esperado = (
        f"{obter_uf_config(uf).url_qr(2)}?p={_CHAVE}|2|2|000002|{esperado_hash}|20261219120000|39.90|0.00|abcDEF123+/"
    )
    assert url == esperado


def test_pagamento_card_grupo_e_pix_estatico():
    from src.domain.fiscal_payload import montar_payload
    from src.domain.totais import ItemCalc

    emitente = {
        "razao_social": "Loja",
        "cnpj": "12345678000190",
        "ie": "1",
        "crt": 1,
        "uf": "PE",
        "codigo_municipio": "2611606",
    }
    produto = {
        "nome": "Pizza",
        "codigo": "1",
        "ean": "SEM GTIN",
        "ncm": "21069090",
        "cfop": "5102",
        "unidade": "UN",
        "csosn_ou_cst": "102",
    }
    payload = montar_payload(
        emitente=emitente,
        numero=1,
        serie=1,
        ambiente=2,
        itens_calc=[ItemCalc(qtd=Decimal(1), preco_unit=3990)],
        produtos=[produto],
        pagamentos=[
            Pagamento(
                "credito", 3990, bandeira="Visa", autorizacao="AUTH9", parcelas=2, instituicao_cnpj="12.345.678/0001-90"
            )
        ],
    )
    d = payload.to_dict()
    assert d["pagamentos"][0]["tpIntegra"] == 1
    assert d["pagamentos"][0]["card"] == {
        "CNPJ": "12345678000190",
        "tBand": "01",
        "cAut": "AUTH9",
    }

    payload_pix = montar_payload(
        emitente=emitente,
        numero=2,
        serie=1,
        ambiente=2,
        itens_calc=[ItemCalc(qtd=Decimal(1), preco_unit=3990)],
        produtos=[produto],
        pagamentos=[Pagamento("pix_estatico", 3990)],
    )
    d2 = payload_pix.to_dict()
    assert d2["pagamentos"][0]["tPag"] == "20"
    assert d2["pagamentos"][0]["tpIntegra"] == 2
    assert "card" not in d2["pagamentos"][0]


def test_danfe_pdf_geracao(tmp_path):
    pytest.importorskip("PySide6.QtGui", reason="requer Qt real")
    from src.services.danfe_pdf import gerar_danfe55_pdf

    destino = tmp_path / "danfe.pdf"
    gerar_danfe55_pdf(
        destino,
        emitente={"razao_social": "Loja", "cnpj": "12345678000190", "ie": "1"},
        cliente={"nome": "Cliente", "cpf_cnpj": "12345678000190"},
        nota={
            "numero": 1,
            "serie": 1,
            "ambiente": 2,
            "emitida_em": "19/12/2026",
            "protocolo": "135260000000001",
            "chave_acesso": _CHAVE,
        },
        itens=[{"codigo": "1", "descricao": "Pizza", "qtd": "1", "valor_unit": "39.90", "valor_total": "39.90"}],
        pagamentos=[{"forma": "dinheiro", "valor": "39.90"}],
        totais={"vProd": "39.90", "vDesc": "0.00", "vOutro": "0.00", "vNF": "39.90"},
    )
    conteudo = destino.read_bytes()
    assert conteudo.startswith(b"%PDF") and len(conteudo) > 1000


def test_codigo_barras_code128():
    b = lay.codigo_barras(_CHAVE)
    assert b.startswith(b"\x1dh\x3c\x1dkI")  # GS h 60 + GS k 73
    assert b.endswith(_CHAVE.encode())


# ---------- Fechamento sem espera de rede (P-4/M5): < 3 s local ----------


def test_fechamento_local_sem_esperar_rede(conn):
    uid = usuarios_repo.criar(conn, "Caixa", "caixa1", "senha-caixa", "caixa")
    turno = caixa_repo.abrir_turno(conn, uid, 0)
    cat = produtos_repo.criar_categoria(conn, "Pizzas", 1, "cozinha")
    pid_prod = produtos_repo.criar_produto(conn, cat, "Pizza M5", 3990, "21069090", "102", codigo_interno="M5-1")
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno)
    pedidos_repo.adicionar_item(conn, pid, pid_prod, Decimal(1), 3990)
    pedidos_repo.recalcular(conn, pid)

    inicio = time.perf_counter()
    pedidos_repo.fechar_pedido(conn, pid, [Pagamento("dinheiro", 3990)])
    duracao = time.perf_counter() - inicio
    assert duracao < 3.0
    row = conn.execute("SELECT fiscal_pending FROM pedidos WHERE id = ?", (pid,)).fetchone()
    assert row["fiscal_pending"] == 1  # M5 consome a pendência fiscal


# ---------- Rascunho fiscal na transação do fechamento (§11.4) ----------


def _pedido_simples(conn):
    from src.db.repos import notas as notas_repo  # noqa: F401 — uso indireto abaixo

    uid = usuarios_repo.criar(conn, "Caixa", "caixa2", "senha-caixa", "caixa")
    turno = caixa_repo.abrir_turno(conn, uid, 0)
    cat = produtos_repo.criar_categoria(conn, "Pizzas", 1, "cozinha")
    prod = produtos_repo.criar_produto(conn, cat, "Pizza §11", 3990, "21069090", "102", codigo_interno="M5-11")
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno)
    pedidos_repo.adicionar_item(conn, pid, prod, Decimal(1), 3990)
    pedidos_repo.recalcular(conn, pid)
    return uid, pid


def test_fechamento_cria_rascunho_fiscal_na_transacao(conn):
    from src.db.repos import notas as notas_repo

    _uid, pid = _pedido_simples(conn)
    pedidos_repo.fechar_pedido(conn, pid, [Pagamento("dinheiro", 3990)], criar_documento_fiscal=True)
    pendente = notas_repo.obter_pendente_do_pedido(conn, pid, 65)
    assert pendente is not None and pendente.numero == 1
    cfg = config_repo.obter(conn)
    assert cfg.proximo_numero_nfce == 2  # número reservado uma única vez


def test_fechamento_sem_flag_nao_cria_rascunho(conn):
    from src.db.repos import notas as notas_repo

    _uid, pid = _pedido_simples(conn)
    pedidos_repo.fechar_pedido(conn, pid, [Pagamento("dinheiro", 3990)])
    assert notas_repo.obter_pendente_do_pedido(conn, pid, 65) is None


def test_worker_reaproveita_rascunho_do_fechamento(conn, tmp_path):
    from src.db.repos import notas as notas_repo
    from src.services.fiscal_worker import EmitirNfceWorker

    _uid, pid = _pedido_simples(conn)
    pedidos_repo.fechar_pedido(conn, pid, [Pagamento("dinheiro", 3990)], criar_documento_fiscal=True)
    pendente = notas_repo.obter_pendente_do_pedido(conn, pid, 65)
    worker = EmitirNfceWorker(str(tmp_path / "m5.db"), pid, motor=object())
    _cfg, _pedido, serie, numero = worker._preparar(conn)  # método interno sob teste
    assert (serie, numero) == (pendente.serie, pendente.numero)
    assert worker._nota_id == pendente.id
    assert config_repo.obter(conn).proximo_numero_nfce == 2  # não reservou de novo


# ---------- QR online v2/v3 ----------


def test_qr_online_v2_e_v3():
    from src.services.fiscal_worker import montar_url_qr_online

    cfg = obter_uf_config("PB")
    hash_esperado = hashlib.sha1(f"{_CHAVE}000002token".encode(), usedforsecurity=False).hexdigest().upper()
    assert montar_url_qr_online(_CHAVE, 1, "000002", "token", cfg) == (
        f"{cfg.url_qr(1)}?p={_CHAVE}|2|1|000002|{hash_esperado}"
    )
    assert montar_url_qr_online(_CHAVE, 1, "000002", "token", cfg, versao3=True) == (f"{cfg.url_qr(1)}?p={_CHAVE}|3|1")


# ---------- KDS: listagem e transições ----------


def test_kds_lista_e_transicoes(conn):
    from src.db import seed

    seed.seed_cardapio_demo(conn)
    uid = usuarios_repo.criar(conn, "Garçom", "garcom2", "senha-garcom", "garcom")
    turno = caixa_repo.abrir_turno(conn, uid, 0)
    pid = pedidos_repo.abrir_pedido(conn, "balcao", turno)
    burger = next(p for p in produtos_repo.listar_produtos(conn) if p.nome == "X-Burguer")
    item_id = pedidos_repo.adicionar_item(conn, pid, burger.id, Decimal(1), burger.preco_centavos)
    pedidos_repo.marcar_itens_impressos(conn, [item_id], kot_id=None, estacao="cozinha")
    pedidos_repo.sincronizar_estado_envio(conn, pid)

    itens = pedidos_repo.listar_itens_kds(conn, "cozinha")
    assert [i["itemId"] for i in itens] == [item_id] and itens[0]["pronto"] is False
    assert pedidos_repo.listar_itens_kds(conn, "bar") == []

    pedidos_repo.marcar_item_pronto(conn, item_id, uid)
    assert pedidos_repo.listar_itens_kds(conn)[0]["pronto"] is True
    pedidos_repo.marcar_item_servido(conn, item_id, uid)
    assert pedidos_repo.listar_itens_kds(conn) == []


# ---------- PIN pessoal: sem fallback do usuário compartilhado ----------


def test_login_pin_sem_usuario_compartilhado(conn):
    # loginPin usa só autenticar_pin: senha do usuário legado "pin" não autentica
    usuarios_repo.criar(conn, "Compartilhado", "pin", "1234", "garcom")
    uid = usuarios_repo.criar(conn, "Maria", "maria", "senha-maria", "caixa")
    usuarios_repo.definir_pin(conn, uid, "9999")

    assert usuarios_repo.autenticar_pin(conn, "1234") is None
    maria = usuarios_repo.autenticar_pin(conn, "9999")
    assert maria is not None and maria.login == "maria"
