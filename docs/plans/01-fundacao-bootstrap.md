# 01 — Fundação e bootstrap

**Objetivo:** app abre uma janela Kirigami com estilo KDE, banco migrado e diretórios XDG criados.
**Depende de:** nada · **Fase:** 1 · **Estado:** estrutura criada (`main.py`, `config.py`, `scripts/check_env.py`, `Main.qml`).

## Arquivos
`src/main.py`, `src/config.py`, `scripts/check_env.py`, `src/qml/Main.qml`, `pyproject.toml`.

## Passos
1. **Ambiente.** Instalar pacotes da distro (plano geral, seção 3). Criar venv com `--system-site-packages`; **não** instalar PySide6 via pip. Rodar `python scripts/check_env.py` até tudo ficar `[OK]`.
2. **Estilo.** `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` definido antes de criar a aplicação. Usar `QApplication` (QtWidgets) — o `qqc2-desktop-style` precisa dele. Se o estilo não carregar, o app cai no estilo padrão do Qt sem erro: valide visualmente (botões com aparência Breeze).
3. **Import path QML.** Em venv fora do sistema, exportar `KPDV_QML_IMPORT_PATH=/usr/lib/qt6/qml` (ou `/usr/lib64/qt6/qml`, `/usr/lib/x86_64-linux-gnu/qt6/qml`). `main.py` já repassa ao `engine.addImportPath`.
4. **Registro de tipos.** Cada módulo com `@QmlElement` define `QML_IMPORT_NAME = "KPdv"` e `QML_IMPORT_MAJOR_VERSION = 1` **no próprio módulo**. `src/models/__init__.py` e `src/controllers/__init__.py` importam os módulos; `main.py` importa os pacotes antes de carregar o QML. No QML: `import KPdv`.
5. **Injeção de dependências.** Hoje `main.py` abre a conexão e a fecha ao sair. Ao implementar os controllers (planos 05/06/12), criar `src/app_context.py` com um `dataclass AppContext(db_path, conn_factory)` e passá-lo aos controllers via `engine.setInitialProperties` ou singleton QML (`@QmlSingleton`). Cada thread usa `conn_factory()` — nunca compartilhe a conexão da UI com workers.
6. **Ciclo de vida.** Conectar `app.aboutToQuit` para: parar o `QThreadPool` (`waitForDone`), fechar conexões, fazer `PRAGMA wal_checkpoint(TRUNCATE)`.
7. **Janela do caixa.** Em produção, iniciar maximizada/fullscreen (`visibility: Window.Maximized`) com flag `KPDV_KIOSK=1`; em dev, janela normal.

## Critérios de aceite
- `python -m src.main` abre a janela, navega entre as 6 páginas pelo drawer e fecha sem erro no terminal.
- Primeira execução cria `~/.local/share/pdv-restaurante/` com permissão `0700` e `pdv.db` com `0600`.
- `check_env.py` retorna 0 numa máquina preparada.

## Testes
- Automático: `tests/test_db.py` (migração). Smoke manual da UI (Qt não roda no CI).
- Opcional: `QT_QPA_PLATFORM=offscreen python -m src.main` + timer de saída, para smoke no CI futuramente.

## Riscos
- Mistura de Qt do pip com Qt do sistema → `qml module not found` ou crash. Mitigação: regra de ouro acima e `check_env.py` mostrando as versões.
- Wayland/X11: testar o `F-keys` e foco do teclado nos dois.
