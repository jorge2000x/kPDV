---
name: pyside-kirigami-qml
description: Guia completo para criar, arquitetar, estilizar e depurar aplicativos desktop e mobile em Python usando PySide6, QML (Qt Quick), KDE Kirigami (KF6), Kirigami Addons e as diretrizes completas do KDE Human Interface Guidelines (HIG). Use sempre que o usuario mencionar PySide6 com QML, Kirigami, Kirigami Addons, FormCard, ConfigurationView, KDE HIG, apps convergentes Linux/Plasma, org.kde.desktop, qqc2-desktop-style ou pedir para criar interfaces Qt Quick com estilo KDE nativo.
---

# PySide6 + QML + Kirigami + KDE HIG

Esta skill orienta a criacao de aplicativos convergentes (desktop e mobile) usando PySide6, QML sem versao (Qt 6), KDE Kirigami (KF6), Kirigami Addons e o conjunto completo do KDE Human Interface Guidelines (HIG).

## Quando usar

- Criar um novo projeto Python + PySide6 + QML usando Kirigami ou Kirigami Addons.
- Projetar telas, menus, formularios de configuracao (`FormCard`, `ConfigurationView`), dialogos, empty states ou navegacao seguindo o KDE HIG.
- Escrever rotulos, textos, titulos de janela, placeholders, tooltips, acessibilidade e escolha de icones Breeze segundo o KDE HIG.
- Integrar logica e modelos Python (`QObject`, `QAbstractListModel`, `@QmlElement`, `@Slot`) ao QML.
- Corrigir problemas de estilo nativo no KDE (`org.kde.desktop`), icones no Wayland, empacotamento (`pyproject.toml`, `MANIFEST.in`, Flatpak) ou responsividade mobile/desktop.

## Fluxo de trabalho recomendado

1. **Estruturar o projeto Python/QML**: Consulte a secao *Setup PySide6* para criar a arvore `src/` com `pyproject.toml`, `MANIFEST.in`, arquivo `.desktop` em DNS reverso (ex.: `org.example.app.desktop`) e `src/app.py`.
2. **Configurar estilo nativo e execucao**: Em `src/app.py`, registre `signal.signal(signal.SIGINT, signal.SIG_DFL)` (para permitir fechar com Ctrl+C) e defina `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` caso nao esteja definido no ambiente.
3. **Importar modulos QML com aliases (sem versao no Qt 6)**: Sempre separe os namespaces para evitar colisao de nomes entre Qt Quick Controls, Kirigami e Kirigami Addons:

```qml
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as Controls
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import org.kde.kirigamiaddons.settings as Settings
import org.kde.kirigamiaddons.components as Components
```

4. **Projetar a navegacao, conteudo e layout seguindo o KDE HIG**: Aplique o principio "Simple by default, powerful when needed", escolha entre `Kirigami.NavigationTabBar` (ate 5 destinos) ou `Kirigami.GlobalDrawer` (mais de 5), `Page` vs `OverlaySheet` vs `Dialog`, espacamentos de `Kirigami.Units`, duracoes de animacao, controles de entrada, texto/labels, hierarquia de erros e checklist de acessibilidade.
5. **Escolher e localizar icones Breeze**: Siga as regras de icones universais vs especificos, acoes destrutivas (`edit-delete`, `edit-delete-remove`, `trash-empty`), botoes icon-only, simbolicos (`-symbolic`) vs coloridos, emblems e localizacao RTL.
6. **Implementar componentes e Addons**: Escolha os componentes oficiais do Kirigami (cores/colorSets, `Heading`, `PageRow`/`pageStack`, `ScrollablePage`, `ListView`, `Cards`/`CardsLayout`/`CardsListView`, `Chip`, `GlobalDrawer`/`ContextDrawer`, `FormLayout`, `InlineMessage`, `ActionToolBar`, `ProgressBar`/`BusyIndicator`, `Dialog`/`PromptDialog`/`MenuDialog`) e dos 11 modulos do Kirigami Addons.
7. **Integrar backend Python**: Exponha classes com `@QmlElement`, `QML_IMPORT_NAME` e `QML_IMPORT_MAJOR_VERSION`, use `@Slot` para acoes e `QAbstractListModel` para listas dinamicas.
8. **Validar responsividade, acessibilidade, RTL e execucao**:
   - Teste em modo desktop padrao e mobile simulado (`QT_QUICK_CONTROLS_MOBILE=1 <comando>`).
   - Teste layout RTL (`LANGUAGE=ar_AR <comando>`).
   - Teste apenas teclado, leitor de tela (Orca), fonte 14pt, troca de esquema de cores e animacoes desativadas.
   - Execute com `pipx run --system-site-packages --spec . <executavel>` quando usar pacotes do sistema (Kirigami e PySide6 compilados contra a mesma versao do Qt).

## Regras rapidas de decisao (KDE HIG)

- **Espacamento e duracao**: Use `0` entre titulo e subtitulo, `Kirigami.Units.smallSpacing` entre itens relacionados, `Kirigami.Units.mediumSpacing` em toolbars, `Kirigami.Units.largeSpacing` entre grupos ou padding da pagina, `Kirigami.Units.gridUnit` (18px) para tamanhos fixos/minimos, e `veryShortDuration`/`shortDuration`/`longDuration`/`veryLongDuration` para animacoes.
- **Texto e tipografia**: Use `Controls.Label` (nunca `QtQuick.Text`) e `Kirigami.Heading` com `level` de 1 a 5. Em botoes icon-only, sempre defina `text` para leitores de tela e oculte com `display: Controls.AbstractButton.IconOnly` + `ToolTip`.
- **Empty states e carregamento**: Use `Kirigami.PlaceholderMessage` (com `helpfulAction`) para views vazias. Para tarefas > 1s, use `Controls.BusyIndicator` (indeterminado), `Controls.ProgressBar` (`from`, `to`, `value`, `indeterminate`) ou `Kirigami.LoadingPlaceholder`.
- **2 estados obvios**: Use `Switch` para acoes imediatas ("instant apply") e `CheckBox` quando exigir "OK"/"Aplicar" ou em listas selecionaveis.
- **Opcoes mutuamente exclusivas**: Ate 3 opcoes curtas com espaco vertical -> `RadioButton`. Ate 10 opcoes ou espaco limitado -> `ComboBox`. Mais de 10 -> lista rolavel.
- **Faixa numerica**: Interacao rapida -> `Slider`. Precisao -> `SpinBox`. Ambos -> `Slider` seguido de `SpinBox`.
- **Page vs OverlaySheet vs Dialog**: Tela inteira/quase inteira -> nova `Page` no `pageStack`. Conteudo auxiliar somente leitura, estreito e rolavel -> `Kirigami.OverlaySheet`. Entrada de usuario ou demais casos -> `Kirigami.Dialog` (ou `PromptDialog`/`MenuDialog`).
- **Feedback sem interrupcao**: Use `showPassiveNotification` para avisos leves/undo nao-catastrofico e `Kirigami.InlineMessage` (`position: InlineMessage.Position.Header` para escopo da pagina) para alertas importantes ou acoes destrutivas.
- **Cores semanticas**: Use `Kirigami.Theme.colorSet` (com `inherit: false` ao trocar de conjunto), `HighlightColor`, `NeutralTextColor`/`NeutralBackgroundColor` (alerta), `NegativeTextColor`/`NegativeBackgroundColor` (erro/acao destrutiva). Nunca dependa apenas de cor: combine com icone ou texto.

## Armadilhas comuns (Gotchas)

- **Colisao de imports**: Nunca importe `QtQuick.Controls` e `org.kde.kirigami` sem aliases (`as Controls`, `as Kirigami`).
- **Binding loops em Cards/Chips**: Nunca coloque um `Layout` diretamente como `AbstractCard.contentItem` (envolva em `Item` com `implicitWidth`/`implicitHeight`). Sempre envolva `Kirigami.CardsLayout` em um `ColumnLayout`. Em `FormLayout`, envolva `Repeater` de `Kirigami.Chip` em um `ColumnLayout`.
- **ScrollView dentro de `ScrollablePage`**: Nunca faca isso; os filhos de `ScrollablePage` ja estao dentro de um `ScrollView`.
- **Delegates de `ListView`**: Nunca use `parent.width` nem `anchors.bottom` em delegates; use `width: ListView.view.width` e `required property`.
- **Estilo errado fora do Plasma**: Sem `QT_QUICK_CONTROLS_STYLE=org.kde.desktop` (e `qqc2-desktop-style`), o app cai no estilo padrao do Qt (ex.: Fusion).
- **Icone ausente no Wayland**: Sem o arquivo `.desktop` em `~/.local/share/applications` ou `/usr/share/applications`, o compositor Wayland nao associa o icone da janela/barra de tarefas.
- **Arquivos QML fora do pacote Python**: Sempre declare `include src/qml/*.qml` no `MANIFEST.in` e `include-package-data = true` no `pyproject.toml`.
- **Incompatibilidade de versao Qt**: Em `pip`/`pipx`, use `--system-site-packages` para que PySide6 e Kirigami da distribuicao compartilhem a mesma versao do Qt.
- **APIs obsoletas no Kirigami Addons**: Nao use `CategorizedSettings` ou `SettingAction`; use `ConfigurationView` e `ConfigurationModule`.
- **Nao use `FormCard` dentro de `FormCardDialog`** e **nao coloque `FormHeader` dentro de `FormCard`**.
- **Strings e i18n em Python**: PySide6 usa `str` nativo. Se o projeto Python nao configurar `KLocalizedContext`, use `qsTr()`/`qsTranslate()` no QML em vez de `i18n()`/`i18nc()`.
- **Atalhos e gestos**: Nao use a tecla `Meta` em atalhos de app e nao implemente gestos de 3 ou 4 dedos (reservados ao sistema).
- **OverlaySheet para entrada**: Nao use `OverlaySheet` para coletar input do usuario; use `Kirigami.Dialog`.

---

# Referencia 1: Setup PySide6 + Kirigami + Integracao Python/QML

Referencia baseada na documentacao oficial do KDE (`develop.kde.org/docs/getting-started/kirigami/setup-python/`, `python-bindings/`, `python-flatpak/`) e Qt for Python (`doc.qt.io/qtforpython-6/`).

## Pre-requisitos de sistema (Linux)

- Arch / Manjaro: `sudo pacman -S python-pipx pyside6 kirigami qqc2-desktop-style flatpak-builder appstream`
- Fedora: `sudo dnf install pipx python3-pyside6 kf6-kirigami-devel kf6-qqc2-desktop-style flatpak-builder appstream-compose`
- openSUSE: `sudo zypper install python3-pipx python3-pyside6 kf6-kirigami-devel kf6-qqc2-desktop-style flatpak-builder AppStream-compose`

## Estrutura recomendada de projeto

```text
meu_app/
├── README.md
├── LICENSE.txt
├── MANIFEST.in
├── pyproject.toml
├── org.example.meu_app.desktop
└── src/
    ├── __init__.py
    ├── __main__.py
    ├── app.py
    └── qml/
        └── Main.qml
```

## pyproject.toml (PEP 621)

```toml
[build-system]
requires = ["setuptools"]
build-backend = "setuptools.build_meta"

[project]
name = "meu_app"
version = "0.1"
authors = [
    { name = "Autor", email = "autor@example.com" }
]
classifiers = [
    "License :: OSI Approved :: GNU General Public License v3 or later (GPLv3+)",
    "Intended Audience :: End Users/Desktop",
    "Programming Language :: Python",
    "Operating System :: POSIX :: Linux",
]

[project.scripts]
meu_app = "meu_app.app:main"

[tool.setuptools]
packages = ["meu_app"]
package-dir = { meu_app = "src" }
include-package-data = true

[tool.setuptools.data-files]
"share/applications" = ["org.example.meu_app.desktop"]
```

## MANIFEST.in

```text
include src/qml/*.qml
```

## Arquivo Desktop Entry (Wayland e launcher)

Nomeado em DNS reverso (ex.: `org.example.meu_app.desktop`). Para icones funcionarem no Wayland durante desenvolvimento, copie para `~/.local/share/applications/` ou `/usr/share/applications/`.

```ini
[Desktop Entry]
Name=Meu App Kirigami
Exec=meu_app
Icon=kde
Type=Application
Terminal=false
Categories=Utility;
```

## src/__main__.py

```python
from . import app
app.main()
```

## src/app.py

```python
#!/usr/bin/env python3
import os
import sys
import signal
from importlib.resources import files
from PySide6.QtGui import QGuiApplication
from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlApplicationEngine

def main():
    app = QGuiApplication(sys.argv)
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    # Garante estilo KDE nativo fora do Plasma (requer qqc2-desktop-style)
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        os.environ["QT_QUICK_CONTROLS_STYLE"] = "org.kde.desktop"

    engine = QQmlApplicationEngine()
    base_path = files("meu_app").joinpath("qml", "Main.qml")
    engine.load(QUrl.fromLocalFile(str(base_path)))

    if not engine.rootObjects():
        sys.exit(-1)

    exit_code = app.exec()
    del engine
    sys.exit(exit_code)

if __name__ == "__main__":
    main()
```

## Integracao Python -> QML moderna (@QmlElement)

No Qt 6 / PySide6, prefira `@QmlElement` com variaveis globais `QML_IMPORT_NAME` e `QML_IMPORT_MAJOR_VERSION`:

```python
from PySide6.QtCore import QObject, Slot
from PySide6.QtQml import QmlElement

QML_IMPORT_NAME = "org.example.backend"
QML_IMPORT_MAJOR_VERSION = 1

@QmlElement
class Bridge(QObject):
    @Slot(str, result=str)
    def format_text(self, value: str) -> str:
        return value.strip().upper()
```

## Modelos dinamicos com QAbstractListModel

Implemente `rowCount()`, `data()` e `roleNames()` (`{role_int: b"roleName"}`). Sempre envolva mutacoes em `beginInsertRows()`/`endInsertRows()` ou `beginRemoveRows()`/`endRemoveRows()`.

## Python bindings para KDE Frameworks (KF6)

- `KCoreAddons`: `KAboutData`, `KAboutLicense`, `KSandbox`
- `KGuiAddons`: `KSystemClipboard`, `KCursorSaver`, `KColorUtils`
- `KWidgetsAddons`: `KMessageDialog`, `KMessageBox`, `KContextualHelpButton`, `KFontChooser`, `KSeparator`
- `KStatusNotifierItem`, `KNotifications`, `KUnitConversion`, `KXmlGui`

Regras C++ -> Python: `QString()` -> `""`, `QStringLiteral("foo")` -> `"foo"`, `::` -> `.`.

## Execucao e Flatpak

- Executar sem instalar: `pipx run --system-site-packages --spec . meu_app`
- Instalar: `pipx install --force --system-site-packages .`
- Modo mobile simulado: `QT_QUICK_CONTROLS_MOBILE=1 meu_app`
- Flatpak: `org.kde.Platform` / `org.kde.Sdk` + `io.qt.PySide.BaseApp` + `flatpak-pip-generator`.

---

# Referencia 2: Kirigami (KF6) e Kirigami Addons

Baseado nas subpaginas oficiais de `develop.kde.org/docs/getting-started/kirigami/` e `api.kde.org/kirigami-addons-index.html`.

## Kirigami (`org.kde.kirigami`)

Submodulos/categorias da API KF6:
- Kirigami QML Types (`ApplicationWindow`, `Page`, `ScrollablePage`, `GlobalDrawer`, `ContextDrawer`, `NavigationTabBar`, `InlineMessage`, `InlineViewHeader`, `Action`, `ActionToolBar`, `ActionTextField`, `SearchField`, `PasswordField`, `Theme`, `Units`, `Settings`, `PlaceholderMessage`, `LoadingPlaceholder`, `ContextualHelpButton`, `Heading`, `OverlaySheet`, `CardsLayout`, `CardsListView`, `Card`, `AbstractCard`, `Chip`, `FormLayout`)
- `org.kde.kirigami.delegates`
- `org.kde.kirigami.primitives`: `AlignedSize`, `Icon`, `IconPropertiesGroup`, `MnemonicData`, `ScenePosition`, `Separator`, `ShadowedImage`, `ShadowedRectangle`, `ShadowedTexture`
- `org.kde.kirigami.platform` (QML e C++)
- `org.kde.kirigami.layouts`
- `org.kde.kirigami.dialogs`: `Dialog`, `DialogHeader`, `DialogHeaderTopContent`, `MenuDialog`, `PromptDialog`, `SearchDialog`
- `org.kde.kirigami.forms`

### Cores, `Kirigami.Theme` e Color Sets

`Kirigami.Theme` acompanha o tema do sistema em tempo real. Conjuntos (`colorSet`): `View`, `Window` (padrao), `Button`, `Selection`, `Tooltip`, `Complementary` (geralmente escura mesmo em temas claros). Sempre defina `Kirigami.Theme.inherit: false` ao trocar `colorSet`.

### Tipografia (`Kirigami.Heading` e `Controls.Label`)

Use `Kirigami.Heading` (`level` 1 a 5) para titulos e `Controls.Label` (nunca `QtQuick.Text`) para texto normal (`Kirigami.Theme.defaultFont.pointSize`). Suporta `wrapMode: Text.WordWrap` e rich text via `textFormat`.

### Navegacao com `PageRow` e `pageStack`

`ApplicationWindow.pageStack` e um `Kirigami.PageRow` global (`push()`, `pop()`, `goBack()`, `goForward()`). Em arquivos separados, use `applicationWindow().pageStack.push(pagina)`.

### `ScrollablePage`, `ListView` e Delegates

- **Nunca** coloque um `ScrollView` dentro de `Kirigami.ScrollablePage` (ela ja e um `ScrollView`).
- **Pull-to-refresh**: `supportsRefreshing: true` e `onRefreshingChanged` (defina `refreshing = false` ao concluir).
- **Busca no header**: substitua `titleDelegate` por `Kirigami.SearchField { ... KeyNavigation.tab: listView }`.
- **Empty state**: `Kirigami.PlaceholderMessage` com `anchors.centerIn: parent`, `width: parent.width - (Kirigami.Units.largeSpacing * 4)`, `visible: listView.count === 0`, `helpfulAction`.
- **Delegates**: nunca use `parent.width` nem `anchors.bottom`; use `width: ListView.view.width` e `required property`.
- Delegates Qt recomendados: `ItemDelegate`, `CheckDelegate`, `RadioDelegate`, `SwitchDelegate`, `SwipeDelegate`.
- Delegates Kirigami (com subtitulo e icone): `TitleSubtitle`, `IconTitleSubtitle`, `SubtitleDelegate`, `CheckSubtitleDelegate`, `RadioSubtitleDelegate`, `SwitchSubtitleDelegate`.

### Cards (`AbstractCard`, `Card`, `CardsLayout`, `CardsListView`)

- `AbstractCard`: retangulo com sombra generico (`header`, `footer`, `contentItem`).
- `Card`: herda de `AbstractCard`, adiciona suporte a `banner` e `actions: [ Kirigami.Action { ... } ]`.
- `CardsLayout`: grade responsiva (2 colunas em widescreen, 1 em mobile) para poucos cards. **Sempre envolva `CardsLayout` dentro de um `ColumnLayout`.**
- `CardsListView`: lista de cards orientada por modelo; prefira `AbstractCard` (evite `Card` a menos que `headerOrientation: Qt.Horizontal`).
- **Prevencao de binding loops**: nunca coloque um `Layout` diretamente como `AbstractCard.contentItem`; envolva em um `Item`:

```qml
Kirigami.AbstractCard {
    contentItem: Item {
        implicitWidth: delegateLayout.implicitWidth
        implicitHeight: delegateLayout.implicitHeight
        GridLayout {
            id: delegateLayout
            anchors { left: parent.left; top: parent.top; right: parent.right }
        }
    }
}
```

### `Kirigami.Chip`

Herda de `AbstractButton` e serve para exibir propriedades ou filtros (com botao de excluir opcional). Com `Repeater` dentro de `FormLayout`, envolva o `Repeater` em um `ColumnLayout` para evitar binding loops.

### Drawers (`GlobalDrawer` e `ContextDrawer`)

- `GlobalDrawer`: navegacao e acoes globais. Use `isMenu: true` para menu compacto no desktop (em `isMenu: true`, `header` e banners ficam ocultos). Pode receber `header: Kirigami.SearchField {}` no modo painel.
- `ContextDrawer`: acoes contextuais apenas da pagina atual.

### `FormLayout` e `Kirigami.FormData`

Alterna entre 2 colunas (`wideMode: true`) e 1 (`wideMode: false`). Use `Kirigami.FormData.label`, `Kirigami.FormData.isSection: true` e `Kirigami.FormData.labelAlignment` (`Qt.AlignTop` quando o conteudo tiver multiplas linhas).

### `InlineMessage` e `ActionToolBar`

- `InlineMessage`: nasce com `visible: false`. Tipos: `Kirigami.MessageType.Information`, `Positive`, `Warning`, `Error`. Suporta `showCloseButton: true`, `actions: [...]`, `icon.source` e rich text com `onLinkActivated: Qt.openUrlExternally(link)`.
- `ActionToolBar`: move acoes que nao couberem para menu overflow automaticamente. Suporta `alignment` e `displayComponent` (ex.: `Kirigami.SearchField`).

### Progresso (`ProgressBar` e `BusyIndicator`)

- `Controls.ProgressBar`: propriedades `from`, `to`, `value` e `indeterminate` (`true` quando o progresso exato ainda nao for conhecido).
- `Controls.BusyIndicator`: roda giratoria controlada por `running` (`true`/`false`).

### Dialogos (`Dialog`, `PromptDialog`, `MenuDialog`)

Integram automaticamente com XDG Desktop Portals em Flatpak.
- `Kirigami.Dialog`: generico (`padding: Kirigami.Units.largeSpacing`, `preferredWidth`, `standardButtons`, `customFooterActions`, `showCloseButton`, `flatFooterButtons`). Use `standardButton(Kirigami.Dialog.Ok)` + `Qt.binding()` em `Component.onCompleted` para habilitar/desabilitar dinamicamente.
- `Kirigami.PromptDialog`: confirmacoes via `subtitle` ou input curto (filho substitui `subtitle`).
- `Kirigami.MenuDialog`: lista de `actions: [...]`.

## Kirigami Addons (`org.kde.kirigamiaddons.*`)

Os 11 modulos QML oficiais:
1. `org.kde.kirigamiaddons.formcard` (alias `FormCard`)
2. `org.kde.kirigamiaddons.delegates`
3. `org.kde.kirigamiaddons.settings` (alias `Settings`)
4. `org.kde.kirigamiaddons.treeview`
5. `org.kde.kirigamiaddons.tableview`
6. `org.kde.kirigamiaddons.components` (alias `Components`)
7. `org.kde.kirigamiaddons.labs.components`
8. `org.kde.kirigamiaddons.sounds`
9. `org.kde.kirigamiaddons.actions`
10. `org.kde.kirigamiaddons.actions.labs`
11. `org.kde.kirigamiaddons.onboarding`

### 1. FormCard (`import org.kde.kirigamiaddons.formcard as FormCard`)

- Estrutura: `FormCardPage`, `FormCard`, `FormCardDialog`, `FormHeader`, `FormSectionText`, `FormDelegateSeparator`, `FormDelegateBackground`, `FormGridContainer`, `FormArrow`, `AbstractFormDelegate`
- Delegates: `FormButtonDelegate`, `FormSwitchDelegate`, `FormCheckDelegate`, `FormRadioDelegate`, `FormRadioSelectorDelegate`, `FormComboBoxDelegate`, `FormTextFieldDelegate`, `FormPasswordFieldDelegate`, `FormTextAreaDelegate`, `FormSpinBoxDelegate`, `FormSliderDelegate`, `FormColorDelegate`, `FormIconDelegate`, `FormFileDelegate`, `FormFolderDelegate`, `FormDateTimeDelegate`, `FormLinkDelegate`, `FormTextDelegate`, `FormDelegateCollapsible`, `FormPlaceholderMessageDelegate`
- Paginas Sobre: `AboutPage`, `AboutKDEPage`

Regras: `FormHeader` **fora/acima** de `FormCard` na `FormCardPage`; delegates **diretamente** dentro de `FormCardDialog` (sem `FormCard`).

### 2. Settings (`import org.kde.kirigamiaddons.settings as Settings`)

Use `ConfigurationView` e `ConfigurationModule` (evite os obsoletos `CategorizedSettings` e `SettingAction`). Modulos prontos: `ShortcutsConfigurationModule`, `SpellcheckingConfigurationModule`. Use `initialProperties: () => ({ ... })` para valores iniciais.

### 3. Components (`import org.kde.kirigamiaddons.components as Components`)

`Avatar`, `AvatarButton`, `BottomDrawer`, `ConvergentContextMenu`, `DialogRoundedBackground`, `FloatingButton`, `DoubleFloatingButton`, `FloatingToolBar`, `MessageDialog`, `RadioSelector`, `SegmentedButton`.

---

# Referencia 3: KDE Human Interface Guidelines (HIG) Completo

Sintese completa extraida diretamente dos documentos oficiais em `develop.kde.org/hig/`.

## 1. Filosofia e principios (`kde_app_design`)

Principio central: **Simple by default, powerful when needed**.

- **Fluxos comuns guiados**: Torne os 80% de uso comum simples e obvios para nao-especialistas.
- **Customizacao para diversidade**: Foque em suportar fluxos de trabalho diferentes (preferencias funcionais) antes de customizacao estetica.
- **Sem medo de crescer**: Permita recursos avancados e extensibilidade sem poluir a experiencia inicial.
- **Tecnologia recomendada**: QtQuick com Kirigami e a forma moderna recomendada para novos aplicativos KDE.

## 2. Simple by default (`simple_by_default`)

- **Acolhedor no primeiro acesso**:
  - Criacao de conteudo: mostre canvas em branco se for obvio como usar (ou wizard opcional para apps complexos como CAD/3D).
  - Consumo de conteudo: mostre placeholder para abrir arquivo/pasta e recentes (`KRecentDocument`).
  - Cliente de servico online: placeholder apresentando o servico e login (salve credenciais no `KWallet`).
  - Utilitario: mostre a UI principal imediatamente sem pedir configuracao previa.
- **Empty states**: Use `Kirigami.PlaceholderMessage` com icone, texto explicativo e `helpfulAction`.
- **Wizards**: Somente em apps complexos (setup obrigatorio ou tutorial opcional/pulavel). Nunca pergunte preferencias opcionais em wizards.
- **Otimize fluxos comuns**: Pre-selecione o ultimo dispositivo usado (ou pule se houver apenas 1); permita renomear inline em vez de abrir dialogo modal.
- **Mostre o essencial**: Evite excesso de botoes. Use `Kirigami.Page.actions` e `ContextDrawer` para acoes contextuais; nunca esconda acoes principais apenas em menus, hover, atalhos ou gestos.
- **Desempenho e progresso**: Tarefas > 1 segundo exigem indicador. Use `Controls.BusyIndicator` para progresso indeterminado e `Kirigami.LoadingPlaceholder` para determinado ou misto.
- **Consistencia e duracoes padrao**: Use `Kirigami.Theme`, `Kirigami.Units.iconSizes`, espacamentos e duracoes de animacao padrao (`veryShortDuration`, `shortDuration`, `longDuration`, `veryLongDuration`).
- **Padroes sensatos**: Abra a janela grande o suficiente para nao cortar rotulos nem gerar overflow. Nao mantenha o app rodando no System Tray ao fechar.
- **Seguranca e Desfazer (Undo)**: Mova arquivos para a lixeira; ofereca undo nao-modal/dispensavel (`showPassiveNotification` para undo nao-catastrofico; `Kirigami.InlineMessage` para acoes destrutivas).
- **Memoria de estado**: Lembre tamanho/posicao da janela (no X11). Em apps de projetos, lembre view ativa, arquivos abertos e scroll. Em visualizadores pequenos, use `KRecentDocument`.

## 3. Powerful when needed (`powerful_when_needed`)

- **Configuracoes**: Aplique mudancas imediatamente (sem reiniciar o app). Nao use configuracoes para contornar bugs ou sobrescrever estilos da plataforma.
- **Evite paginas chamadas "Advanced"**: Use divulgacao progressiva com sub-paginas, janelas separadas ou secoes recolhiveis com nomes claros.
- **Aceleradores (nunca exclusivos)**: Atalhos padrao via `KStandardShortcut`. Nunca use a tecla `Meta` em atalhos de app. Em touchpad/touchscreen, use apenas gestos de **2 dedos** (3 e 4 dedos conflitam com o sistema).
- **Extensibilidade**: Use `KNewStuff` quando precisar baixar plugins/conteudo de terceiros.

## 4. Layout e navegacao (`layout_and_nav`)

| Uso | Valor |
| --- | --- |
| Entre titulo e subtitulo | `0` |
| Entre bloco titulo/subtitulo e conteudo abaixo | `Kirigami.Units.smallSpacing` |
| Entre itens diretamente relacionados ou do mesmo grupo | `Kirigami.Units.smallSpacing` |
| Entre grupos de controles ou texto | `Kirigami.Units.largeSpacing` |
| Entre itens em uma toolbar (botoes, campos) | `Kirigami.Units.mediumSpacing` |
| Padding de borda para views "frameless" | `0` |
| Padding de borda para demais elementos | `Kirigami.Units.largeSpacing` |
| Raio de canto de elementos arredondados | `Kirigami.Units.cornerRadius` |
| Dimensoes fixas e tamanhos minimos/iniciais de janela | multiplos de `Kirigami.Units.gridUnit` (18px) |
| Icones em itens de menu e botoes elevados | `Kirigami.Units.iconSizes.small` |
| Icones em botoes flat/toolbar e listas sem subtitulo | `Kirigami.Units.iconSizes.smallMedium` |
| Icones em listas com subtitulo | `Kirigami.Units.iconSizes.medium` |

| Elemento | Desktop / Widescreen | Mobile / Estreito |
| --- | --- | --- |
| Toolbar | Acima da area de conteudo | Abaixo da area de conteudo |
| Sidebar (`GlobalDrawer`) | Na borda inicial (`modal: false`) | Sob demanda ou primeira pagina da pilha |
| Preview/tool view contextual | Na borda final | Sob demanda na borda final |
| Menubar | Acima da toolbar | Botao hamburger na toolbar |
| Navigation tab bar | Acima do conteudo | Abaixo do conteudo |
| Status bar | Abaixo do conteudo | Omitida |

Regras adicionais: ate 5 destinos -> `Kirigami.NavigationTabBar`; mais de 5 -> `Kirigami.GlobalDrawer`. Menu hamburger ate ~15 itens estaticos (nunca "Sair"/"Minimizar"). Teste RTL com `LANGUAGE=ar_AR <executavel>`.

## 5. Exibicao de conteudo (`displaying_content`)

- `ListView` (texto longo/escanear) vs `GridView` (telas largas/visual). Acoes de adicionar em `Kirigami.InlineViewHeader`; remover inline e visivel. Selecionado em negrito; use `Kirigami.Theme.useAlternateBackgroundColor: true` quando houver itens extras a direita.
- `Page` (tela inteira) vs `Kirigami.OverlaySheet` (auxiliar somente leitura, estreito e rolavel) vs `Kirigami.Dialog` (input e demais casos).
- Abas mutaveis (`Controls.TabBar`) vs imutaveis (`Kirigami.NavigationTabBar`). Esconda com 1 aba; acima de 4-5 (desktop) ou 2 (mobile), considere sidebar.
- `QtQuick.TableView` para 3+ colunas comparaveis. Minimize `TreeView`.
- Ajuda: inline (1-2 frases), `Kirigami.ContextualHelpButton` ou secao recolhivel. Nunca coloque texto importante apenas em tooltip de hover.

## 6. Entrada do usuario (`getting_input`)

- `ToolButton` em toolbars; `RoundButton` flutuante (so icone); `Button` nos demais casos.
- 2 estados obvios: `Switch` (aplicacao imediata) vs `CheckBox` ("OK"/"Aplicar" ou listas). Evite botoes `checkable: true`.
- Mutuamente exclusivos: ate 3 -> `RadioButton`; ate 10 -> `ComboBox`; mais de 10 -> lista rolavel.
- Numerico: `Slider`, `SpinBox` ou ambos lado a lado.
- Texto: `Kirigami.ActionTextField`, `Kirigami.SearchField`, `Kirigami.PasswordField`.
- Dialogos: `QtQuick.Dialogs.FileDialog`, `Kirigami.PromptDialog`, `Kirigami.MenuDialog`. Nunca abra dialogo dentro de dialogo.

## 7. Status, erros e cores (`status_changes`)

Hierarquia de erros: (1) prevenir/recuperar automaticamente -> (2) erro + acao "Corrigir" -> (3) erro + como proceder -> (4-6 nunca: so erro, jargao tecnico, falha silenciosa).
- Em primeiro plano: `showPassiveNotification()` ou `Kirigami.InlineMessage` (`position: InlineMessage.Position.Header`).
- Segundo plano: notificacao do sistema (sem propaganda). System Tray e ultimo recurso, opt-in.
- Cores semanticas: `HighlightColor`/`HighlightedTextColor`, `NeutralTextColor`/`NeutralBackgroundColor`, `NegativeTextColor`/`NegativeBackgroundColor`. Nunca dependa apenas de cor.

## 8. Texto, rotulos e tipografia (`text_and_labels`)

- `Controls.Label` e `Kirigami.Heading` (nunca `QtQuick.Text`).
- Botoes icon-only sempre com `text` + `display: Controls.AbstractButton.IconOnly` + `ToolTip`.
- Sentence case (frases, tooltips, placeholders, `FormData.label`, checkbox/radio) vs Title case (botoes, titulos, menus).
- Tom imperativo, positivo e impessoal. Use `…` (`U+2026`) em acoes que abrem dialogo; nao use em placeholders. Use simbolos Unicode reais (`→`, `×`, `−`, `÷`, `–`).
- Deixe >= 50% de folga para traducoes; use `i18nc()`/`i18ncp()` (ou `qsTr()` sem `KLocalizedContext`).

## 9. Acessibilidade e inclusividade (`accessibility`)

Teste: apenas teclado, apenas mouse/ponteiro, touchscreen, troca de esquema de cores, fonte **14pt**, audio mudo, leitor de tela (Orca) e animacoes desativadas. Use linguagem neutra e inclusiva (Close/Run/Exit/Critical/Worker/Cleared).

---

# Referencia 4: Guia de Icones do KDE HIG (Breeze / FreeDesktop)

Resumo completo baseado em `content/hig/icons/` do KDE HIG.

- Siga FreeDesktop **Icon Theme** e **Icon Naming**; garanta visual perfeito com **Breeze**.
- Nao empacote icones customizados: use `icon.name` no QML (`QIcon.fromTheme()` no Python) e `KStandardActions`.
- **Universal** (`list-add`, `edit-entry`, `edit-delete-remove`) sempre que houver texto ou contexto obvio; **especifico** (`folder-add`, `edit-image`) apenas para desambiguar na mesma barra/menu.
- **Acoes destrutivas**: `edit-delete` (lixeira vermelha, excluir arquivo), `edit-delete-remove` (X vermelho, remover item restauravel), `trash-empty` (lixeira preta, mover para lixeira).
- **Icon-only**: apenas icones obvios (`list-add`, `configure`, `go-previous`, `print`, `go-home`, `player-volume-muted`, `search`, `media-playback-start`, `edit-delete`, `documentinfo`, `edit-delete-remove`, `open-menu`), sempre com `text` + `display: Controls.AbstractButton.IconOnly` + `ToolTip`.
- **Simbolico vs colorido**: `small` (16px) simbolico; `smallMedium` (22px) quase sempre simbolico; `medium` (32px+) colorido. Use sufixo `-symbolic` quando preferir monocromatico. Sobreposicoes apenas com `emblem-`.
- **RTL**: espelhe (`-rtl`) setas, movimento, ondas sonoras e escrita/livros. **NAO espelhe**: reproducao de midia/progresso, lateralidade manual (lupa, caneca) e tempo circular (relogios). Em icones compostos, espelhe a base e mantenha o overlay na orientacao original.
- **Design**: monocromaticos (16px margem 2px, 22px margem 3px, emblem min 5x5px com 1px de respiro); coloridos (32px margem 2px, 48/64px margem 4px, sombra 45° + sombra dura 1px `#000000` 10%).
