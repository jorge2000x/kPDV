"""Testes dos domains de contingência (plano 09) e IBS/CBS (plano 10)."""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from src.domain import contingencia as cont
from src.domain import ibs_cbs
from src.domain.erros import ValidationError

NOW = datetime(2026, 12, 18, 14, 0, 0)


class TestValidacaoJustificativa:
    def test_valida(self):
        assert cont.validar_justificativa("Cliente desistiu da compra") == "Cliente desistiu da compra"

    def test_muito_curta(self):
        with pytest.raises(ValidationError):
            cont.validar_justificativa("curta")

    def test_muito_longa(self):
        with pytest.raises(ValidationError):
            cont.validar_justificativa("x" * 300)

    def test_strip(self):
        assert cont.validar_justificativa("  texto válido aqui  ") == "texto válido aqui"


class TestPodeCancelar:
    def test_pode_cancelar_dentro_da_janela(self):
        nota = cont.NotaCancelamentoInfo(
            status="autorizada",
            autorizada_em=NOW - timedelta(minutes=10),
            papel="caixa",
        )
        pode, motivo = cont.pode_cancelar(nota, NOW, janela_min=30)
        assert pode is True
        assert motivo == "ok"

    def test_nao_pode_fora_da_janela(self):
        nota = cont.NotaCancelamentoInfo(
            status="autorizada",
            autorizada_em=NOW - timedelta(minutes=31),
            papel="caixa",
        )
        pode, motivo = cont.pode_cancelar(nota, NOW, janela_min=30)
        assert pode is False
        assert "fora da janela" in motivo

    def test_nao_pode_status_errado(self):
        nota = cont.NotaCancelamentoInfo(
            status="cancelada",
            autorizada_em=NOW - timedelta(minutes=5),
            papel="caixa",
        )
        pode, motivo = cont.pode_cancelar(nota, NOW)
        assert pode is False
        assert "cancelada" in motivo

    def test_nao_pode_papel_errado(self):
        nota = cont.NotaCancelamentoInfo(
            status="autorizada",
            autorizada_em=NOW - timedelta(minutes=5),
            papel="garcom",
        )
        pode, motivo = cont.pode_cancelar(nota, NOW)
        assert pode is False
        assert "admin ou caixa" in motivo

    def test_nao_pode_sem_data_autorizacao(self):
        nota = cont.NotaCancelamentoInfo(
            status="autorizada",
            autorizada_em=None,
            papel="caixa",
        )
        pode, motivo = cont.pode_cancelar(nota, NOW)
        assert pode is False
        assert "autorização" in motivo


class TestDetectarBuracos:
    def test_sem_buracos(self):
        assert cont.detectar_buracos([1, 2, 3, 4], 1, 2) == []

    def test_com_buracos(self):
        assert cont.detectar_buracos([1, 2, 5, 6], 1, 2) == [(3, 4)]

    def test_multiplos_buracos(self):
        assert cont.detectar_buracos([1, 3, 5, 7], 1, 2) == [(2, 2), (4, 4), (6, 6)]

    def test_buraco_no_inicio(self):
        assert cont.detectar_buracos([5, 6, 7], 1, 2) == []  # não detecta antes do menor

    def test_lista_vazia(self):
        assert cont.detectar_buracos([], 1, 2) == []

    def test_numeros_duplicados(self):
        assert cont.detectar_buracos([1, 1, 2, 2, 5], 1, 2) == [(3, 4)]


class TestContingencia:
    def test_entrada_contingencia_default(self):
        dados = cont.entrada_contingencia()
        assert dados["tpEmis"] == 9
        assert "dhCont" in dados
        assert len(dados["xJust"]) >= 15

    def test_entrada_contingencia_com_justificativa(self):
        dados = cont.entrada_contingencia("Internet caída no Establishing")
        assert dados["xJust"] == "Internet caída no Establishing"

    def test_prazo_contingencia_ok(self):
        emitida = NOW - timedelta(hours=1)
        assert cont.prazo_contingencia_vencendo(emitida, NOW) is None

    def test_prazo_contingencia_alerta(self):
        emitida = NOW - timedelta(hours=21)  # 3h restantes de 24
        assert cont.prazo_contingencia_vencendo(emitida, NOW) == "alerta"

    def test_prazo_contingencia_vencido(self):
        emitida = NOW - timedelta(hours=25)
        assert cont.prazo_contingencia_vencendo(emitida, NOW) == "vencido"


class TestIbsCbs:
    def test_validar_completo(self):
        item = {"nome": "Produto", "cst_ibs_cbs": "000", "c_class_trib": "000001"}
        assert ibs_cbs.validar_classificacao(item, obrigatorio=True) == []

    def test_validar_faltando_obrigatorio(self):
        item = {"nome": "Produto Sem CST"}
        erros = ibs_cbs.validar_classificacao(item, obrigatorio=True)
        assert len(erros) == 2
        assert any("cst_ibs_cbs" in e for e in erros)
        assert any("c_class_trib" in e for e in erros)
        assert "Produto Sem CST" in erros[0]

    def test_validar_nao_obrigatorio_ok(self):
        item = {"nome": "Produto"}
        assert ibs_cbs.validar_classificacao(item, obrigatorio=False) == []

    def test_validar_formato_invalido(self):
        item = {"nome": "P", "cst_ibs_cbs": "00", "c_class_trib": "123"}
        erros = ibs_cbs.validar_classificacao(item, obrigatorio=False)
        assert len(erros) == 2

    def test_montar_grupo(self):
        item = {
            "cst_ibs_cbs": "000",
            "c_class_trib": "000001",
            "aliquota_ibs": 0.1,
            "aliquota_cbs": 0.09,
            "valor_base_centavos": 10000,  # R$ 100,00
        }
        grupo = ibs_cbs.montar_grupo(item)
        assert grupo is not None
        assert grupo.cst_ibs_cbs == "000"
        assert grupo.base_calculo == Decimal("100.00")
        assert grupo.valor_ibs == Decimal("0.10")  # 100 * 0.1%
        assert grupo.valor_cbs == Decimal("0.09")  # 100 * 0.09%

    def test_montar_grupo_sem_classificacao(self):
        assert ibs_cbs.montar_grupo({"nome": "Sem class"}) is None

    def test_validar_lote(self):
        itens = [
            {"nome": "A", "cst_ibs_cbs": "000", "c_class_trib": "000001"},
            {"nome": "B"},  # incomplete
        ]
        erros = ibs_cbs.validar_lote_itens(itens, obrigatorio=True)
        assert len(erros) == 2
        assert any("B" in e for e in erros)
