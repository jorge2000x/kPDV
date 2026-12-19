# Empacotamento — spike S-3 (Kirigami via PyInstaller)

Receita do build do executável. Decisão e plano B: `docs/decisoes/0002-empacotamento-e-migracoes.md`.

## Build local

```bash
pip install pyinstaller PySide6-Essentials keyring   # no CI; em dev local use o Qt da distro
python packaging/build.py
./dist/kpdv/kpdv        # Linux
```

O script roda o PyInstaller (`--onedir`, `--collect-all PySide6`), inclui
`src/qml/` e `src/db/migrations/` como datas (mesmo layout do repo dentro do
bundle) e copia, se existirem no sistema, os módulos QML
`org.kde.kirigami`/`kirigamiaddons` de `/usr/lib/qt6/qml` (ou `$QT_QML_IMPORT_PATH`)
para `_internal/qml/` do bundle. No CI, cada tag `v*` publica o artefato
`kpdv-linux`/`kpdv-windows` (job `build`).

## Critério de aceite do spike (máquina limpa, sem Qt/KDE)

- [ ] Instalar o artefato da tag em máquina/VM limpa (Linux e Windows)
- [ ] App abre com Kirigami renderizado (sem "module org.kde.kirigami is not installed")
- [ ] Navegação entre páginas funciona; login entra; fechar pedido abre venda
- [ ] Banco criado em `KPDV_DATA_DIR` customizado continua respeitado no bundle

Enquanto o Windows não passar, vale o plano B do ADR 0002 (Qt Quick Controls 2
com tema estilo Kirigami) — o job Windows do CI é não-bloqueante de propósito.

## Impressão real (S-4) — checklist de hardware

O software está pronto (transportes TCP/USB/Serial em
`src/services/printer_service.py`, fila assíncrona, página de teste com texto,
QR, pulso de gaveta e corte). Falta o aceite físico, que exige a impressora:

- [ ] Térmica USB (`/dev/usb/lp0`, grupo `lp`): Configurações → testar impressão → texto/QR/corte/gaveta
- [ ] Térmica de rede (`host:9100`): idem
- [ ] Impressora desligada/sem papel: job volta para a fila com backoff e o contador de pendentes sobe (não perde o job)
