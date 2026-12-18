# 14 — Empacotamento e instalação nos caixas

**Objetivo:** instalar o kPDV num caixa Linux limpo com um comando e atualizar sem perder dados.
**Depende de:** tudo · **Fase:** 6.

## Decisão: Flatpak × pacote nativo
| | Flatpak (runtime KDE) | `.deb` / `.rpm` / pacote da distro |
|---|---|---|
| Qt/Kirigami consistentes | ✔ vem no runtime | depende da distro (risco de versões) |
| Acesso a impressora USB/serial | exige `--device=all`/permissões e regra udev no host | direto |
| ACBrLib `.so` | empacotada no app | precisa de caminho fixo (`/opt/kpdv/libs`) |
| Keyring | via portal Secret | direto |
| Atualização | `flatpak update` | repositório próprio ou arquivo |

Recomendação inicial: **pacote nativo** para o(s) caixa(s) da própria loja (menos atrito com USB/serial); **Flatpak** se for distribuir para terceiros. Decidir após testar a impressora real no Flatpak.

## Passos
1. **Entry point:** `pyproject.toml` ganha `[project.scripts] kpdv = "src.main:main"`; `.desktop` (`packaging/kpdv.desktop`) e ícone SVG em `packaging/`.
2. **Dados em lugar certo:** código em `/usr/lib/kpdv` (ou `/opt/kpdv`), dados em `~/.local/share/pdv-restaurante` (já via `config.py`), `libs/` das ACBrLib em `/opt/kpdv/libs` com caminho resolvido por `KPDV_LIBS_DIR`.
3. **Flatpak** (`packaging/flatpak/br.kpdv.Kpdv.yml`): runtime `org.kde.Platform` + `io.qt.PySide.BaseApp`; módulos: Kirigami Addons (se não estiver no runtime), `python-escpos`, `keyring`, ACBrLib (baixada com checksum). Permissões: `--share=network`, `--socket=wayland/x11`, `--device=all` (impressora USB), `--filesystem=xdg-data/pdv-restaurante`, `--talk-name=org.freedesktop.secrets`.
4. **Pacote nativo:** script `packaging/build-deb.sh`/spec `.rpm` copiando `src/`, `libs/`, `.desktop`; dependências do sistema declaradas (`python3-pyside6`, `qml6-module-org-kde-kirigami`, `qml6-module-org-kde-kirigamiaddons-formcard`, `qml6-module-org-kde-desktop`).
5. **Regra udev** instalada junto (`/etc/udev/rules.d/99-kpdv-impressora.rules`) com assistente que detecta `idVendor/idProduct` (`lsusb`) — o pacote não deve adivinhar IDs.
6. **Primeiro boot:** autostart opcional (`~/.config/autostart/kpdv.desktop`) e modo quiosque (`KPDV_KIOSK=1`).
7. **Atualização:** migrações rodam sozinhas no start (com backup pré-migração, plano 02). Versão exibida em "Sobre" e gravada em log.
8. **CI de release:** workflow `.github/workflows/release.yml` — em tag `v*`, roda testes e gera artefatos (`.deb`/Flatpak bundle).

## Critérios de aceite
- Máquina virgem (VM) → instalação → assistente de primeiro uso → venda em homologação com NFC-e e impressão.
- Atualização de versão preserva banco, XMLs e configurações.
- Desinstalar não apaga `~/.local/share/pdv-restaurante` (dados fiscais).

## Riscos
- Impressora USB dentro do sandbox do Flatpak: testar cedo.
- Licença das ACBrLib (LGPL/…): conferir os termos ao redistribuir os binários e a compatibilidade com a AGPL do projeto.
