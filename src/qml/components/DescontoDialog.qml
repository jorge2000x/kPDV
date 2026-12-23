import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Desconto na venda. A regra (conversão, limite e autorização) fica no backend
// (calculosController -> domain/desconto.py). Aqui só se digita, mostra a prévia
// e confirma. O OK só habilita com entrada válida: o diálogo não fecha em silêncio.
Kirigami.Dialog {
    id: root

    property int subtotalCentavos: 0
    // Em produção é o calculosController; em testes de QML recebe um stub de mesmo contrato.
    property var calculos: (typeof calculosController !== "undefined") ? calculosController : null
    property var previa: ({ ok: false, erro: "", centavos: 0, percentual: 0, novoTotal: 0, exigeSupervisor: false })
    property int limitePercentual: calculos ? calculos.limiteDescontoGrandePercentual() : 10

    title: qsTr("Desconto")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 18
    modal: true

    // Contrato com a página: (centavos, 0) para desconto em R$; (0, percentual) para %.
    signal descontoConfirmado(int centavos, real percentual)

    function modoAtual() { return modoCombo.currentIndex === 0 ? "valor" : "percentual" }
    function textoAtual() { return modoCombo.currentIndex === 0 ? valorField.text : percentField.text }

    function atualizarPrevia() {
        if (!calculos) {
            previa = { ok: false, erro: "Cálculo indisponível", centavos: 0, percentual: 0, novoTotal: subtotalCentavos, exigeSupervisor: false }
            return
        }
        previa = calculos.validarDesconto(subtotalCentavos, modoAtual(), textoAtual())
    }

    function calcularNovoTotal() { return previa.novoTotal }

    onSubtotalCentavosChanged: atualizarPrevia()
    onOpened: atualizarPrevia()

    Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return root.previa.ok })

    onAccepted: {
        atualizarPrevia()
        if (!previa.ok) return
        if (modoCombo.currentIndex === 0) root.descontoConfirmado(previa.centavos, 0)
        else root.descontoConfirmado(0, previa.percentual)
    }

    onClosed: {
        valorField.text = ""
        percentField.text = ""
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.ComboBox {
            id: modoCombo
            objectName: "modoCombo"
            model: ["Desconto em R$", "Desconto em %"]
            Layout.fillWidth: true
            onCurrentIndexChanged: root.atualizarPrevia()
        }

        QQC2.TextField {
            id: valorField
            objectName: "valorField"
            visible: modoCombo.currentIndex === 0
            placeholderText: qsTr("Valor do desconto (R$)")
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
            onTextChanged: root.atualizarPrevia()
        }

        QQC2.TextField {
            id: percentField
            objectName: "percentField"
            visible: modoCombo.currentIndex === 1
            placeholderText: qsTr("Percentual (ex.: 10)")
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
            onTextChanged: root.atualizarPrevia()
        }

        // Atalhos de percentual
        RowLayout {
            visible: modoCombo.currentIndex === 1
            Layout.fillWidth: true
            Repeater {
                model: ["5%", "10%", "15%", "Zerar"]
                delegate: QQC2.Button {
                    text: modelData
                    onClicked: percentField.text = modelData === "Zerar" ? "0" : modelData.replace("%", "")
                }
            }
        }

        // Erro da entrada (vem do backend, não de regra local)
        QQC2.Label {
            visible: root.textoAtual().length > 0 && !root.previa.ok
            text: root.previa.erro
            color: Kirigami.Theme.negativeTextColor
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        Rectangle {
            Layout.fillWidth: true
            height: wrapDesc.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallRadius
            color: Kirigami.Theme.backgroundColor
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
                RowLayout {
                    id: wrapDesc
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                QQC2.Label { text: "Novo total:"; Layout.fillWidth: true }
                QQC2.Label {
                    text: root.calculos ? root.calculos.formatarBRL(root.previa.novoTotal) : ""
                    font.bold: true
                    color: Kirigami.Theme.highlightColor
                }
            }
        }

        Kirigami.InlineMessage {
            visible: root.previa.ok && root.previa.exigeSupervisor
            type: Kirigami.MessageType.Warning
            text: "Desconto acima de " + root.limitePercentual + "% exige autorização de supervisor"
            Layout.fillWidth: true
        }
    }
}
