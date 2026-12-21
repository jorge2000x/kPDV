import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// CPF/CNPJ na nota. Os dígitos verificadores são conferidos pelo backend; acima do
// limite de valor o documento é obrigatório. O OK só habilita com entrada válida.
Kirigami.Dialog {
    id: root

    property int totalCentavos: 0
    property int limiteCpfObrigatorioCentavos: 50000
    property string clienteCadastrado: ""

    readonly property string documento: cpfField.text.trim()
    readonly property bool obrigatorio: totalCentavos > limiteCpfObrigatorioCentavos
    readonly property string erroAtual: {
        if (documento.length === 0) {
            return obrigatorio
                ? "CPF ou CNPJ obrigatório para valores acima de " + calculosController.formatarBRL(limiteCpfObrigatorioCentavos)
                : ""
        }
        return calculosController.documentoValido(documento) ? "" : "CPF ou CNPJ inválido"
    }

    title: qsTr("CPF/CNPJ na nota")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    signal cpfConfirmado(string cpfCnpj)

    onOpened: {
        limiteCpfObrigatorioCentavos = calculosController.limiteCpfCentavos()
        cpfField.forceActiveFocus()
    }

    Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return root.erroAtual === "" })

    onAccepted: {
        if (root.erroAtual !== "") return
        root.cpfConfirmado(root.documento)
        cpfField.text = ""
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: qsTr("Informe o CPF ou CNPJ do cliente para a nota fiscal:")
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }

        QQC2.TextField {
            id: cpfField
            placeholderText: qsTr("CPF (11 dígitos) ou CNPJ (14 dígitos)")
            inputMethodHints: Qt.ImhDigitsOnly
            Layout.fillWidth: true
            onTextChanged: {
                var digitos = text.replace(/\D/g, "")
                root.clienteCadastrado = ""
                if (digitos.length === 11 || digitos.length === 14) {
                    var cliente = clientController.buscarCliente(digitos)
                    if (cliente) root.clienteCadastrado = cliente.nome
                }
            }
        }

        QQC2.Label {
            visible: root.clienteCadastrado.length > 0
            text: qsTr("Cliente cadastrado: ") + root.clienteCadastrado
            color: Kirigami.Theme.positiveTextColor
            Layout.fillWidth: true
        }

        // Só erro de documento digitado: "obrigatório" já aparece no InlineMessage abaixo.
        QQC2.Label {
            visible: root.documento.length > 0 && root.erroAtual !== ""
            text: root.erroAtual
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        Kirigami.InlineMessage {
            visible: root.obrigatorio
            type: Kirigami.MessageType.Warning
            text: "CPF obrigatório para valores acima de " + calculosController.formatarBRL(root.limiteCpfObrigatorioCentavos)
            Layout.fillWidth: true
        }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: qsTr("Limpar")
                icon.name: "edit-clear"
                onClicked: cpfField.text = ""
            }
            Item { Layout.fillWidth: true }
        }
    }
}
