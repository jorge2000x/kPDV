import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Mesas"

    property var mesasModel: null
    property var pdvController: null

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        cellWidth: width / 4
        cellHeight: Kirigami.Units.gridUnit * 8
        model: page.mesasModel
        cacheBuffer: 200

        delegate: Kirigami.Card {
            width: grid.cellWidth - Kirigami.Units.largeSpacing
            height: grid.cellHeight - Kirigami.Units.largeSpacing

            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing

                QQC2.Label {
                    text: "Mesa " + model.numero
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 1.5
                    Layout.alignment: Qt.AlignHCenter
                }

                QQC2.Label {
                    text: model.identificacao
                    font.pixelSize: Kirigami.Units.gridUnit
                    Layout.alignment: Qt.AlignHCenter
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Kirigami.Units.gridUnit * 0.5
                    color: {
                        switch (model.status) {
                        case "livre": return Kirigami.Theme.positiveBackgroundColor
                        case "ocupada": return Kirigami.Theme.warningBackgroundColor
                        case "fechamento": return Kirigami.Theme.negativeBackgroundColor
                        default: return Kirigami.Theme.backgroundColor
                        }
                    }
                    radius: Kirigami.Units.smallSpacing
                }

                QQC2.Label {
                    text: model.status.charAt(0).toUpperCase() + model.status.slice(1)
                    Layout.alignment: Qt.AlignHCenter
                }

                QQC2.Label {
                    visible: model.status !== "livre"
                    text: model.totalTexto
                    font.bold: true
                    Layout.alignment: Qt.AlignHCenter
                }

                QQC2.Label {
                    visible: model.abertaDesde !== ""
                    text: model.itens + " item(s)"
                    font.pixelSize: Kirigami.Units.gridUnit * 0.8
                    Layout.alignment: Qt.AlignHCenter
                }
            }

            onClicked: {
                if (model.status === "livre" || model.status === "ocupada") {
                    if (page.pdvController) {
                        page.pdvController.abrirMesa(model.mesaId)
                        applicationWindow().irPara("VendaPage.qml")
                    }
                }
            }
        }
    }

    // Botão de venda rápida (balcão)
    actions: [
        Kirigami.Action {
            text: "Venda rápida (F2)"
            icon.name: "shoppingcart"
            onTriggered: {
                if (page.pdvController) {
                    page.pdvController.novaVendaBalcao()
                    applicationWindow().irPara("VendaPage.qml")
                }
            }
        }
    ]
}
