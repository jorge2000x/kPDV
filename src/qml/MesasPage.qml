import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Mesas"

    property int mesaSelecionada: -1
    property string modoSelecao: ""  // "transferir" ou "juntar"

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

    // Banner de modo de seleção
    Kirigami.InlineMessage {
        visible: page.mesaSelecionada >= 0
        type: Kirigami.MessageType.Information
        text: page.modoSelecao === "transferir"
            ? "Selecione uma mesa LIVRE para transferir"
            : "Selecione uma mesa OCUPADA para juntar"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
        showCloseButton: true
        onClosed: {
            page.mesaSelecionada = -1
            page.modoSelecao = ""
        }
    }

    GridView {
        id: grid
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        cellWidth: width / 4
        cellHeight: Kirigami.Units.gridUnit * 12
        model: mesasModel
        cacheBuffer: 200

        delegate: Kirigami.Card {
            width: grid.cellWidth - Kirigami.Units.largeSpacing
            height: grid.cellHeight - Kirigami.Units.largeSpacing

            contentItem: ColumnLayout {
                spacing: Kirigami.Units.smallSpacing

                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label {
                        text: "Mesa " + model.numero
                        font.bold: true
                        font.pixelSize: Kirigami.Units.gridUnit * 1.5
                        Layout.fillWidth: true
                    }
                    // Badge de status
                    Rectangle {
                        width: Kirigami.Units.gridUnit * 2
                        height: Kirigami.Units.gridUnit
                        radius: Kirigami.Units.smallSpacing
                        color: {
                            switch (model.status) {
                            case "livre": return Kirigami.Theme.positiveBackgroundColor
                            case "ocupada": return Kirigami.Theme.warningBackgroundColor
                            case "fechamento": return Kirigami.Theme.negativeBackgroundColor
                            default: return Kirigami.Theme.backgroundColor
                            }
                        }
                        QQC2.Label {
                            anchors.centerIn: parent
                            text: model.status.charAt(0).toUpperCase()
                            font.pixelSize: Kirigami.Units.gridUnit * 0.7
                        }
                    }
                }

                QQC2.Label {
                    text: model.identificacao
                    font.pixelSize: Kirigami.Units.gridUnit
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

                QQC2.Label {
                    visible: model.abertaDesde !== ""
                    text: "Aberta: " + model.abertaDesde
                    font.pixelSize: Kirigami.Units.gridUnit * 0.7
                    color: Kirigami.Theme.disabledTextColor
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
                            page.modoSelecao = "transferir"
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: "edit-join"
                        ToolTip.text: "Juntar com outra mesa"
                        onClicked: {
                            page.mesaSelecionada = model.mesaId
                            page.modoSelecao = "juntar"
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: "document-print"
                        ToolTip.text: "Imprimir pré-conta"
                        onClicked: {
                            pdvController.abrirMesa(model.mesaId)
                            pdvController.imprimirConferenciaMesa()
                        }
                    }
                }
            }

            onClicked: {
                if (page.mesaSelecionada >= 0 && page.mesaSelecionada !== model.mesaId) {
                    // Está selecionando destino
                    if (page.modoSelecao === "transferir" && model.status === "livre") {
                        pdvController.transferirMesa(page.mesaSelecionada, model.mesaId, "")
                        page.mesaSelecionada = -1
                        page.modoSelecao = ""
                    } else if (page.modoSelecao === "juntar" && model.status === "ocupada") {
                        pdvController.juntarMesas(page.mesaSelecionada, model.mesaId, "")
                        page.mesaSelecionada = -1
                        page.modoSelecao = ""
                    } else {
                        erroMsg.text = page.modoSelecao === "transferir"
                            ? "Mesa de destino deve estar LIVRE"
                            : "Mesa de destino deve estar OCUPADA"
                        erroMsg.visible = true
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

    // Botões de ação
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
                if (caixaController.turnoAberto) {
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
