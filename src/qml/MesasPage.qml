import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: "Mesas"

    property int mesaSelecionada: -1
    property string modoSelecao: ""

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    // ─── Header: alertas ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: page.mesaSelecionada >= 0
            type: Kirigami.MessageType.Information
            text: page.modoSelecao === "transferir"
                ? "Selecione uma mesa LIVRE para transferir"
                : "Selecione uma mesa OCUPADA para juntar"
            Layout.fillWidth: true
            showCloseButton: true
            onClosed: {
                page.mesaSelecionada = -1
                page.modoSelecao = ""
            }
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
    }

    // ─── Actions no header ───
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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 2
            text: "Mesas do salão"
        }

        GridView {
            id: grid
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: Math.max(160, width / Math.max(2, Math.floor(width / 180)))
            cellHeight: Kirigami.Units.gridUnit * 12
            model: mesasModel
            cacheBuffer: 200
            ScrollBar.vertical: QQC2.ScrollBar {}

            delegate: Kirigami.Card {
                width: grid.cellWidth - Kirigami.Units.largeSpacing
                height: grid.cellHeight - Kirigami.Units.largeSpacing

                contentItem: ColumnLayout {
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        Layout.fillWidth: true
                        Kirigami.Heading {
                            level: 4
                            text: "Mesa " + model.numero
                            Layout.fillWidth: true
                        }
                        StatusBadge {
                            text: model.status
                            tone: model.status === "livre" ? "positive"
                                : model.status === "ocupada" ? "warning"
                                : model.status === "fechamento" ? "negative" : "neutral"
                        }
                    }

                    QQC2.Label {
                        text: model.identificacao
                        Layout.alignment: Qt.AlignHCenter
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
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
                        font: Kirigami.Theme.smallFont
                        Layout.alignment: Qt.AlignHCenter
                    }

                    QQC2.Label {
                        visible: model.abertaDesde !== ""
                        text: "Aberta: " + model.abertaDesde
                        font: Kirigami.Theme.smallFont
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
                            Accessible.name: "Transferir mesa"
                            onClicked: {
                                page.mesaSelecionada = model.mesaId
                                page.modoSelecao = "transferir"
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-join"
                            ToolTip.text: "Juntar com outra mesa"
                            Accessible.name: "Juntar mesas"
                            onClicked: {
                                page.mesaSelecionada = model.mesaId
                                page.modoSelecao = "juntar"
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "document-print"
                            ToolTip.text: "Imprimir pré-conta"
                            Accessible.name: "Imprimir pré-conta"
                            onClicked: {
                                pdvController.abrirMesa(model.mesaId)
                                pdvController.imprimirConferenciaMesa()
                            }
                        }
                    }
                }

                onClicked: {
                    if (page.mesaSelecionada >= 0 && page.mesaSelecionada !== model.mesaId) {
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

        // Placeholder quando sem mesas
        Kirigami.PlaceholderMessage {
            visible: mesasModel.count === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "view-list-icons"
            text: "Nenhuma mesa cadastrada"
            explanation: "Cadastre mesas em Configurações"
        }
    }

    Connections {
        target: pdvController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) {
            page.notificarSucesso(msg)
            mesasModel.refresh()
        }
    }
}
