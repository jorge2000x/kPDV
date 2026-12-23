import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Cancelamento de item. Exige motivo de pelo menos 5 caracteres; o OK só habilita
// com motivo válido, então o diálogo não fecha sem cancelar nada.
Kirigami.Dialog {
    id: root

    property int itemId: -1
    property string itemNome: ""
    property string itemQtd: ""
    readonly property string motivo: motivoField.text.trim()
    readonly property bool motivoValido: motivo.length >= 5

    title: qsTr("Cancelar item")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    signal cancelarConfirmado(int itemId, string motivo)

    onOpened: motivoField.text = ""

    Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return root.motivoValido })

    onAccepted: {
        if (!root.motivoValido) return
        root.cancelarConfirmado(root.itemId, root.motivo)
        motivoField.text = ""
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: qsTr("Tem certeza que deseja cancelar este item?")
            font.bold: true
            Layout.fillWidth: true
        }

        Rectangle {
            Layout.fillWidth: true
            height: infoItem.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallRadius
            color: Kirigami.Theme.backgroundColor
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
                ColumnLayout {
                    id: infoItem
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                    QQC2.Label { text: root.itemNome; font.bold: true }
                    QQC2.Label { text: "Quantidade: " + root.itemQtd }
            }
        }

        QQC2.Label {
            text: qsTr("Motivo do cancelamento (obrigatório, mín. 5 caracteres):")
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }

        // Motivos rápidos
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
            placeholderText: qsTr("Descreva o motivo...")
            Layout.fillWidth: true
        }

        QQC2.Label {
            visible: root.motivo.length > 0 && !root.motivoValido
            text: qsTr("Informe pelo menos 5 caracteres para cancelar o item")
            color: Kirigami.Theme.negativeTextColor
            Layout.fillWidth: true
        }
    }
}
