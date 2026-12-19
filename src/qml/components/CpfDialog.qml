import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property int totalCentavos: 0
    property int limiteCpfObrigatorioCentavos: 50000  // R$ 500,00

    title: "CPF/CNPJ na nota"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    signal cpfConfirmado(string cpfCnpj)

    function validarDocumento(doc) {
        var digitos = doc.replace(/\D/g, "")
        if (digitos.length === 0) return true  // vazio é permitido
        if (digitos.length === 11) return true  // CPF
        if (digitos.length === 14) return true  // CNPJ
        return false
    }

    onAccepted: {
        var doc = cpfField.text.trim()
        if (root.validarDocumento(doc)) {
            root.cpfConfirmado(doc)
            cpfField.text = ""
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: "Informe o CPF ou CNPJ do cliente para a nota fiscal:"
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }

        QQC2.TextField {
            id: cpfField
            placeholderText: "CPF (11 dígitos) ou CNPJ (14 dígitos)"
            inputMethodHints: Qt.ImhDigitsOnly
            Layout.fillWidth: true
        }

        // Alerta de CPF obrigatório
        Kirigami.InlineMessage {
            visible: root.totalCentavos > root.limiteCpfObrigatorioCentavos
            type: Kirigami.MessageType.Warning
            text: "CPF obrigatório para valores above R$ 500,00"
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Limpar"
                icon.name: "edit-clear"
                onClicked: cpfField.text = ""
            }
            Item { Layout.fillWidth: true }
        }
    }
}
