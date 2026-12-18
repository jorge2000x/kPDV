import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Fechamento"

    property var carrinhoModel: null
    property var pdvController: null
    property var configController: null

    property var pagamentos: []

    function fecharEEmitir() {
        if (!page.carrinhoModel) return
        var total = page.carrinhoModel.totalCentavos
        var somado = 0
        for (var i = 0; i < page.pagamentos.length; i++) {
            somado += page.pagamentos[i].valor
        }
        if (somado < total) {
            erroMsg.text = "Pagamento insuficiente. Restante: R$ " + ((total - somado) / 100).toFixed(2)
            erroMsg.visible = true
            return
        }
        if (page.pdvController) page.pdvController.fecharEEmitir()
    }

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

        // Resumo do total
        Kirigami.Card {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                Label {
                    text: "Total a pagar"
                    Layout.alignment: Qt.AlignHCenter
                }
                Label {
                    text: page.carrinhoModel ? page.carrinhoModel.totalTexto : "R$ 0,00"
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 2.5
                    color: Kirigami.Theme.highlightColor
                    Layout.alignment: Qt.AlignHCenter
                }
            }
        }

        // Taxa de serviço e desconto
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Ajustes"

            FormCard.FormSwitchDelegate {
                text: "Taxa de serviço (10%)"
                checked: page.carrinhoModel && page.carrinhoModel.taxaServicoCentavos > 0
                onToggled: {
                    if (page.carrinhoModel) page.carrinhoModel.alternarTaxaServico(checked)
                }
            }

            FormCard.FormTextFieldDelegate {
                id: descontoField
                label: "Desconto total (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                onAccepted: {
                    var valor = 0
                    var texto = text.replace(".", "").replace(",", ".")
                    if (texto) valor = Math.round(parseFloat(texto) * 100)
                    if (page.carrinhoModel) page.carrinhoModel.definirDescontoTotal(valor)
                }
            }
        }

        // CPF na nota
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Consumidor"

            FormCard.FormTextFieldDelegate {
                id: cpfField
                label: "CPF/CNPJ na nota"
                placeholderText: "Opcional (obrigatório acima de R$ 500)"
                inputMethodHints: Qt.ImhDigitsOnly
                onAccepted: {
                    if (page.pdvController) page.pdvController.definirCpf(text)
                }
            }
        }

        // Pagamentos
        FormCard.FormCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            title: "Pagamentos"

            ListView {
                id: pagList
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.pagamentos
                clip: true

                delegate: RowLayout {
                    width: pagList.width
                    Label { text: modelData.forma; Layout.fillWidth: true }
                    Label { text: (modelData.valor / 100).toFixed(2); Layout.alignment: Qt.AlignRight }
                    QQC2.ToolButton {
                        icon.name: "edit-delete"
                        onClicked: page.pagamentos.splice(index, 1)
                    }
                }
            }

            // Adicionar pagamento
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.ComboBox {
                    id: formaCombo
                    model: ["Dinheiro", "Pix", "Crédito", "Débito", "VR"]
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                }

                QQC2.TextField {
                    id: valorField
                    placeholderText: "Valor (R$)"
                    inputMethodHints: Qt.ImhFormattedNumbersOnly
                    Layout.fillWidth: true
                }

                QQC2.Button {
                    text: "Adicionar"
                    icon.name: "list-add"
                    onClicked: {
                        var formas = ["dinheiro", "pix", "credito", "debito", "vr"]
                        var texto = valorField.text.replace(".", "").replace(",", ".")
                        var valor = Math.round(parseFloat(texto || "0") * 100)
                        if (valor > 0) {
                            page.pagamentos.push({ forma: formas[formaCombo.currentIndex], valor: valor })
                            page.pagamentos = page.pagamentos // trigger update
                            valorField.text = ""
                        }
                    }
                }
            }
        }

        // Botão principal
        QQC2.Button {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            text: "Fechar e Emitir NFC-e (F9)"
            icon.name: "document-send"
            highlighted: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
            onClicked: page.fecharEEmitir()
        }
    }
}
