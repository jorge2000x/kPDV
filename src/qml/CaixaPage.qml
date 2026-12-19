import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Caixa"

    property var caixaController: null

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

        // Blocco de abertura de turno (visível quando caixa fechado)
        Kirigami.Card {
            Layout.fillWidth: true
            visible: !(page.caixaController && page.caixaController.turnoAberto)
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
                        var texto = fundoInicialField.text.replace(/\./g, "").replace(",", ".")
                        var valor = Math.round(parseFloat(texto || "0") * 100)
                        if (page.caixaController) {
                            page.caixaController.abrirTurno(0, valor)
                        }
                    }
                }
            }
        }

        // Status do turno
        Kirigami.Card {
            Layout.fillWidth: true
            contentItem: ColumnLayout {
                QQC2.Label {
                    text: page.caixaController && page.caixaController.turnoAberto ? "Turno ABERTO" : "Turno FECHADO"
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 1.5
                    color: page.caixaController && page.caixaController.turnoAberto
                        ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
                    Layout.alignment: Qt.AlignHCenter
                }

                QQC2.Label {
                    visible: page.caixaController && page.caixaController.turnoAberto
                    text: "Dinheiro esperado: " + (page.caixaController ? page.caixaController.dinheiroEsperadoTexto : "R$ 0,00")
                    font.pixelSize: Kirigami.Units.gridUnit * 1.2
                    Layout.alignment: Qt.AlignHCenter
                }
            }
        }

        // Resumo do turno
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: page.caixaController && page.caixaController.turnoAberto
            title: "Resumo do turno"

            FormCard.FormTextDelegate { text: "Vendas em dinheiro"; description: page.caixaController ? page.caixaController.vendasDinheiroTexto : "" }
            FormCard.FormTextDelegate { text: "Vendas em cartão"; description: page.caixaController ? page.caixaController.vendasCartaoTexto : "" }
            FormCard.FormTextDelegate { text: "Vendas em Pix"; description: page.caixaController ? page.caixaController.vendasPixTexto : "" }
            FormCard.FormTextDelegate { text: "Dinheiro esperado em caixa"; description: page.caixaController ? page.caixaController.dinheiroEsperadoTexto : "" }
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
                    enabled: page.caixaController && page.caixaController.turnoAberto
                    onClicked: sangriaDialog.open()
                }

                QQC2.Button {
                    text: "Suprimento"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    enabled: page.caixaController && page.caixaController.turnoAberto
                    onClicked: suprimentoDialog.open()
                }
            }
        }

        // Fechamento
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Fechamento"
            visible: page.caixaController && page.caixaController.turnoAberto

            FormCard.FormTextFieldDelegate {
                id: contadosField
                label: "Dinheiro contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: obsField
                label: "Observação (obrigatória se diferença ≠ 0)"
                placeholderText: "Justificativa da diferença"
            }

            QQC2.Button {
                Layout.fillWidth: true
                text: "Fechar turno"
                icon.name: "dialog-ok"
                highlighted: true
                onClicked: {
                    var texto = contadosField.text.replace(".", "").replace(",", ".")
                    var valor = Math.round(parseFloat(texto || "0") * 100)
                    if (page.caixaController && page.caixaController.turnoAtualId) {
                        page.caixaController.fecharTurno(
                            page.caixaController.turnoAtualId, 1, valor, obsField.text
                        )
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
            var texto = valorSangria.text.replace(".", "").replace(",", ".")
            var valor = Math.round(parseFloat(texto || "0") * 100)
            if (page.caixaController && page.caixaController.turnoAtualId && valor > 0) {
                page.caixaController.registrarSangria(
                    page.caixaController.turnoAtualId, valor, motivoSangria.text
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
            var texto = valorSuprimento.text.replace(".", "").replace(",", ".")
            var valor = Math.round(parseFloat(texto || "0") * 100)
            if (page.caixaController && page.caixaController.turnoAtualId && valor > 0) {
                page.caixaController.registrarSuprimento(
                    page.caixaController.turnoAtualId, valor, motivoSuprimento.text
                )
            }
        }

        ColumnLayout {
            QQC2.TextField { id: valorSuprimento; placeholderText: "Valor (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: motivoSuprimento; placeholderText: "Motivo"; Layout.fillWidth: true }
        }
    }
}
