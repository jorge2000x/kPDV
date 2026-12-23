import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: qsTr("Caixa")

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
        return calculosController.parseDinheiro(texto)
    }

    function formatarBRL(centavos) {
        return calculosController.formatarBRL(centavos)
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: {
        page.carregarHistorico()
    }

    // ─── Header: alertas persistentes ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: caixaController.caixaCegoAtivo && caixaController.turnoAberto
            type: Kirigami.MessageType.Warning
            text: qsTr("Modo Caixa Cego ativo — valores ocultos para seu perfil")
            Layout.fillWidth: true
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // ─── Bloco de abertura de turno ───
        Rectangle {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            visible: !caixaController.turnoAberto
            height: wrapCx1.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallRadius
            color: Kirigami.Theme.backgroundColor
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
                ColumnLayout {
                    id: wrapCx1
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                Kirigami.Heading {
                    level: 3
                    text: qsTr("Abrir turno de caixa")
                    Layout.alignment: Qt.AlignHCenter
                }
                QQC2.TextField {
                    id: fundoInicialField
                    placeholderText: qsTr("Fundo de troco inicial (R$)")
                    inputMethodHints: Qt.ImhFormattedNumbersOnly
                    Layout.fillWidth: true
                }
                QQC2.Button {
                    text: qsTr("Abrir Turno")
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
        Rectangle {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            visible: caixaController.turnoAberto
            height: wrapCx2.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallRadius
            color: Kirigami.Theme.backgroundColor
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
                ColumnLayout {
                    id: wrapCx2
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading {
                        level: 3
                        text: "Turno ABERTO #" + caixaController.turnoAtualId
                        color: Kirigami.Theme.positiveTextColor
                        Layout.fillWidth: true
                    }
                    StatusBadge {
                        visible: caixaController.caixaCegoAtivo
                        text: qsTr("CEGO")
                        tone: "warning"
                    }
                }

                // Resumo — SO VISÍVEL SE PODE VER ESPERADO
                FormCard.FormHeader { title: "Resumo do turno"; visible: caixaController.podeVerEsperado }
                FormCard.FormCard {
                    Layout.fillWidth: true
                    visible: caixaController.podeVerEsperado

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
                    text: qsTr("Valores ocultos. Informe a contagem ao fechar o turno.")
                    Layout.fillWidth: true
                }
            }
        }

        // ─── Ações rápidas ───
        FormCard.FormHeader { title: "Movimentações"; visible: caixaController.turnoAberto }
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto

            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: qsTr("Sangria")
                    icon.name: "list-remove"
                    Layout.fillWidth: true
                    onClicked: {
                        valorSangria.text = ""
                        motivoSangria.text = ""
                        sangriaDialog.open()
                    }
                }

                QQC2.Button {
                    text: qsTr("Suprimento")
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        valorSuprimento.text = ""
                        motivoSuprimento.text = ""
                        suprimentoDialog.open()
                    }
                }

                QQC2.Button {
                    text: qsTr("Despesa")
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
                    text: qsTr("Leitura X")
                    icon.name: "document-print"
                    Layout.fillWidth: true
                    onClicked: caixaController.imprimirRelatorioX()
                }

                QQC2.Button {
                    text: qsTr("Contar cédulas")
                    icon.name: "cash"
                    Layout.fillWidth: true
                    onClicked: contagemDialog.open()
                }
            }
        }

        // ─── Fechamento de turno ───
        FormCard.FormHeader { title: "Fechamento"; visible: caixaController.turnoAberto }
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto

            Kirigami.InlineMessage {
                visible: caixaController.caixaCegoAtivo
                type: Kirigami.MessageType.Information
                text: qsTr("Caixa cego: informe o valor contado de cada forma. O sistema calculará a diferença.")
                Layout.fillWidth: true
            }

            // Campos por forma (sempre visíveis — operador informa contato)
            FormCard.FormTextFieldDelegate {
                id: contadoDinheiroField
                label: qsTr("Dinheiro contado (R$)")
                placeholderText: qsTr("0,00")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoCreditoField
                label: qsTr("Crédito contado (R$)")
                placeholderText: qsTr("0,00")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoDebitoField
                label: qsTr("Débito contado (R$)")
                placeholderText: qsTr("0,00")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoPixField
                label: qsTr("Pix contado (R$)")
                placeholderText: qsTr("0,00")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: contadoVrField
                label: qsTr("VR contado (R$)")
                placeholderText: qsTr("0,00")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
            }

            FormCard.FormTextFieldDelegate {
                id: obsField
                label: qsTr("Observação (obrigatória se diferença ≠ 0)")
                placeholderText: qsTr("Justificativa da diferença")
            }

            QQC2.Button {
                Layout.fillWidth: true
                text: qsTr("Fechar turno (conferência por forma)")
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
        FormCard.FormHeader { title: "Extrato do turno"; visible: caixaController.turnoAberto }
        FormCard.FormCard {
            Layout.fillWidth: true
            visible: caixaController.turnoAberto

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.extrato
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label {
                        text: modelData.data
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                        font: Kirigami.Theme.smallFont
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
                text: qsTr("Atualizar extrato")
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarExtrato()
            }
        }

        // ─── Histórico de turnos ───
        FormCard.FormHeader { title: "Últimos turnos fechados" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.historico
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label {
                        text: "#" + modelData.id
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                        font.bold: true
                    }
                    QQC2.Label {
                        text: modelData.fechado_em
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                        font: Kirigami.Theme.smallFont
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
                        text: qsTr("Z")
                        icon.name: "document-print"
                        onClicked: caixaController.imprimirRelatorioZ(modelData.id)
                    }
                }
            }

            QQC2.Button {
                text: qsTr("Atualizar histórico")
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarHistorico()
            }
        }
    }
    Kirigami.Dialog {
        id: contagemDialog
        title: qsTr("Contagem de cédulas e moedas")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 20

        // Denominações em centavos (espelho de src/domain/contagem.py)
        property var valores: [20000, 10000, 5000, 2000, 1000, 500, 200, 100, 50, 25, 10, 5]
        property int totalCentavos: 0

        // Lê as quantidades pelos delegates do Repeater; o total vem do backend
        function recalcular() {
            var qtds = []
            for (var i = 0; i < valores.length; i++) {
                var item = contagemRep.itemAt(i)
                qtds.push(item ? (parseInt(item.campo.text) || 0) : 0)
            }
            totalCentavos = caixaController.calcularTotalContagem(JSON.stringify(qtds))
        }

        onOpened: {
            for (var i = 0; i < valores.length; i++) {
                var item = contagemRep.itemAt(i)
                if (item) item.campo.text = ""
            }
            recalcular()
        }

        onAccepted: contadoDinheiroField.text = calculosController.formatarBRL(totalCentavos).replace("R$ ", "")

        ColumnLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Quantidade de cada cédula/moeda:"; font.bold: true }

            GridLayout {
                id: countdownFields
                columns: 3
                Layout.fillWidth: true
                Repeater {
                    id: contagemRep
                    model: contagemDialog.valores
                    delegate: RowLayout {
                        property alias campo: qtdField
                        QQC2.Label {
                            text: page.formatarBRL(modelData)
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 6
                        }
                        QQC2.TextField {
                            id: qtdField
                            placeholderText: qsTr("0")
                            inputMethodHints: Qt.ImhDigitsOnly
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                            onTextChanged: contagemDialog.recalcular()
                        }
                    }
                }
            }

            Kirigami.Separator { Layout.fillWidth: true }

            QQC2.Label {
                text: "Total contado: " + page.formatarBRL(contagemDialog.totalCentavos)
                font.bold: true
                color: Kirigami.Theme.highlightColor
            }
        }
    }

    // ─── Diálogo de sangria ───
    Kirigami.Dialog {
        id: sangriaDialog
        title: qsTr("Registrar sangria")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return page.parseCentavos(valorSangria.text) > 0 })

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
    Kirigami.Dialog {
        id: suprimentoDialog
        title: qsTr("Registrar suprimento")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return page.parseCentavos(valorSuprimento.text) > 0 })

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
    Kirigami.Dialog {
        id: despesaDialog
        title: qsTr("Registrar despesa")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return page.parseCentavos(valorDespesa.text) > 0 })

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
            page.notificarSucesso(msg)
            page.carregarExtrato()
            page.carregarHistorico()
        }
        function onTurnoAlterado() {
            page.carregarExtrato()
        }
    }
}
