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

    // Parser monetário brasileiro (suporta múltiplos pontos de milhar)
    function parseCentavos(texto) {
        var limpo = (texto || "").replace(/\./g, "").replace(",", ".").trim()
        var num = parseFloat(limpo)
        return isNaN(num) ? 0 : Math.round(num * 100)
    }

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
        erroMsg.visible = false
        if (page.pdvController) page.pdvController.fecharEEmitir(page.pagamentos)
    }

    // Reset ao abrir nova venda
    onPedidosChanged: {
        if (page.carrinhoModel && page.carrinhoModel.pedidoId !== undefined) {
            // Limpa estado quando muda de pedido
        }
    }

    Component.onCompleted: {
        page.pagamentos = []
        erroMsg.visible = false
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
                QQC2.Label {
                    text: "Total a pagar"
                    Layout.alignment: Qt.AlignHCenter
                }
                QQC2.Label {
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
                    var valor = page.parseCentavos(text)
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

                delegate: Kirigami.Card {
                    width: pagList.width
                    contentItem: ColumnLayout {
                        RowLayout {
                            QQC2.Label { text: modelData.forma; Layout.fillWidth: true; font.bold: true }
                            QQC2.Label { text: (modelData.valor / 100).toFixed(2); Layout.alignment: Qt.AlignRight }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                onClicked: {
                                    var copia = page.pagamentos.slice()
                                    copia.splice(index, 1)
                                    page.pagamentos = copia
                                }
                            }
                        }
                        // Campos de cartão/Pix
                        RowLayout {
                            visible: modelData.forma === "credito" || modelData.forma === "debito" || modelData.forma === "pix"
                            QQC2.Label { text: "Bandeira:"; font.pixelSize: Kirigami.Units.gridUnit * 0.8 }
                            QQC2.Label { text: modelData.bandeira || "—"; font.pixelSize: Kirigami.Units.gridUnit * 0.8; color: Kirigami.Theme.disabledTextColor }
                            QQC2.Label { text: "Aut:"; font.pixelSize: Kirigami.Units.gridUnit * 0.8 }
                            QQC2.Label { text: modelData.autorizacao || "—"; font.pixelSize: Kirigami.Units.gridUnit * 0.8; color: Kirigami.Theme.disabledTextColor }
                        }
                        QQC2.Label {
                            visible: modelData.troco > 0
                            text: "Troco: R$ " + (modelData.troco / 100).toFixed(2)
                            font.pixelSize: Kirigami.Units.gridUnit * 0.8
                            color: Kirigami.Theme.positiveTextColor
                        }
                    }
                }
            }

            // Divisão de conta
            RowLayout {
                Layout.fillWidth: true
                QQC2.Label { text: "Dividir conta entre:" }
                QQC2.SpinBox {
                    id: pessoasSpin
                    from: 1; to: 20; value: 1
                    editable: true
                }
                QQC2.Button {
                    text: "Calcular"
                    icon.name: "view-list-text"
                    onClicked: {
                        if (!page.carrinhoModel) return
                        var total = page.carrinhoModel.totalCentavos
                        var n = pessoasSpin.value
                        var base = Math.floor(total / n)
                        var resto = total % n
                        var copia = []
                        for (var i = 0; i < n; i++) {
                            var valor = base + (i < resto ? 1 : 0)
                            copia.push({ forma: "dinheiro", valor: valor })
                        }
                        page.pagamentos = copia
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

                // Campos de cartão/Pix (visíveis conforme forma)
                QQC2.TextField {
                    id: bandeiraField
                    placeholderText: "Bandeira"
                    visible: formaCombo.currentIndex >= 1 && formaCombo.currentIndex <= 3
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                }

                QQC2.TextField {
                    id: autField
                    placeholderText: "Autorização"
                    visible: formaCombo.currentIndex >= 1 && formaCombo.currentIndex <= 3
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                }

                QQC2.Button {
                    text: "Adicionar"
                    icon.name: "list-add"
                    onClicked: {
                        var formas = ["dinheiro", "pix", "credito", "debito", "vr"]
                        var valor = page.parseCentavos(valorField.text)
                        if (valor > 0) {
                            var copia = page.pagamentos.slice()
                            copia.push({
                                forma: formas[formaCombo.currentIndex],
                                valor: valor,
                                bandeira: bandeiraField.visible ? bandeiraField.text : "",
                                autorizacao: autField.visible ? autField.text : "",
                                troco: 0
                            })
                            page.pagamentos = copia
                            valorField.text = ""
                            bandeiraField.text = ""
                            autField.text = ""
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
