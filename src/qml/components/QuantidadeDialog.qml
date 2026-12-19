import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

QQC2.Dialog {
    id: root

    property string produtoNome: ""
    property string unidade: "UN"
    property bool modoDecimal: false  // true para KG
    property int rowAlvo: -1  // -1 = multiplicador global, >=0 = linha do carrinho

    title: "Quantidade"
    standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
    width: Kirigami.Units.gridUnit * 14
    modal: true

    signal quantidadeConfirmada(real quantidade)

    onAccepted: {
        var valor = parseFloat(qtdField.text.replace(",", "."))
        if (!isNaN(valor) && valor > 0) {
            root.quantidadeConfirmada(valor)
            qtdField.text = ""
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: root.produtoNome
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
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
            placeholderText: root.modoDecimal ? "0,000" : "1"
            inputMethodHints: root.modoDecimal
                ? Qt.ImhFormattedNumbersOnly : Qt.ImhDigitsOnly
            Layout.fillWidth: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 8
            Layout.alignment: Qt.AlignHCenter
            font.pixelSize: Kirigami.Units.gridUnit * 2
            horizontalAlignment: Text.AlignHCenter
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
