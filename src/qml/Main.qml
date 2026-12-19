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

    // Controllers injetados via context property (definidos em main.py)
    property var pdvController: null
    property var caixaController: null
    property var configController: null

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
            Kirigami.Action { text: "Fechamento"; icon.name: "payment-wallet"; onTriggered: root.irPara("FechamentoPage.qml") },
            Kirigami.Action { text: "Caixa"; icon.name: "office-chart-bar"; onTriggered: root.irPara("CaixaPage.qml") },
            Kirigami.Action { text: "Notas fiscais"; icon.name: "document-edit-sign"; onTriggered: root.irPara("NotasPage.qml") },
            Kirigami.Action { text: "Cadastros"; icon.name: "view-list-textfiles"; onTriggered: root.irPara("CadastrosPage.qml") },
            Kirigami.Separator { },
            Kirigami.Action { text: "Usuários"; icon.name: "contact-new"; onTriggered: root.irPara("UsuariosPage.qml") },
            Kirigami.Action { text: "Auditoria"; icon.name: "document-page-preview"; onTriggered: root.irPara("AuditoriaPage.qml") },
            Kirigami.Action { text: "Diagnóstico"; icon.name: "help-about"; onTriggered: root.irPara("DiagnosticoPage.qml") },
            Kirigami.Separator { },
            Kirigami.Action { text: "Configurações"; icon.name: "configure"; onTriggered: root.irPara("ConfigPage.qml") }
        ]
    }

    pageStack.initialPage: Qt.resolvedUrl("MesasPage.qml")

    // Atalhos globais (plano 11)
    Shortcut { sequence: "F2"; context: Qt.ApplicationShortcut; onActivated: { if (root.pdvController) root.pdvController.novaVendaBalcao(); root.irPara("VendaPage.qml") } }
    Shortcut { sequence: "F4"; context: Qt.ApplicationShortcut; onActivated: { root.irPara("VendaPage.qml"); var page = root.pageStack.currentItem; if (page && page.focarBusca) page.focarBusca() } }
    Shortcut { sequence: "F8"; context: Qt.ApplicationShortcut; onActivated: root.irPara("FechamentoPage.qml") }
    Shortcut { sequence: "F9"; context: Qt.ApplicationShortcut; onActivated: { if (root.pageStack.currentItem && root.pageStack.currentItem.fecharEEmitir) root.pageStack.currentItem.fecharEEmitir() } }
    Shortcut { sequence: "Esc"; context: Qt.ApplicationShortcut; onActivated: { if (root.pageStack.depth > 1) root.pageStack.pop() } }

    // Barra de status no rodapé (plano 11)
    footer: Kirigami.InlineMessage {
        visible: true
        type: Kirigami.MessageType.Information
        text: {
            var parts = []
            if (root.caixaController) {
                parts.push(root.caixaController.turnoAberto ? "Caixa aberto" : "Caixa fechado")
            }
            parts.push("SEFAZ: verificar")
            return parts.join("  |  ")
        }
    }
}
