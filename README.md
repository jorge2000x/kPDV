# kPDV

PDV (frente de caixa) para restaurante, **100% local**, feito para **Linux**, com emissão de **NFC-e (modelo 65)** e impressão térmica **ESC/POS**.

**Stack:** Python 3.11+ · PySide6 / Qt 6 (QML) · Kirigami + Kirigami Addons · SQLite (WAL) · ACBrLib ou PyNFe · python-escpos / ACBrLibPosPrinter.

> Status: M0 (fundações) completo — banco/migrações, domínio, controllers, QML Kirigami, fiscal e impressão implementados; detalhes e pendências nos sub-planos em [`docs/plans/`](docs/plans/00-indice.md) e em [`docs/decisoes/`](docs/decisoes/).

## Rodando

```bash
# 1. Dependências do sistema (exemplo Arch; outras distros: ver docs/PLANO_GERAL.md, seção 3)
sudo pacman -S pyside6 kirigami kirigami-addons qqc2-desktop-style sqlite

# 2. venv que enxerga o PySide6/Qt do sistema (não instale PySide6 via pip)
python -m venv --system-site-packages .venv && source .venv/bin/activate
pip install -e ".[dev]"

# 3. Diagnóstico e execução (na raiz do repositório)
python scripts/check_env.py
python -m src.main
```

Testes (não precisam de Qt):

```bash
pytest                                          # suíte (domínio, db, fiscais)
ruff check src/ tests/                          # lint (idem CI)
mypy src/domain/ src/db/ src/services/          # tipos (idem CI)
pre-commit install                              # opcional: hooks ruff+mypy locais
python packaging/build.py                       # bundle PyInstaller (ver packaging/README.md)
git tag v0.1.0 && git push origin v0.1.0        # CI publica o artefato em cada tag
```

Os dados ficam em `~/.local/share/pdv-restaurante/` (mude com a variável
`KPDV_DATA_DIR` ou com `[geral] data_dir` no `config.toml` versionado na raiz).

## Estrutura

```text
kPDV/
├── docs/
│   ├── PLANO_GERAL.md          # plano técnico original
│   └── plans/                  # sub-planos de implementação (comece pelo 00-indice.md)
├── packaging/                  # build PyInstaller + receita do spike (ver packaging/README.md)
├── libs/                       # binários ACBrLib .so (não versionados)
├── scripts/check_env.py        # diagnóstico do ambiente
├── src/
│   ├── main.py                 # bootstrap Qt 6 + estilo KDE + SQLite + QML
│   ├── config.py               # diretórios XDG
│   ├── db/                     # database.py (WAL, migrações, backup), migrations/, repos/
│   ├── domain/                 # regras puras sem Qt (dinheiro, totais, pagamento, fiscal)
│   ├── models/                 # QAbstractListModel (mesas, produtos, carrinho)
│   ├── controllers/            # @QmlElement (pdv, caixa, config)
│   ├── services/               # fiscal, impressão, backup
│   └── qml/                    # Main + 6 páginas Kirigami
└── tests/
```

## Licença

AGPL-3.0 — veja [LICENSE](LICENSE).
