"""Teste de contrato QML ↔ Python (fase 3, passo 3).

Lê os context properties de app_context.py, extrai slots, properties e sinais
de cada classe Python, e falha se algum .qml chamar um membro inexistente.

Este teste roda sem Qt (job unit do CI).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent
SRC_DIR = REPO_ROOT / "src"
QML_DIR = SRC_DIR / "qml"

# Mapeia nome do context property → caminho do arquivo Python da classe
PROPERTY_TO_CLASS = {
    "authController": "src/controllers/auth_controller.py",
    "supervisorAuth": "src/controllers/supervisor_auth.py",
    "screenLock": "src/controllers/screen_lock.py",
    "cadastrosController": "src/controllers/cadastros_controller.py",
    "usuariosController": "src/controllers/usuarios_controller.py",
    "notasController": "src/controllers/notas_controller.py",
    "pdvController": "src/controllers/pdv_controller.py",
    "caixaController": "src/controllers/caixa_controller.py",
    "configController": "src/controllers/config_controller.py",
    "calculosController": "src/controllers/calculos_controller.py",
    "clientController": "src/controllers/client_controller.py",
    "estoqueController": "src/controllers/estoque_controller.py",
    "produtosModel": "src/models/produtos_model.py",
    "mesasModel": "src/models/mesas_model.py",
    "carrinhoModel": "src/models/carrinho_model.py",
    "notasModel": "src/models/notas_model.py",
    "auditoriaModel": "src/models/auditoria_model.py",
}


def extrair_membros_qt(filepath: Path) -> dict:
    """Extrai slots, properties e sinais de uma classe Python via AST."""
    with open(filepath) as f:
        source = f.read()
    tree = ast.parse(source)

    slots: set[str] = set()
    properties: set[str] = set()
    signals: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef):
            for item in node.body:
                if isinstance(item, ast.FunctionDef):
                    # Verifica decorators @Slot e @Property
                    for deco in item.decorator_list:
                        if isinstance(deco, ast.Call):
                            func = deco.func
                            if isinstance(func, ast.Name):
                                if func.id == "Slot":
                                    slots.add(item.name)
                                elif func.id == "Property":
                                    properties.add(item.name)
                        elif isinstance(deco, ast.Attribute):
                            if deco.attr == "Slot":
                                slots.add(item.name)
                            elif deco.attr == "Property":
                                properties.add(item.name)
                elif isinstance(item, ast.Assign):
                    # Signal = Signal()
                    for target in item.targets:
                        if isinstance(target, ast.Name) and isinstance(item.value, ast.Call):
                            func = item.value.func
                            if (isinstance(func, ast.Name) and func.id == "Signal") or (
                                isinstance(func, ast.Attribute) and func.attr == "Signal"
                            ):
                                signals.add(target.id)

    return {"slots": slots, "properties": properties, "signals": signals}


def extrair_chamadas_qml(qml_file: Path) -> list[tuple[str, str, str]]:
    """Extrai chamadas no QML no formato (arquivo, property, membro)."""
    with open(qml_file) as f:
        content = f.read()

    chamadas = []
    # Padrão: propertyName.membroName ou propertyName.membroName()
    for prop in PROPERTY_TO_CLASS:
        # Chamadas de slot: prop.slotName(...)
        for m in re.finditer(rf"\b{prop}\.([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", content):
            chamadas.append((qml_file.name, prop, m.group(1)))
        # Acessos de property: prop.propertyName (sem parênteses)
        for m in re.finditer(rf"\b{prop}\.([a-zA-Z_][a-zA-Z0-9_]*)\b(?!\s*\()", content):
            membro = m.group(1)
            # Filtra palavras reservadas do QML
            if membro not in ("toString", "toLocaleString", "valueOf"):
                chamadas.append((qml_file.name, prop, membro))
    return chamadas


@pytest.fixture(scope="module")
def membros_por_property():
    """Extrai membros de todas as classes uma vez por módulo.

    Controllers herdam de BaseViewModel (busy/fieldError): os membros da
    classe base são mesclados para o contrato refletir a herança real.
    """
    resultado = {}
    base_path = SRC_DIR / "ui" / "viewmodels" / "base.py"
    membros_base = extrair_membros_qt(base_path) if base_path.exists() else None
    for prop, rel_path in PROPERTY_TO_CLASS.items():
        filepath = REPO_ROOT / rel_path
        if filepath.exists():
            membros = extrair_membros_qt(filepath)
            if membros_base and "(BaseViewModel)" in filepath.read_text(encoding="utf-8"):
                for chave in membros:
                    membros[chave] |= membros_base[chave]
            resultado[prop] = membros
    return resultado


@pytest.fixture(scope="module")
def chamadas_qml():
    """Extrai todas as chamadas QML uma vez por módulo."""
    todas = []
    for qml_file in QML_DIR.rglob("*.qml"):
        todas.extend(extrair_chamadas_qml(qml_file))
    return todas


class TestContratoQmlPython:
    def test_todas_propriedades_tem_classe(self):
        """Todas as context properties mapeiam para um arquivo existente."""
        for rel_path in PROPERTY_TO_CLASS.values():
            filepath = REPO_ROOT / rel_path
            assert filepath.exists(), f"Arquivo não encontrado: {rel_path}"

    def test_slots_chamados_existem(self, membros_por_property, chamadas_qml):
        """Toda chamada de slot no QML existe na classe Python."""
        erros = []
        for arquivo, prop, membro in chamadas_qml:
            if prop not in membros_por_property:
                continue
            membros = membros_por_property[prop]
            if (
                membro not in membros["slots"]
                and membro not in membros["properties"]
                and membro not in membros["signals"]
            ):
                herdados = {
                    "objectName",
                    "deleteLater",
                    "tr",
                    "rowCount",
                    "data",
                    "roleNames",
                    "index",
                    "parent",
                    "setData",
                    "flags",
                    "columnCount",
                    "hasChildren",
                    "itemData",
                    "match",
                    "sibling",
                    "canFetchMore",
                    "fetchMore",
                    "insertRows",
                    "removeRows",
                    "moveRows",
                    "sort",
                    "setRowCount",
                    "beginInsertRows",
                    "endInsertRows",
                    "beginRemoveRows",
                    "endRemoveRows",
                    "beginResetModel",
                    "endResetModel",
                    "dataChanged",
                    "rowsInserted",
                    "rowsRemoved",
                    "modelReset",
                    "layoutChanged",
                }
                if membro not in herdados:
                    erros.append(f"{arquivo}: {prop}.{membro}() não existe na classe")
        assert not erros, "Slots inexistentes:\n" + "\n".join(erros)

    def test_properties_chamadas_existem(self, membros_por_property, chamadas_qml):
        """Toda acesso de property no QML existe na classe Python."""
        erros = []
        for arquivo, prop, membro in chamadas_qml:
            if prop not in membros_por_property:
                continue
            membros = membros_por_property[prop]
            if (
                membro not in membros["properties"]
                and membro not in membros["slots"]
                and membro not in membros["signals"]
            ):
                herdados = {"objectName", "toString"}
                if membro not in herdados:
                    erros.append(f"{arquivo}: {prop}.{membro} não existe na classe")
        assert not erros, "Properties inexistentes:\n" + "\n".join(erros)

    def test_context_properties_definidos(self):
        """Verifica que app_context.py define todas as properties esperadas."""
        with open(REPO_ROOT / "src/app_context.py") as f:
            content = f.read()
        for prop in PROPERTY_TO_CLASS:
            assert f'"{prop}"' in content, f"Context property '{prop}' não definido em app_context.py"
