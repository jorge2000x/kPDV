"""Regras do CLAUDE.md verificadas por AST (sem executar o código).

1. Dinheiro nunca em float: ``float(`` proibido em ``src/domain/`` e, em
   ``src/db/repos/``, quando o argumento tem nome de valor monetário.
2. Segredos (senha do A1, CSC, PFX) nunca em chamadas de log/print: a regra
   olha identificadores usados nos argumentos, não o texto das mensagens.
3. Parsing XML sempre com defusedxml (sem XXE): nada de ``xml.etree`` em ``src/``.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SRC = RAIZ / "src"

# Módulos onde o valor monetário é calculado/persistido
MODULOS_DOMINIO = sorted((SRC / "domain").rglob("*.py"))
MODULOS_REPOS = sorted((SRC / "db" / "repos").rglob("*.py"))
TODOS_FONTE = sorted(SRC.rglob("*.py"))

NOME_MONETARIO = re.compile(r"centavo|preco|valor|total|troco|desconto|subtotal|saldo|pago", re.I)
NOME_SEGREDO = re.compile(r"senha|password|passwd|secret|\bcsc|pfx", re.I)
METODOS_LOG = {"debug", "info", "warning", "warn", "error", "exception", "critical", "log"}


def _arvore(caminho: Path) -> ast.AST:
    return ast.parse(caminho.read_text(encoding="utf-8"), filename=str(caminho))


def _identificadores(node: ast.AST) -> set[str]:
    nomes: set[str] = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            nomes.add(sub.id)
        elif isinstance(sub, ast.Attribute):
            nomes.add(sub.attr)
        elif (
            isinstance(sub, ast.Subscript) and isinstance(sub.slice, ast.Constant) and isinstance(sub.slice.value, str)
        ):
            nomes.add(sub.slice.value)  # row["senha_pfx"]
    return nomes


def _chamadas_float(arvore: ast.AST):
    for n in ast.walk(arvore):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "float":
            yield n


# ------------------------------------------------------------ 1. dinheiro
@pytest.mark.parametrize("arq", MODULOS_DOMINIO, ids=lambda p: p.relative_to(SRC).as_posix())
def test_domain_nao_usa_float(arq):
    achados = [n.lineno for n in _chamadas_float(_arvore(arq))]
    assert not achados, f"float() no domínio (dinheiro é int/Decimal): linhas {achados}"


@pytest.mark.parametrize("arq", MODULOS_REPOS, ids=lambda p: p.relative_to(SRC).as_posix())
def test_repos_nao_convertem_valor_monetario_para_float(arq):
    achados = []
    for n in _chamadas_float(_arvore(arq)):
        if any(NOME_MONETARIO.search(nome) for nome in _identificadores(n)):
            achados.append(n.lineno)
    assert not achados, f"float() sobre valor monetário: linhas {achados}"


# ------------------------------------------------------------ 2. segredos
@pytest.mark.parametrize("arq", TODOS_FONTE, ids=lambda p: p.relative_to(SRC).as_posix())
def test_segredos_nao_vao_para_log(arq):
    achados = []
    for n in ast.walk(_arvore(arq)):
        if not isinstance(n, ast.Call):
            continue
        func = n.func
        eh_log = (isinstance(func, ast.Attribute) and func.attr in METODOS_LOG) or (
            isinstance(func, ast.Name) and func.id == "print"
        )
        if not eh_log:
            continue
        for arg in [*n.args, *(k.value for k in n.keywords)]:
            if any(NOME_SEGREDO.search(nome) for nome in _identificadores(arg)):
                achados.append(n.lineno)
    assert not achados, f"segredo possivelmente logado: linhas {achados}"


# ------------------------------------------------------------ 3. XML seguro
@pytest.mark.parametrize("arq", TODOS_FONTE, ids=lambda p: p.relative_to(SRC).as_posix())
def test_xml_sempre_com_defusedxml(arq):
    tree = _arvore(arq)
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for alias in n.names:
                assert not alias.name.startswith("xml.etree"), f"{arq.name}:{n.lineno} usa {alias.name}; use defusedxml"
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("xml.etree"):
            pytest.fail(f"{arq.name}:{n.lineno} importa de {n.module}; use defusedxml")


# ------------------------------------------------------------ casos negativos (a regra pega o que deve)
def test_regra_float_pega_valor_monetario():
    arvore = ast.parse("x = float(row['preco_centavos'])")
    assert any(NOME_MONETARIO.search(n) for c in _chamadas_float(arvore) for n in _identificadores(c))


def test_regra_float_ignora_quantidade():
    arvore = ast.parse("x = float(item.quantidade)")
    assert not any(NOME_MONETARIO.search(n) for c in _chamadas_float(arvore) for n in _identificadores(c))


def test_regra_log_pega_segredo_em_variavel():
    arvore = ast.parse("logger.debug('x %s', senha_pfx)")
    chamada = arvore.body[0].value
    assert any(NOME_SEGREDO.search(n) for n in _identificadores(chamada.args[1]))


def test_regra_log_nao_confunde_texto_da_mensagem():
    arvore = ast.parse("logger.warning('segredos ficarão em arquivo')")
    chamada = arvore.body[0].value
    assert not any(NOME_SEGREDO.search(n) for a in chamada.args for n in _identificadores(a))


def test_xxe_e_recusado_pelo_importador(tmp_path):
    from src.domain.erros import ValidationError
    from src.services import importador_nfe_compra as imp

    malicioso = tmp_path / "nfe.xml"
    malicioso.write_text(
        '<?xml version="1.0"?><!DOCTYPE n [<!ENTITY x SYSTEM "file:///etc/passwd">]><nfe>&x;</nfe>',
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        imp.parse_xml_nfe(malicioso)
