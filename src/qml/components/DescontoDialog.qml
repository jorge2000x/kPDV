import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property int subtotalCentavos: 0
    property int descontoGrandePercentual: 10

    title: "Desconto"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    signal descontoConfirmado(int centavos, real percentual)

    function calcularNovoTotal() {
        var modo = modoCombo.currentIndex
        var valor = 0
        if (modo === 0) {  // R$
            var txt = valorField.text.replace(/\./g, "").replace(",", ".")
            valor = Math.round((parseFloat(txt) || 0) * 100)
        } else {  // %
            var pct = parseFloat(percentField.text.replace(",", ".")) || 0
            valor = Math.round(root.subtotalCentavos * pct / 100)
        }
        return root.subtotalCentavos - valor
    }

    onAccepted: {
        var modo = modoCombo.currentIndex
        if (modo === 0) {
            var txt = valorField.text.replace(/\./g, "").replace(",", ".")
            var centavos = Math.round((parseFloat(txt) || 0) * 100)
            if (centavos > 0 && centavos <= root.subtotalCentavos) {
                root.descontoConfirmado(centavos, 0)
            }
        } else {
            var pct = parseFloat(percentField.text.replace(",", ".")) || 0
            if (pct > 0 && pct <= 100) {
                root.descontoConfirmado(0, pct)
            }
        }
        valorField.text = ""
        percentField.text = ""
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        // Seletor de modo
        QQC2.ComboBox {
            id: modoCombo
            objectName: "modoCombo"
            model: ["Desconto em R$", "Desconto em %"]
            Layout.fillWidth: true
        }

        // Campo de valor (R$)
        QQC2.TextField {
            id: valorField
            objectName: "valorField"
            visible: modoCombo.currentIndex === 0
            placeholderText: "Valor do desconto (R$)"
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
        }

        // Campo de percentual
        QQC2.TextField {
            id: percentField
            objectName: "percentField"
            visible: modoCombo.currentIndex === 1
            placeholderText: "Percentual (ex.: 10)"
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
        }

        // Chips de atalho
        RowLayout {
            visible: modoCombo.currentIndex === 1
            Layout.fillWidth: true
            Repeater {
                model: ["5%", "10%", "15%", "Zerar"]
                delegate: QQC2.Button {
                    text: modelData
                    onClicked: {
                        if (modelData === "Zerar") {
                            percentField.text = "0"
                        } else {
                            percentField.text = modelData.replace("%", "")
                        }
                    }
                }
            }
        }

        // Prévia do novo total
        Kirigami.Card {
            Layout.fillWidth: true
            contentItem: RowLayout {
                QQC2.Label { text: "Novo total:"; Layout.fillWidth: true }
                QQC2.Label {
                    text: "R$ " + (calcularNovoTotal() / 100).toFixed(2).replace(".", ",")
                    font.bold: true
                    color: Kirigami.Theme.highlightColor
                }
            }
        }

        // Alerta de desconto grande
        Kirigami.InlineMessage {
            visible: modoCombo.currentIndex === 1 &&
                     (parseFloat(percentField.text.replace(",", ".")) || 0) > root.descontoGrandePercentual
            type: Kirigami.MessageType.Warning
            text: "Desconto acima de " + root.descontoGrandePercentual + "% exige autorização de supervisor"
            Layout.fillWidth: true
        }
    }
}
