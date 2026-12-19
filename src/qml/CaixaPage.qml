import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Caixa"

    function parseCentavos(texto) {
        var limpo = (texto || "").replace(/\./g, "").replace(",", ".").trim()
        var num = parseFloat(limpo)
        return isNaN(num) ? 0 : Math.round(num * 100)
    }

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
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

        // Indicador de caixa cego
        Kirigami.InlineMessage {
            visible: caixaController.caixaCegoAtivo && caixaController.turnoAberto
            type: Kirigami.MessageType.Warning
            text: "Modo Caixa Cego ativo — valores ocultos para seu perfil"
            Layout.fillWidth: true
        }

        // Blocco de abertura de turno (visível quando caixa fechado)
        Kirigami.Card {
            Layout.fillWidth: true
            visible: !caixaController.turnoAberto
            contentItem: ColumnLayout {
                QQC2.Label {
                    text: "Abrir turno de caixa"
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 1.2
                    Layout.alignment: Qt.AlignHCenter
                }
                QQC2.TextField {
                    id: fundoInicialField
                    placeholderText: "Fundo de troco inicial (R$)"
                    inputMethodHints: Qt.ImhFormattedNumbersOnly
                    Layout.fillWidth: true
                }
                QQC2.Button {
                    text: "Abrir Turno"
                    icon.name: "document-open"
                    highlighted: true
                    Layout.fillWidth: true
                    onClicked: {
                        var valor = page.parseCentavos(fundoInicialField.text)
                        caixaController.abrirTurno(valor)
                    }
                }
            }
        }

        // Status do turno
        Kirigami.Card {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                QQC2.Label {
                    text: caixaController.turnoAberto ? "Turno ABERTO" : "Turno FECHADO"
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 1.5
                    color: caixaController.turnoAberto
                        ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
                    Layout.alignment: Qt.AlignHCenter
                }

                QQC2.Label {
                    visible: caixaController.turnoAberto
                    text: "Dinheiro esperado: " + caixaController.dinheiroEsperadoTexto
                    font.pixelSize: Kirigami.Units.gridUnit * 1.2
                    Layout.alignment: Qt.AlignHCenter
                }
            }
        }

        // Resumo do turno
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto
            title: "Resumo do turno"

            FormCard.FormTextDelegate { text: "Vendas em dinheiro"; description: caixaController.vendasDinheiroTexto }
            FormCard.FormTextDelegate { text: "Vendas em cartão"; description: caixaController.vendasCartaoTexto }
            FormCard.FormTextDelegate { text: "Vendas em Pix"; description: caixaController.vendasPixTexto }
            FormCard.FormTextDelegate { text: "Dinheiro esperado em caixa"; description: caixaController.dinheiroEsperadoTexto }
        }

        // Ações de turno
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Movimentações"

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: "Sangria"
                    icon.name: "list-remove"
                    Layout.fillWidth: true
                    enabled: caixaController.turnoAberto
                    onClicked: sangriaDialog.open()
                }

                QQC2.Button {
                    text: "Suprimento"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    enabled: caixaController.turnoAberto
                    onClicked: suprimentoDialog.open()
                }

                QQC2.Button {
                    text: "Despesa"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    enabled: caixaController.turnoAberto
                    onClicked: despesaDialog.open()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: "Relatório X"
                    icon.name: "document-print"
                    Layout.fillWidth: true
                    enabled: caixaController.turnoAberto
                    onClicked: caixaController.imprimirRelatorioX()
                }

                QQC2.Button {
                    text: "Relatório Z"
                    icon.name: "document-print"
                    Layout.fillWidth: true
                    enabled: caixaController.turnoAberto
                    onClicked: caixaController.imprimirRelatorioZ(caixaController.turnoAtualId)
                }
            }
        }

        // Fechamento
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Fechamento"
            visible: caixaController.turnoAberto

            // Modo caixa cego: informar valor contado por forma
            Kirigami.InlineMessage {
                visible: caixaController.caixaCegoAtivo
                type: Kirigami.MessageType.Information
                text: "Caixa cego: informe o valor contado de cada forma de pagamento"
                Layout.fillWidth: true
            }

            FormCard.FormTextFieldDelegate {
                id: contadoDinheiroField
                label: "Dinheiro contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                visible: caixaController.caixaCegoAtivo
            }

            FormCard.FormTextFieldDelegate {
                id: contadoCartaoField
                label: "Cartão contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                visible: caixaController.caixaCegoAtivo
            }

            FormCard.FormTextFieldDelegate {
                id: contadoPixField
                label: "Pix contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                visible: caixaController.caixaCegoAtivo
            }

            FormCard.FormTextFieldDelegate {
                id: contadoVrField
                label: "VR contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                visible: caixaController.caixaCegoAtivo
            }

            // Modo normal: apenas dinheiro contado
            FormCard.FormTextFieldDelegate {
                id: contadosField
                label: "Dinheiro contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                visible: !caixaController.caixaCegoAtivo
            }

            FormCard.FormTextFieldDelegate {
                id: obsField
                label: "Observação (obrigatória se diferença ≠ 0)"
                placeholderText: "Justificativa da diferença"
            }

            QQC2.Button {
                Layout.fillWidth: true
                text: caixaController.caixaCegoAtivo ? "Fechar turno (conferência por forma)" : "Fechar turno"
                icon.name: "dialog-ok"
                highlighted: true
                onClicked: {
                    var obs = obsField.text
                    if (caixaController.caixaCegoAtivo) {
                        // Modo caixa cego: envia formas individually
                        var formas = []
                        var totalInformado = 0
                        var totalEsperado = 0
                        ;[
                            {forma: "dinheiro", field: contadoDinheiroField, esperado: caixaController.vendasDinheiro},
                            {forma: "cartao", field: contadoCartaoField, esperado: caixaController.vendasCartao},
                            {forma: "pix", field: contadoPixField, esperado: caixaController.vendasPix},
                            {forma: "vr", field: contadoVrField, esperado: caixaController.vendasVr}
                        ].forEach(function(item) {
                            var informado = page.parseCentavos(item.field.text)
                            formas.push({
                                forma: item.forma,
                                esperado: item.esperado,
                                informado: informado
                            })
                            totalInformado += informado
                            totalEsperado += item.esperado
                        })
                        var diferenca = totalInformado - totalEsperado
                        if (diferenca !== 0 && obs.trim().length < 5) {
                            erroMsg.text = "Observação obrigatória quando há diferença de caixa."
                            erroMsg.visible = true
                            return
                        }
                        erroMsg.visible = false
                        if (caixaController.turnoAtualId) {
                            caixaController.fecharTurnoComFormas(
                                caixaController.turnoAtualId, formas, obs
                            )
                        }
                    } else {
                        // Modo normal
                        var valor = page.parseCentavos(contadosField.text)
                        var esperado = caixaController.dinheiroEsperado
                        var diferenca = valor - esperado
                        if (diferenca !== 0 && obs.trim().length < 5) {
                            erroMsg.text = "Observação obrigatória quando há diferença de caixa."
                            erroMsg.visible = true
                            return
                        }
                        erroMsg.visible = false
                        if (caixaController.turnoAtualId) {
                            caixaController.fecharTurno(
                                caixaController.turnoAtualId, valor, obs
                            )
                        }
                    }
                }
            }
        }
    }

    // Dialog de sangria
    QQC2.Dialog {
        id: sangriaDialog
        title: "Registrar sangria"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var valor = page.parseCentavos(valorSangria.text)
            if (caixaController.turnoAtualId && valor > 0) {
                caixaController.registrarSangria(
                    caixaController.turnoAtualId, valor, motivoSangria.text
                )
            }
        }

        ColumnLayout {
            QQC2.TextField { id: valorSangria; placeholderText: "Valor (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: motivoSangria; placeholderText: "Motivo"; Layout.fillWidth: true }
        }
    }

    // Dialog de suprimento
    QQC2.Dialog {
        id: suprimentoDialog
        title: "Registrar suprimento"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var valor = page.parseCentavos(valorSuprimento.text)
            if (caixaController.turnoAtualId && valor > 0) {
                caixaController.registrarSuprimento(
                    caixaController.turnoAtualId, valor, motivoSuprimento.text
                )
            }
        }

        ColumnLayout {
            QQC2.TextField { id: valorSuprimento; placeholderText: "Valor (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: motivoSuprimento; placeholderText: "Motivo"; Layout.fillWidth: true }
        }
    }

    // Dialog de despesa
    QQC2.Dialog {
        id: despesaDialog
        title: "Registrar despesa"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var valor = page.parseCentavos(valorDespesa.text)
            if (caixaController.turnoAtualId && valor > 0) {
                caixaController.registrarDespesa(
                    categoriaCombo.currentText, valor, descricaoDespesa.text
                )
            }
        }

        ColumnLayout {
            QQC2.ComboBox {
                id: categoriaCombo
                model: ["fornecedor", "gas", "frete", "limpeza", "outros"]
                Layout.fillWidth: true
            }
            QQC2.TextField { id: valorDespesa; placeholderText: "Valor (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: descricaoDespesa; placeholderText: "Descrição"; Layout.fillWidth: true }
        }
    }

    Connections {
        target: caixaController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) {
            sucessoMsg.text = msg
            sucessoMsg.visible = true
        }
    }
}
