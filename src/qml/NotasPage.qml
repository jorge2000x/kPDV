import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Notas fiscais"

    property var notasModel: null

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por número, chave ou CPF..."
        }

        // Filtros de status
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button { text: "Todas"; checkable: true; checked: true }
            QQC2.Button { text: "Autorizadas"; checkable: true }
            QQC2.Button { text: "Contingência"; checkable: true }
            QQC2.Button { text: "Rejeitadas"; checkable: true }
            QQC2.Button { text: "Canceladas"; checkable: true }
        }

        // Lista de notas
        ListView {
            id: notasList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.notasModel
            clip: true
            reuseItems: true

            delegate: Kirigami.Card {
                width: notasList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        RowLayout {
                            Label {
                                text: "NFC-e nº " + model.numero + " / série " + model.serie
                                font.bold: true
                            }
                            Rectangle {
                                width: Kirigami.Units.gridUnit * 2
                                height: Kirigami.Units.gridUnit
                                radius: Kirigami.Units.smallSpacing
                                color: {
                                    switch (model.status) {
                                    case "autorizada": return Kirigami.Theme.positiveBackgroundColor
                                    case "contingencia": return Kirigami.Theme.warningBackgroundColor
                                    case "rejeitada": return Kirigami.Theme.negativeBackgroundColor
                                    case "cancelada": return Kirigami.Theme.disabledBackgroundColor
                                    default: return Kirigami.Theme.backgroundColor
                                    }
                                }
                                Label {
                                    anchors.centerIn: parent
                                    text: model.status
                                    font.pixelSize: Kirigami.Units.gridUnit * 0.7
                                }
                            }
                        }
                        Label {
                            text: "Ped #" + model.pedidoId + "  |  " + model.emitidaEm
                            font.pixelSize: Kirigami.Units.gridUnit * 0.8
                            color: Kirigami.Theme.disabledTextColor
                        }
                        Label {
                            visible: model.status === "contingencia"
                            text: "⚠ Pendente de transmissão"
                            color: Kirigami.Theme.warningTextColor
                            font.pixelSize: Kirigami.Units.gridUnit * 0.8
                        }
                    }

                    RowLayout {
                        QQC2.ToolButton {
                            icon.name: "document-print"
                            ToolTip.text: "Reimprimir DANFE"
                            onClicked: { /* TODO(08): reimprimir */ }
                        }
                        QQC2.ToolButton {
                            icon.name: "view-refresh"
                            ToolTip.text: "Reenviar contingência"
                            visible: model.status === "contingencia"
                            onClicked: { /* TODO(09): reenviar */ }
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-delete"
                            ToolTip.text: "Cancelar NFC-e"
                            visible: model.status === "autorizada"
                            onClicked: { /* TODO(09): cancelar */ }
                        }
                    }
                }
            }
        }
    }
}
