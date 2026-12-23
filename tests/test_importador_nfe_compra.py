"""Importador de XML de NF-e de compra: parse seguro, arredondamento e duplicidade."""

from __future__ import annotations

import pytest

from src.db import database
from src.domain.erros import ValidationError
from src.services import importador_nfe_compra as imp

CHAVE = "35" + "1" * 42  # 44 dígitos


def _xml(vun: str = "12.3456", chave: str = CHAVE, extra: str = "") -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe">
 <NFe><infNFe Id="NFe{chave}">
  {extra}
  <ide><nNF>123</nNF><serie>1</serie><dhEmi>2026-12-01T10:00:00-03:00</dhEmi></ide>
  <emit><CNPJ>12345678000190</CNPJ><xNome>Fornecedor Teste</xNome></emit>
  <det nItem="1"><prod><cProd>ABC</cProd><xProd>Farinha</xProd><NCM>11010000</NCM>
    <CFOP>5102</CFOP><qCom>2.0000</qCom><vUnCom>{vun}</vUnCom></prod></det>
  <total><ICMSTot><vNF>24.69</vNF></ICMSTot></total>
 </infNFe></NFe>
</nfeProc>"""


@pytest.fixture()
def conn(tmp_path):
    c = database.connect(tmp_path / "compra.db")
    database.migrate(c)
    yield c
    c.close()


def _gravar(tmp_path, conteudo: str, nome: str = "nfe.xml"):
    arq = tmp_path / nome
    arq.write_text(conteudo, encoding="utf-8")
    return arq


def test_parse_extrai_dados_e_converte_para_centavos(tmp_path):
    dados = imp.parse_xml_nfe(_gravar(tmp_path, _xml()))
    assert dados.chave_nfe == CHAVE
    assert dados.fornecedor_cnpj == "12345678000190"
    assert dados.valor_total_centavos == 2469
    assert len(dados.itens) == 1
    assert dados.itens[0].valor_unitario_centavos == 1235  # 12,3456 -> 12,35 (antes truncava em 12,34)


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [("12.3456", 1235), ("12.3449", 1234), ("0.995", 100), ("0.994", 99), ("1", 100)],
)
def test_conversao_para_centavos_arredonda_meio_para_cima(valor, esperado):
    assert imp._para_centavos(valor) == esperado


def test_xxe_e_recusado(tmp_path):
    malicioso = _gravar(
        tmp_path,
        '<?xml version="1.0"?><!DOCTYPE n [<!ENTITY x SYSTEM "file:///etc/hostname">]><n>&x;</n>',
    )
    with pytest.raises(ValidationError):
        imp.parse_xml_nfe(malicioso)


def test_xml_sem_infnfe_e_recusado(tmp_path):
    with pytest.raises(ValidationError, match="infNFe"):
        imp.parse_xml_nfe(_gravar(tmp_path, "<nfeProc/>"))


def test_chave_com_tamanho_errado_e_recusada(tmp_path):
    with pytest.raises(ValidationError, match="Chave"):
        imp.parse_xml_nfe(_gravar(tmp_path, _xml(chave="123")))


def test_importacao_grava_compra_e_bloqueia_duplicata(conn, tmp_path):
    arq = _gravar(tmp_path, _xml())
    uid = conn.execute("INSERT INTO usuarios (nome, login, senha_hash, papel) VALUES ('u','u','x','admin')").lastrowid
    compra_id = imp.importar_compra(conn, arq, usuario_id=uid)
    assert isinstance(compra_id, int)
    with pytest.raises(ValidationError, match="já importado"):
        imp.importar_compra(conn, arq, usuario_id=uid)
