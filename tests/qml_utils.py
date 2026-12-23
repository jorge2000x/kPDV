"""Filtros compartilhados pelos testes QML (test_qml_paginas e qt/test_smoke_qml)."""

# Ruído conhecido do próprio Kirigami/Qt ou do ambiente de CI; não é bug do app.
RUIDO_ESPERADO = (
    "not placed in the graphics scene",  # página criada fora de uma janela
    'Binding loop detected for property "bottomMargin"',  # DrawerHandle do Kirigami
    'Icon theme "breeze-internal" not found',  # tema de ícones ausente no CI
    "No speller backends available",  # corretor ortográfico ausente no CI
    # PENDENTE: aviso ao criar CaixaPage com o contexto (workers do criar_contexto?).
    # Não reproduzido fora do CI; investigar antes de remover daqui.
    "installEventFilter(): Cannot filter events for objects in a different thread",
)
