import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property string produtoNome: ""
    property string unidade: "UN"
    property bool modoDecimal: false  // true para KG
    property int rowAlvo: -1  // -1 = multiplicador global, >=0 = linha do carrinho

    title: qsTr("Quantidade")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 14
    modal: true

    signal quantidadeConfirmada(real quantidade)

    // Quantidade (não é dinheiro): parseFloat basta. OK só habilita com valor > 0,
    // para o diálogo não fechar e descartar a entrada.
    // Formato estrito: dígitos com no máximo uma vírgula/ponto. "1,2,3" é inválido
    // (antes parseFloat lia "1,2" e confirmava a quantidade errada sem aviso).
    readonly property bool formatoValido: /^\d+([.,]\d{1,3})?$/.test(qtdField.text.trim())
    readonly property real quantidadeDigitada: formatoValido ? parseFloat(qtdField.text.trim().replace(",", ".")) : NaN
    readonly property bool quantidadeValida: formatoValido && quantidadeDigitada > 0
    Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return root.quantidadeValida })

    onAccepted: {
        if (!quantidadeValida) return
        root.quantidadeConfirmada(quantidadeDigitada)
    }

    // Cancelar também limpa a entrada: ao reabrir não aparece a quantidade antiga.
    onClosed: qtdField.text = ""

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: root.produtoNome
            font.bold: true
            Layout.alignment: Qt.AlignHCenter
        }

        QQC2.Label {
            text: root.modoDecimal
                ? "Digite o peso em " + root.unidade + " (ex.: 0,350)"
                : "Digite a quantidade"
            Layout.alignment: Qt.AlignHCenter
            color: Kirigami.Theme.disabledTextColor
        }

        QQC2.TextField {
            id: qtdField
            objectName: "qtdField"
            placeholderText: root.modoDecimal ? "0,000" : "1"
            inputMethodHints: root.modoDecimal
                ? Qt.ImhFormattedNumbersOnly : Qt.ImhDigitsOnly
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 8
            Layout.alignment: Qt.AlignHCenter
            horizontalAlignment: Text.AlignHCenter
        }

        QQC2.Label {
            visible: qtdField.text.length > 0 && !root.quantidadeValida
            text: qsTr("Informe uma quantidade maior que zero (use vírgula para frações, ex.: 0,5).")
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
        }

        // Frações rápidas (porção ½/¼ — M2/F-004)
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Kirigami.Units.smallSpacing
            QQC2.Button {
                text: "½"
                Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                onClicked: qtdField.text = "0,5"
            }
            QQC2.Button {
                text: "¼"
                Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                onClicked: qtdField.text = "0,25"
            }
            QQC2.Button {
                text: "1"
                Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                onClicked: qtdField.text = "1"
            }
        }

        // Teclado numérico rápido
        GridLayout {
            columns: 3
            Layout.alignment: Qt.AlignHCenter
            Repeater {
                model: ["7", "8", "9", "4", "5", "6", "1", "2", "3", "0", ",", "⌫"]
                delegate: QQC2.Button {
                    text: modelData
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                    Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
                    onClicked: {
                        if (modelData === "⌫") {
                            qtdField.text = qtdField.text.slice(0, -1)
                        } else {
                            qtdField.text += modelData
                        }
                    }
                }
            }
        }
    }
}
