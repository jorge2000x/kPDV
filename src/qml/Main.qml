import QtQuick
import QtQuick.Controls as QQC2
import org.kde.kirigami as Kirigami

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
            Kirigami.Action { text: "Fechamento"; icon.name: "payment-wallet"; onTriggered: root.irPara("FechamentoPage.qml") },
            Kirigami.Action { text: "Caixa"; icon.name: "office-chart-bar"; onTriggered: root.irPara("CaixaPage.qml") },
            Kirigami.Action { text: "Notas fiscais"; icon.name: "document-edit-sign"; onTriggered: root.irPara("NotasPage.qml") },
            Kirigami.Action { text: "Configurações"; icon.name: "configure"; onTriggered: root.irPara("ConfigPage.qml") }
        ]
    }

    pageStack.initialPage: Qt.resolvedUrl("MesasPage.qml")

    // TODO(11): atalhos F2/F4/F8/F9/Esc e indicador de status SEFAZ/contingência no rodapé
}
