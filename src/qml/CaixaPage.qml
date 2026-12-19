import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: "Caixa"

    property var extrato: []
    property var historico: []

    function carregarExtrato() {
        if (caixaController.turnoAtualId) {
            extrato = caixaController.listarExtrato(caixaController.turnoAtualId)
        }
    }

    function carregarHistorico() {
        historico = caixaController.listarHistoricoTurnos()
    }

    function parseCentavos(texto) {
        var limpo = (texto || "").replace(/\./g, "").replace(",", ".").trim()
        var num = parseFloat(limpo)
        return isNaN(num) ? 0 : Math.round(num * 100)
    }

    function formatarBRL(centavos) {
        var v = (Number(centavos || 0) / 100).toFixed(2).replace(".", ",")
        return "R$ " + v.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    Component.onCompleted: {
        page.carregarHistorico()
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

        // ─── Banner caixa cego ───
        Kirigami.InlineMessage {
            visible: caixaController.caixaCegoAtivo && caixaController.turnoAberto
            type: Kirigami.MessageType.Warning
            text: "Modo Caixa Cego ativo — valores ocultos para seu perfil"
            Layout.fillWidth: true
        }

        // ─── Bloco de abertura de turno ───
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
                        fundoInicialField.text = ""
                    }
                }
            }
        }

        // ─── Status do turno ───
        Kirigami.Card {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto
            contentItem: ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label {
                        text: "Turno ABERTO #" + caixaController.turnoAtualId
                        font.bold: true
                        font.pixelSize: Kirigami.Units.gridUnit * 1.3
                        color: Kirigami.Theme.positiveTextColor
                        Layout.fillWidth: true
                    }
                    Kirigami.InlineMessage {
                        visible: caixaController.caixaCegoAtivo
                        type: Kirigami.MessageType.Warning
                        text: "CEGO"
                    }
                }

                // Resumo — SO VISÍVEL SE PODE VER ESPERADO
                FormCard.FormCard {
                    Layout.fillWidth: true
                    visible: caixaController.podeVerEsperado
                    title: "Resumo do turno"

                    FormCard.FormTextDelegate { text: "Vendas em dinheiro"; description: caixaController.vendasDinheiroTexto }
                    FormCard.FormTextDelegate { text: "Vendas em cartão"; description: caixaController.vendasCartaoTexto }
                    FormCard.FormTextDelegate { text: "Vendas em Pix"; description: caixaController.vendasPixTexto }
                    FormCard.FormTextDelegate { text: "Vendas em VR"; description: caixaController.vendasVrTexto }
                    FormCard.FormTextDelegate { text: "Dinheiro esperado em caixa"; description: caixaController.dinheiroEsperadoTexto }
                }

                // Mensaje quando caixa cego
                Kirigami.InlineMessage {
                    visible: !caixaController.podeVerEsperado
                    type: Kirigami.MessageType.Information
                    text: "Valores ocultos. Informe a contagem ao fechar o turno."
                    Layout.fillWidth: true
                }
            }
        }

        // ─── Ações rápidas ───
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto
            title: "Movimentações"

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: "Sangria"
                    icon.name: "list-remove"
                    Layout.fillWidth: true
                    onClicked: {
                        valorSangria.text = ""
                        motivoSangria.text = ""
                        sangriaDialog.open()
                    }
                }

                QQC2.Button {
                    text: "Suprimento"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        valorSuprimento.text = ""
                        motivoSuprimento.text = ""
                        suprimentoDialog.open()
                    }
                }

                QQC2.Button {
                    text: "Despesa"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        valorDespesa.text = ""
                        descricaoDespesa.text = ""
                        despesaDialog.open()
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: "Leitura X"
                    icon.name: "document-print"
                    Layout.fillWidth: true
                    onClicked: caixaController.imprimirRelatorioX()
                }

                QQC2.Button {
                    text: "Contar cédulas"
                    icon.name: "cash"
                    Layout.fillWidth: true
                    onClicked: contagemDialog.open()
                }
            }
        }

        // ─── Fechamento de turno ───
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Fechamento"
            visible: caixaController.turnoAberto

            Kirigami.InlineMessage {
                visible: caixaController.caixaCegoAtivo
                type: Kirigami.MessageType.Information
                text: "Caixa cego: informe o valor contado de cada forma. O sistema calculará a diferença."
                Layout.fillWidth: true
            }

            // Campos por forma (sempre visíveis — operador informa contato)
            FormCard.FormTextFieldDelegate {
                id: contadoDinheiroField
                label: "Dinheiro contado (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoCreditoField
                label: "Crédito contato (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoDebitoField
                label: "Débito contato (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoPixField
                label: "Pix contato (R$)"
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoVrField
                label: "VR contato (R$)"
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
                text: "Fechar turno (conferência por forma)"
                icon.name: "dialog-ok"
                highlighted: true
                onClicked: {
                    var formas = []
                    ;[
                        {forma: "dinheiro", field: contadoDinheiroField},
                        {forma: "credito", field: contadoCreditoField},
                        {forma: "debito", field: contadoDebitoField},
                        {forma: "pix", field: contadoPixField},
                        {forma: "vr", field: contadoVrField}
                    ].forEach(function(item) {
                        var informado = page.parseCentavos(item.field.text)
                        formas.push({ forma: item.forma, informado: informado })
                    })
                    var obs = obsField.text
                    // Validação de observação é feita no backend
                    if (caixaController.turnoAtualId) {
                        caixaController.fecharTurnoComFormas(
                            caixaController.turnoAtualId, formas, obs
                        )
                        // Limpa campos
                        contadoDinheiroField.text = ""
                        contadoCreditoField.text = ""
                        contadoDebitoField.text = ""
                        contadoPixField.text = ""
                        contadoVrField.text = ""
                        obsField.text = ""
                    }
                }
            }
        }
        // ─── Extrato do turno ───
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto
            title: "Extrato do turno"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.extrato
                clip: true
                delegate: RowLayout {
                    QQC2.Label {
                        text: modelData.data
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                        font.pixelSize: Kirigami.Units.gridUnit * 0.8
                        color: Kirigami.Theme.disabledTextColor
                    }
                    QQC2.Label {
                        text: modelData.sinal + " " + modelData.tipo
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                        font.bold: true
                        color: modelData.sinal === "+" ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
                    }
                    QQC2.Label {
                        text: modelData.descricao
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                    }
                    QQC2.Label {
                        text: page.formatarBRL(modelData.valor)
                        Layout.alignment: Qt.AlignRight
                        font.bold: true
                    }
                }
            }

            QQC2.Button {
                text: "Atualizar extrato"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarExtrato()
            }
        }

        // ─── Histórico de turnos ───
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Últimos turnos fechados"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.historico
                clip: true
                delegate: RowLayout {
                    QQC2.Label {
                        text: "#" + modelData.id
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                        font.bold: true
                    }
                    QQC2.Label {
                        text: modelData.fechado_em
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                        font.pixelSize: Kirigami.Units.gridUnit * 0.8
                    }
                    QQC2.Label {
                        text: modelData.operador
                        Layout.fillWidth: true
                    }
                    QQC2.Label {
                        text: (modelData.diferenca_centavos >= 0 ? "+" : "") + page.formatarBRL(modelData.diferenca_centavos)
                        Layout.alignment: Qt.AlignRight
                        font.bold: true
                        color: modelData.diferenca_centavos === 0
                            ? Kirigami.Theme.textColor
                            : Kirigami.Theme.negativeTextColor
                    }
                    QQC2.Button {
                        text: "Z"
                        icon.name: "document-print"
                        onClicked: caixaController.imprimirRelatorioZ(modelData.id)
                    }
                }
            }

            QQC2.Button {
                text: "Atualizar histórico"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarHistorico()
            }
        }
    }
    QQC2.Dialog {
        id: contagemDialog
        title: "Contagem de cédulas e moedas"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 20

        property var valores: [200, 100, 50, 20, 10, 5, 2, 1, 0.50, 0.25, 0.10, 0.05]

        function calcularTotal() {
            var total = 0
            for (var i = 0; i < valores.length; i++) {
                var field = countdownFields.children[i]
                if (field) {
                    var qtd = parseInt(field.text) || 0
                    total += qtd * Math.round(valores[i] * 100)
                }
            }
            return total
        }

        onAccepted: {
            var total = calcularTotal()
            contadoDinheiroField.text = (total / 100).toFixed(2).replace(".", ",")
        }

        ColumnLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Quantidade de cada cédula/moeda:"; font.bold: true }

            GridLayout {
                columns: 3
                Layout.fillWidth: true
                Repeater {
                    model: contagemDialog.valores
                    delegate: RowLayout {
                        QQC2.Label {
                            text: "R$ " + modelData.toFixed(2).replace(".", ",")
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                        }
                        QQC2.TextField {
                            property var countdownField: true
                            placeholderText: "0"
                            inputMethodHints: Qt.ImhDigitsOnly
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                        }
                    }
                }
            }

            Kirigami.Separator { Layout.fillWidth: true }

            QQC2.Label {
                text: "Total contado: " + page.formatarBRL(contagemDialog.calcularTotal())
                font.bold: true
                font.pixelSize: Kirigami.Units.gridUnit * 1.2
                color: Kirigami.Theme.highlightColor
            }
        }
    }

    // ─── Diálogo de sangria ───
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

    // ─── Diálogo de suprimento ───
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

    // ─── Diálogo de despesa ───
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
            page.carregarExtrato()
            page.carregarHistorico()
        }
        function onTurnoAlterado() {
            page.carregarExtrato()
        }
    }
}
