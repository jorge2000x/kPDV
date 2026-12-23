import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: qsTr("Fechamento")

    property var pagamentos: []
    property bool processando: false
    // Se o backend não responder (nem sucesso nem erro), destrava o botão após 60 s
    Timer { id: watchdogProcessando; interval: 60000; onTriggered: page.processando = false }
    property string modeloFiscal: "65"

    function parseCentavos(texto) {
        return calculosController.parseDinheiro(texto)
    }

    function formatarBRL(centavos) {
        return calculosController.formatarBRL(centavos)
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    function totalPago() {
        var somado = 0
        for (var i = 0; i < pagamentos.length; i++) {
            somado += pagamentos[i].valor
        }
        return somado
    }

    function restante() {
        return Math.max(0, carrinhoModel.totalCentavos - totalPago())
    }

    function troco() {
        var pagos = []
        for (var i = 0; i < pagamentos.length; i++) {
            pagos.push({ forma: pagamentos[i].forma, valor: pagamentos[i].valor })
        }
        return calculosController.calcularTroco(carrinhoModel.totalCentavos, JSON.stringify(pagos))
    }

    function fecharEEmitir() {
        if (processando) return
        var total = carrinhoModel.totalCentavos
        var somado = totalPago()
        if (somado < total) {
            erroMsg.text = "Pagamento insuficiente. Restante: " + formatarBRL(total - somado)
            erroMsg.visible = true
            return
        }
        var outros = 0
        for (var i = 0; i < pagamentos.length; i++) {
            if (pagamentos[i].forma !== "dinheiro") outros += pagamentos[i].valor
        }
        if (outros > total) {
            erroMsg.text = "Cartão/Pix não podem ultrapassar o total da conta."
            erroMsg.visible = true
            return
        }
        erroMsg.visible = false
        processando = true
        watchdogProcessando.restart()
        pdvController.fecharEEmitir(pagamentos)
    }

    Component.onCompleted: {
        // Retomada pós-restart: recarrega pagamentos parciais já lançados
        pagamentos = pdvController.listarPagamentosPedido()
        erroMsg.visible = false
        processando = false
    }

    // ─── Header: erros persistentes ───
    header: Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        showCloseButton: true
        Layout.fillWidth: true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // ─── Resumo do total ───
        Rectangle {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            height: wrapFech1.implicitHeight + Kirigami.Units.largeSpacing * 2
            radius: Kirigami.Units.smallRadius
            color: Kirigami.Theme.backgroundColor
            border.width: 1
            border.color: Kirigami.Theme.disabledTextColor
                ColumnLayout {
                    id: wrapFech1
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                Kirigami.Heading {
                    level: 3
                    text: qsTr("Total a pagar")
                    Layout.alignment: Qt.AlignHCenter
                }
                Kirigami.Heading {
                    level: 1
                    type: Kirigami.Heading.Primary
                    text: carrinhoModel.totalTexto
                    color: Kirigami.Theme.highlightColor
                    Layout.alignment: Qt.AlignHCenter
                }

                // KPIs: Pago / Restante / Troco
                RowLayout {
                    Layout.fillWidth: true
                    Layout.topMargin: Kirigami.Units.largeSpacing

                    ColumnLayout {
                        QQC2.Label { text: "Pago"; font: Kirigami.Theme.smallFont; Layout.alignment: Qt.AlignHCenter }
                        QQC2.Label {
                            text: formatarBRL(totalPago())
                            font.bold: true
                            Layout.alignment: Qt.AlignHCenter
                            color: Kirigami.Theme.positiveTextColor
                        }
                    }
                    Kirigami.Separator { Layout.fillHeight: true; Layout.preferredWidth: 1 }
                    ColumnLayout {
                        QQC2.Label { text: "Restante"; font: Kirigami.Theme.smallFont; Layout.alignment: Qt.AlignHCenter }
                        QQC2.Label {
                            text: formatarBRL(restante())
                            font.bold: true
                            Layout.alignment: Qt.AlignHCenter
                            color: restante() > 0 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.positiveTextColor
                        }
                    }
                    Kirigami.Separator { Layout.fillHeight: true; Layout.preferredWidth: 1 }
                    ColumnLayout {
                        QQC2.Label { text: "Troco"; font: Kirigami.Theme.smallFont; Layout.alignment: Qt.AlignHCenter }
                        QQC2.Label {
                            text: formatarBRL(troco())
                            font.bold: true
                            Layout.alignment: Qt.AlignHCenter
                            color: Kirigami.Theme.positiveTextColor
                            visible: troco() > 0
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            // ─── Coluna esquerda: Ajustes e Fiscal ───
            ColumnLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.largeSpacing

                FormCard.FormHeader { title: "Ajustes" }
                FormCard.FormCard {
                    Layout.fillWidth: true

                    FormCard.FormSwitchDelegate {
                        text: qsTr("Taxa de serviço")
                        checked: carrinhoModel.taxaServicoCentavos > 0
                        onClicked: pdvController.alternarTaxaServico(checked)
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: "Desconto:"; Layout.fillWidth: true }
                        QQC2.Label { text: carrinhoModel.descontoTexto }
                        QQC2.Button {
                            text: qsTr("Alterar… (F8)")
                            icon.name: "edit"
                            onClicked: descontoDialog.open()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: qsTr("Couvert por pessoa:"); Layout.fillWidth: true }
                        QQC2.Button {
                            text: qsTr("Lançar…")
                            icon.name: "edit"
                            onClicked: couvertDialog.open()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: qsTr("Rolha:"); Layout.fillWidth: true }
                        QQC2.Button {
                            text: qsTr("Lançar…")
                            icon.name: "edit"
                            onClicked: rolhaDialog.open()
                        }
                    }
                }

                FormCard.FormHeader { title: "Consumidor" }
                FormCard.FormCard {
                    Layout.fillWidth: true

                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label {
                            text: pdvController.cpfCliente.length > 0 ? pdvController.cpfCliente : "Não informado"
                            Layout.fillWidth: true
                            color: pdvController.cpfCliente.length > 0 ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                        }
                        QQC2.Button {
                            text: qsTr("CPF/CNPJ… (F7)")
                            icon.name: "user-info"
                            onClicked: cpfDialog.open()
                        }
                    }
                }

                FormCard.FormHeader { title: "Modelo Fiscal" }
                FormCard.FormCard {
                    Layout.fillWidth: true

                    QQC2.ComboBox {
                        id: modeloCombo
                        model: ["NFC-e (65)", "NF-e (55 — CNPJ)"]
                        Layout.fillWidth: true
                        onCurrentIndexChanged: page.modeloFiscal = currentIndex === 0 ? "65" : "55"
                    }
                }
            }

            // ─── Coluna direita: Pagamentos ───
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: Kirigami.Units.largeSpacing

                FormCard.FormHeader { title: "Pagamentos" }
                FormCard.FormCard {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    ListView {
                        id: pagList
                        // Exclusiva com o PlaceholderMessage: juntas, a soma das
                        // alturas estoura o FormCard e os controles se sobrepõem.
                        visible: page.pagamentos.length > 0
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: Kirigami.Units.gridUnit * 3
                        model: page.pagamentos
                        clip: true
                        QQC2.ScrollBar.vertical: QQC2.ScrollBar {}

                        delegate: Rectangle {
                            height: wrapFech2.implicitHeight + Kirigami.Units.smallSpacing * 2
                            radius: Kirigami.Units.smallRadius
                            color: Kirigami.Theme.backgroundColor
                            border.width: 1
                            border.color: Kirigami.Theme.disabledTextColor
                            width: pagList.width
                                RowLayout {
                                    id: wrapFech2
                                    anchors.fill: parent
                                    anchors.margins: Kirigami.Units.smallSpacing
                                QQC2.ComboBox {
                                    model: ["Dinheiro", "Pix", "Crédito", "Débito", "VR", "Pix estático"]
                                    currentIndex: ["dinheiro", "pix", "credito", "debito", "vr", "pix_estatico"].indexOf(modelData.forma)
                                    Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                                    onCurrentIndexChanged: {
                                        var formas = ["dinheiro", "pix", "credito", "debito", "vr", "pix_estatico"]
                                        var copia = page.pagamentos.slice()
                                        copia[index].forma = formas[currentIndex]
                                        page.pagamentos = copia
                                    }
                                }
                                QQC2.Label {
                                    text: formatarBRL(modelData.valor)
                                          + ((modelData.parcelas || 1) > 1 ? " · " + modelData.parcelas + "×" : "")
                                          + (modelData.contactless ? " · aproximação" : "")
                                    Layout.fillWidth: true
                                    font.bold: true
                                }
                                QQC2.ToolButton {
                                    icon.name: "edit-delete"
                                    text: qsTr("Remover pagamento");
                                    display: QQC2.AbstractButton.IconOnly
                                    onClicked: {
                                        if (modelData.id !== undefined && modelData.id > 0) {
                                            // Confirmado no banco: cancelar exige motivo+permissão (M4)
                                            motivoDialog.pagamentoIdAlvo = modelData.id
                                            motivoField.text = ""
                                            motivoDialog.open()
                                        } else {
                                            var copia = page.pagamentos.slice()
                                            copia.splice(index, 1)
                                            page.pagamentos = copia
                                        }
                                    }
                                    QQC2.ToolTip.text: "Remover pagamento"
                                    Accessible.name: qsTr("Remover pagamento")
                                }
                            }
                        }
                    }

                    // Placeholder quando sem pagamentos
                    Kirigami.PlaceholderMessage {
                        visible: page.pagamentos.length === 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                        icon.name: "money"
                        text: qsTr("Nenhum pagamento adicionado")
                        explanation: "Use os botões abaixo para adicionar"
                    }

                    // Divisão de conta
                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: "Dividir:" }
                        QQC2.SpinBox {
                            id: pessoasSpin
                            from: 1; to: 20; value: 1
                            editable: true
                        }
                        QQC2.Button {
                            text: qsTr("Igualitária")
                            onClicked: {
                                pdvController.definirPessoas(pessoasSpin.value)
                                // Persiste as parcelas; a lista abaixo só espelha
                                // a montagem dos pagamentos na tela.
                                pdvController.dividirContaIgual(pessoasSpin.value)
                                var valores = pdvController.calcularDivisaoIgual(pessoasSpin.value)
                                var copia = []
                                for (var i = 0; i < valores.length; i++) {
                                    copia.push({ forma: "dinheiro", valor: valores[i], bandeira: "", autorizacao: "" })
                                }
                                page.pagamentos = copia
                            }
                        }
                        QQC2.Button {
                            text: qsTr("Por item")
                            onClicked: {
                                var itens = pdvController.gerarPagamentosPorItem()
                                page.pagamentos = itens
                            }
                        }
                    }

                    // Cartão manual (P-3): parcelas e aproximação p/ crédito/débito
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        QQC2.Label { text: "Cartão:" }
                        QQC2.SpinBox {
                            id: parcelasSpin
                            from: 1; to: 12; value: 1
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 4
                        }
                        QQC2.Label { text: "parcelas" }
                        QQC2.CheckBox {
                            id: contactlessCheck
                            text: qsTr("Aproximação")
                        }
                        QQC2.TextField {
                            id: instPagField
                            placeholderText: qsTr("CNPJ instituição (cartão/PIX)")
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                        }
                    }

                    // Adicionar pagamento rápido
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing

                        QQC2.Button {
                            text: qsTr("Dinheiro")
                            onClicked: {
                                var copia = page.pagamentos.slice()
                                copia.push({ forma: "dinheiro", valor: restante(), bandeira: "", autorizacao: "", parcelas: 1, contactless: false })
                                page.pagamentos = copia
                            }
                            enabled: restante() > 0
                        }
                        QQC2.Button {
                            text: qsTr("Pix")
                            onClicked: {
                                var copia = page.pagamentos.slice()
                                copia.push({ forma: "pix", valor: restante(), bandeira: "", autorizacao: "", parcelas: 1, contactless: false })
                                page.pagamentos = copia
                            }
                            enabled: restante() > 0
                        }
                        QQC2.Button {
                            text: qsTr("Crédito")
                            onClicked: {
                                var copia = page.pagamentos.slice()
                                copia.push({ forma: "credito", valor: restante(), bandeira: "", autorizacao: "", parcelas: parcelasSpin.value, contactless: contactlessCheck.checked, instituicaoCnpj: instPagField.text.trim() })
                                page.pagamentos = copia
                            }
                            enabled: restante() > 0
                        }
                        QQC2.Button {
                            text: qsTr("Débito")
                            onClicked: {
                                var copia = page.pagamentos.slice()
                                copia.push({ forma: "debito", valor: restante(), bandeira: "", autorizacao: "", parcelas: parcelasSpin.value, contactless: contactlessCheck.checked, instituicaoCnpj: instPagField.text.trim() })
                                page.pagamentos = copia
                            }
                            enabled: restante() > 0
                        }
                    }

                    // Valor manual (P-1): qualquer quantia em qualquer forma
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing
                        QQC2.TextField {
                            id: valorManualField
                            placeholderText: qsTr("Valor (R$)")
                            inputMethodHints: Qt.ImhFormattedNumbersOnly
                            Layout.fillWidth: true
                        }
                        QQC2.ComboBox {
                            id: formaManualCombo
                            model: ["Dinheiro", "Pix", "Crédito", "Débito", "VR", "Pix estático"]
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 7
                        }
                        QQC2.Button {
                            text: qsTr("Adicionar")
                            icon.name: "list-add"
                            enabled: parseCentavos(valorManualField.text) > 0
                            onClicked: {
                                var formas = ["dinheiro", "pix", "credito", "debito", "vr", "pix_estatico"]
                                var formaManual = formas[formaManualCombo.currentIndex]
                                var copia = page.pagamentos.slice()
                                copia.push({
                                    forma: formaManual,
                                    valor: parseCentavos(valorManualField.text),
                                    bandeira: "", autorizacao: "",
                                    parcelas: (formaManual === "credito" || formaManual === "debito") ? parcelasSpin.value : 1,
                                    contactless: (formaManual === "credito" || formaManual === "debito") ? contactlessCheck.checked : false,
                                    instituicaoCnpj: instPagField.text.trim()
                                })
                                page.pagamentos = copia
                                valorManualField.text = ""
                            }
                        }
                    }

                    // Atalhos de cédula (dinheiro)
                    RowLayout {
                        Layout.fillWidth: true
                        visible: restante() > 0
                        QQC2.Label { text: "Cédulas:"; font: Kirigami.Theme.smallFont }
                        Repeater {
                            model: [5, 10, 20, 50, 100, 200]
                            delegate: QQC2.Button {
                                text: "R$ " + modelData
                                font: Kirigami.Theme.smallFont
                                onClicked: {
                                    var copia = page.pagamentos.slice()
                                    copia.push({ forma: "dinheiro", valor: modelData * 100, bandeira: "", autorizacao: "" })
                                    page.pagamentos = copia
                                }
                            }
                        }
                        QQC2.Button {
                            text: qsTr("Exato")
                            font: Kirigami.Theme.smallFont
                            onClicked: {
                                var copia = page.pagamentos.slice()
                                copia.push({ forma: "dinheiro", valor: restante(), bandeira: "", autorizacao: "" })
                                page.pagamentos = copia
                            }
                        }
                    }
                }
            }
        }

        QQC2.Button {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Pedir conta")
            icon.name: "document-print"
            visible: pdvController.estadoPedido !== "pre_conta"
            enabled: !processando && carrinhoModel.totalItens > 0
            onClicked: pdvController.solicitarPreConta()
        }

        QQC2.Button {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Voltar ao consumo")
            icon.name: "go-previous"
            visible: pdvController.estadoPedido === "pre_conta"
            enabled: !processando
            onClicked: pdvController.voltarPreConta()
        }

        // ─── Pagamento parcial persistido (retomável após restart) ───
        QQC2.Button {
            Layout.fillWidth: true
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            text: qsTr("Salvar pagamento parcial")
            icon.name: "document-save"
            enabled: !processando && page.pagamentos.length > 0 && restante() > 0
            onClicked: {
                pdvController.registrarPagamentosParciais(page.pagamentos)
                page.pagamentos = pdvController.listarPagamentosPedido()
            }
        }

        // ─── Botão principal ───
        QQC2.Button {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            Layout.maximumWidth: Kirigami.Units.gridUnit * 40
            Layout.alignment: Qt.AlignHCenter
            text: page.modeloFiscal === "55" ? "Fechar e Emitir NF-e (F9)" : "Fechar e Emitir NFC-e (F9)"
            icon.name: "document-send"
            highlighted: true
            enabled: !processando && restante() === 0
            onClicked: {
                if (page.modeloFiscal === "55") {
                    clienteNfeDialog.open()
                } else {
                    page.fecharEEmitir()
                }
            }
        }
    }

    // ─── Diálogo de seleção de cliente para NF-e 55 ───
    Kirigami.Dialog {
        id: clienteNfeDialog
        title: qsTr("Selecionar cliente para NF-e 55")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 20

        property var clientes: []
        property int clienteSelecionadoId: -1

        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return clienteNfeDialog.clienteSelecionadoId >= 0 })

        onOpened: {
            clientes = clientController.listarClientes()
            clienteSelecionadoId = -1
        }

        onAccepted: {
            if (clienteSelecionadoId < 0) {
                erroMsg.text = "Selecione um cliente PJ"
                erroMsg.visible = true
                return
            }
            var cliente = clientes[clienteSelecionadoId]
            if (!cliente) {
                erroMsg.text = "Selecione um cliente PJ"
                erroMsg.visible = true
                return
            }
            pdvController.definirCpf(cliente.cpf_cnpj)
            processando = true
            watchdogProcessando.restart()
            pdvController.emitirNfe55(cliente.id, page.pagamentos)
            clienteNfeDialog.close()
        }

        ColumnLayout {
            Layout.fillWidth: true
            Kirigami.Heading { level: 4; text: "Selecione o cliente PJ:" }

            ListView {
                visible: clienteNfeDialog.clientes.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: clienteNfeDialog.clientes
                clip: true
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                delegate: QQC2.RadioButton {
                    text: modelData.nome + " (" + modelData.tipo + ")"
                    checked: index === clienteNfeDialog.clienteSelecionadoId
                    onClicked: clienteNfeDialog.clienteSelecionadoId = index
                    Layout.fillWidth: true
                }
            }

            Kirigami.PlaceholderMessage {
                visible: clienteNfeDialog.clientes.length === 0
                Layout.fillWidth: true
                icon.name: "user-info"
                text: qsTr("Nenhum cliente cadastrado")
                explanation: "Cadastre um cliente PJ em Cadastros"
            }
        }
    }

    // ─── Cancelar pagamento confirmado (motivo obrigatório, M4) ───
    Kirigami.Dialog {
        id: motivoDialog
        property int pagamentoIdAlvo: -1
        title: qsTr("Cancelar pagamento")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        modal: true
        // OK só habilita com motivo válido (regra do backend): o diálogo
        // não fecha descartando o texto quando o backend recusaria.
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return motivoField.text.trim().length >= 3 })
        onAccepted: {
            pdvController.cancelarPagamento(pagamentoIdAlvo, motivoField.text)
            page.pagamentos = pdvController.listarPagamentosPedido()
        }
        ColumnLayout {
            QQC2.Label { text: "Motivo do cancelamento:"; Layout.fillWidth: true }
            QQC2.TextField {
                id: motivoField
                Layout.fillWidth: true
                placeholderText: qsTr("Ex.: pagamento lançado por engano")
            }
        }
    }

    // ─── Diálogos reaproveitados da v6 ───
    Kirigami.Dialog {
        id: couvertDialog
        title: qsTr("Couvert por pessoa")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 14
        modal: true
        onAccepted: pdvController.definirCouvertPorPessoa(parseCentavos(couvertField.text))
        ColumnLayout {
            QQC2.Label { text: qsTr("Valor por pessoa (R$):") }
            QQC2.TextField {
                id: couvertField
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Layout.fillWidth: true
            }
        }
    }

    Kirigami.Dialog {
        id: rolhaDialog
        title: qsTr("Rolha")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 14
        modal: true
        onAccepted: pdvController.definirRolha(parseCentavos(rolhaField.text))
        ColumnLayout {
            QQC2.Label { text: qsTr("Taxa de rolha (R$):") }
            QQC2.TextField {
                id: rolhaField
                placeholderText: "0,00"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Layout.fillWidth: true
            }
        }
    }

    CpfDialog {
        id: cpfDialog
        totalCentavos: carrinhoModel.totalCentavos
        onCpfConfirmado: function(cpf) {
            pdvController.definirCpf(cpf)
        }
    }

    DescontoDialog {
        id: descontoDialog
        subtotalCentavos: carrinhoModel.subtotalCentavos
        onDescontoConfirmado: function(centavos, percentual) {
            if (percentual > 0) {
                pdvController.definirDescontoPercentual(percentual)
            } else {
                pdvController.definirDesconto(centavos)
            }
        }
    }

    // ─── Atalhos ───
    Shortcut { sequence: "F7"; onActivated: cpfDialog.open() }
    // Respostas aos atalhos globais de Main.qml (F8, F9, Esc) na página ativa
    function acaoF8() { descontoDialog.open() }
    function acaoF9() { if (!processando && restante() === 0) page.fecharEEmitir() }
    function acaoEsc() { applicationWindow().irPara("VendaPage.qml") }

    // ─── Connections ───
    Connections {
        target: pdvController
        function onErroOcorrido(msg) { erroMsg.text = msg; erroMsg.visible = true; processando = false }
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true; processando = false }
        function onAvisoSucesso(msg) { page.notificarSucesso(msg) }
        function onSucesso(msg) { page.notificarSucesso(msg) }
        function onPagamentoInsuficiente(restante) {
            erroMsg.text = "Pagamento insuficiente. Restante: " + formatarBRL(restante)
            erroMsg.visible = true
            processando = false
        }
        function onNotaEmitida(pedidoId) {
            processando = false
            page.notificarSucesso("Nota emitida com sucesso!")
        }
        function onVendaFechada(pedidoId) {
            processando = false
            page.notificarSucesso("Venda fechada")
        }
    }
}
