import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ApplicationWindow {
    id: root

    title: "kPDV"
    width: 1100
    height: 720

    function irPara(pagina) {
        root.pageStack.clear()
        root.pageStack.push(Qt.resolvedUrl(pagina))
    }

    globalDrawer: Kirigami.GlobalDrawer {
        title: "kPDV"
        isMenu: false
        actions: [
            Kirigami.Action { text: "Mesas"; icon.name: "view-list-icons"; onTriggered: root.irPara("MesasPage.qml") },
            Kirigami.Action { text: "Venda"; icon.name: "shoppingcart"; onTriggered: root.irPara("VendaPage.qml") },
            Kirigami.Action { text: "Estoque"; icon.name: "view-list-details"; onTriggered: root.irPara("EstoquePage.qml") },
            Kirigami.Action { text: "Fechamento"; icon.name: "payment-wallet"; onTriggered: root.irPara("FechamentoPage.qml") },
            Kirigami.Action { text: "Caixa"; icon.name: "office-chart-bar"; onTriggered: root.irPara("CaixaPage.qml") },
            Kirigami.Action { text: "Notas fiscais"; icon.name: "document-edit-sign"; onTriggered: root.irPara("NotasPage.qml") },
            Kirigami.Separator { },
            Kirigami.Action { text: "Cadastros"; icon.name: "view-list-textfiles"; onTriggered: root.irPara("CadastrosPage.qml") },
            Kirigami.Action { text: "Usuários"; icon.name: "contact-new"; onTriggered: root.irPara("UsuariosPage.qml") },
            Kirigami.Action { text: "Auditoria"; icon.name: "document-page-preview"; onTriggered: root.irPara("AuditoriaPage.qml") },
            Kirigami.Action { text: "Relatórios"; icon.name: "office-chart-bar"; onTriggered: root.irPara("RelatoriosPage.qml") },
            Kirigami.Action { text: "Diagnóstico"; icon.name: "help-about"; onTriggered: root.irPara("DiagnosticoPage.qml") },
            Kirigami.Separator { },
            Kirigami.Action { text: "Configurações"; icon.name: "configure"; onTriggered: root.irPara("ConfigPage.qml") }
        ]
    }

    pageStack.initialPage: Qt.resolvedUrl("MesasPage.qml")

    // Atalhos globais (plano 11)
    Shortcut { sequence: "F2"; context: Qt.ApplicationShortcut; onActivated: { pdvController.novaVendaBalcao(); root.irPara("VendaPage.qml") } }
    Shortcut { sequence: "F4"; context: Qt.ApplicationShortcut; onActivated: { root.irPara("VendaPage.qml"); var page = root.pageStack.currentItem; if (page && page.focarBusca) page.focarBusca() } }
    Shortcut { sequence: "F8"; context: Qt.ApplicationShortcut; onActivated: root.irPara("FechamentoPage.qml") }
    Shortcut { sequence: "F9"; context: Qt.ApplicationShortcut; onActivated: { if (root.pageStack.currentItem && root.pageStack.currentItem.fecharEEmitir) root.pageStack.currentItem.fecharEEmitir() } }
    Shortcut { sequence: "Esc"; context: Qt.ApplicationShortcut; onActivated: { if (root.pageStack.depth > 1) root.pageStack.pop() } }

    // Barra de status no rodapé (plano 11)
    footer: Rectangle {
        color: Kirigami.Theme.backgroundColor
        implicitHeight: Kirigami.Units.gridUnit * 2

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: Kirigami.Units.smallSpacing
            anchors.rightMargin: Kirigami.Units.smallSpacing
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: caixaController.turnoAberto ? "object-unlock" : "object-locked"
                width: Kirigami.Units.iconSizes.small
                height: Kirigami.Units.iconSizes.small
            }

            QQC2.Label {
                text: caixaController.turnoAberto ? "Caixa aberto" : "Caixa fechado"
                color: caixaController.turnoAberto ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
            }

            Item { Layout.fillWidth: true }

            // Contador de impressão pendente (fase 2, passo 4)
            Kirigami.Icon {
                source: pdvController.impressaoPendentes > 0 ? "document-print" : "document-print"
                width: Kirigami.Units.iconSizes.small
                height: Kirigami.Units.iconSizes.small
                visible: pdvController.impressaoPendentes > 0
                opacity: pdvController.impressaoPendentes > 0 ? 1.0 : 0.3
            }

            QQC2.Label {
                text: pdvController.impressaoPendentes > 0 
                    ? "Impressão: " + pdvController.impressaoPendentes + " pendente(s)" 
                    : ""
                color: pdvController.impressaoPendentes > 0 
                    ? Kirigami.Theme.warningTextColor 
                    : Kirigami.Theme.disabledTextColor
                visible: pdvController.impressaoPendentes > 0
            }

            QQC2.Label {
                text: "SEFAZ: verificar"
                color: Kirigami.Theme.disabledTextColor
            }
        }
    }

    // Overlay de tela bloqueada por inatividade
    Rectangle {
        anchors.fill: parent
        color: Kirigami.Theme.backgroundColor
        visible: screenLock.bloqueada
        z: 1000

        ColumnLayout {
            anchors.centerIn: parent
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: "system-lock-screen"
                width: Kirigami.Units.gridUnit * 4
                height: Kirigami.Units.gridUnit * 4
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Label {
                text: "Tela bloqueada por inatividade"
                font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Label {
                text: "Toque para desbloquear"
                color: Kirigami.Theme.disabledTextColor
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Button {
                text: "Desbloquear"
                icon.name: "system-log-in"
                Layout.fillWidth: true
                onClicked: screenLock.registrarAtividade()
            }
        }

        MouseArea {
            anchors.fill: parent
            onClicked: screenLock.registrarAtividade()
        }
    }
}
