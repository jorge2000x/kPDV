import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Mesas"

    property int mesaSelecionada: -1

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        cellWidth: width / 4
        cellHeight: Kirigami.Units.gridUnit * 10
        model: mesasModel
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

                // Botões de ação para mesas ocupadas
                RowLayout {
                    visible: model.status === "ocupada"
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.ToolButton {
                        icon.name: "go-jump"
                        ToolTip.text: "Transferir para outra mesa"
                        onClicked: {
                            page.mesaSelecionada = model.mesaId
                            sucessoMsg.text = "Selecione a mesa de destino"
                            sucessoMsg.visible = true
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: "edit-join"
                        ToolTip.text: "Juntar com outra mesa"
                        onClicked: {
                            page.mesaSelecionada = model.mesaId
                            sucessoMsg.text = "Selecione a mesa de destino para juntar"
                            sucessoMsg.visible = true
                        }
                    }
                }
            }

            onClicked: {
                if (page.mesaSelecionada >= 0 && page.mesaSelecionada !== model.mesaId) {
                    // Está selecionando destino
                    if (model.status === "livre") {
                        pdvController.transferirMesa(page.mesaSelecionada, model.mesaId, "")
                        page.mesaSelecionada = -1
                    } else {
                        pdvController.juntarMesas(page.mesaSelecionada, model.mesaId, "")
                        page.mesaSelecionada = -1
                    }
                    return
                }
                if (model.status === "livre" || model.status === "ocupada") {
                    pdvController.abrirMesa(model.mesaId)
                    applicationWindow().irPara("VendaPage.qml")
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
                pdvController.novaVendaBalcao()
                applicationWindow().irPara("VendaPage.qml")
            }
        },
        Kirigami.Action {
            text: "Delivery"
            icon.name: "vehicle"
            onTriggered: {
                // Abre pedido de delivery
                if (caixaController.turnoAberto) {
                    var turno_id = caixaController.turnoAtualId
                    // Cria pedido de delivery via SQL direto (simplificado)
                    pdvController.novaVendaBalcao()
                    applicationWindow().irPara("VendaPage.qml")
                } else {
                    erroMsg.text = "Abra o caixa primeiro"
                    erroMsg.visible = true
                }
            }
        }
    ]

    Connections {
        target: pdvController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) {
            sucessoMsg.text = msg
            sucessoMsg.visible = true
            mesasModel.refresh()
        }
    }
}
