# kPDV

PDV (frente de caixa) para restaurante, **100% local**, feito para **Linux**, com emissão de **NFC-e (modelo 65)** e impressão térmica **ESC/POS**.

**Stack:** Python 3.11+ · PySide6 / Qt 6 (QML) · Kirigami + Kirigami Addons · SQLite (WAL) · ACBrLib ou PyNFe · python-escpos / ACBrLibPosPrinter.

> Status: estrutura inicial. O banco, a aritmética monetária e os testes já funcionam; telas, fiscal e impressão seguem os sub-planos em [`docs/plans/`](docs/plans/00-indice.md).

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

Testes (não precisam de Qt): `pytest`

Os dados ficam em `~/.local/share/pdv-restaurante/` (mude com `KPDV_DATA_DIR`).

## Estrutura

```text
kPDV/
├── docs/
│   ├── PLANO_GERAL.md          # plano técnico original
│   └── plans/                  # sub-planos de implementação (comece pelo 00-indice.md)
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
