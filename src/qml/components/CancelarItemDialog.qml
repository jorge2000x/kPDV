import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property int itemId: -1
    property string itemNome: ""
    property string itemQtd: ""

    title: "Cancelar item"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    onAccepted: {
        if (motivoField.text.trim().length >= 5) {
            root.cancelarConfirmado(root.itemId, motivoField.text.trim())
            motivoField.text = ""
        }
    }

    signal cancelarConfirmado(int itemId, string motivo)

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: "Tem certeza que deseja cancelar este item?"
            font.bold: true
            Layout.fillWidth: true
        }

        Kirigami.Card {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                QQC2.Label { text: root.itemNome; font.bold: true }
                QQC2.Label { text: "Quantidade: " + root.itemQtd }
            }
        }

        QQC2.Label {
            text: "Motivo do cancelamento (obrigatório, mín. 5 caracteres):"
            Layout.fillWidth: true
        }

        // Chips de motivos rápidos
        RowLayout {
            Layout.fillWidth: true
            Repeater {
                model: ["Cliente desistiu", "Erro no preparo", "Produto faltando", "Outro"]
                delegate: QQC2.Button {
                    text: modelData
                    onClicked: motivoField.text = modelData
                }
            }
        }

        QQC2.TextField {
            id: motivoField
            placeholderText: "Descreva o motivo..."
            Layout.fillWidth: true
        }
    }
}
