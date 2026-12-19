import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: "Venda"

    property var categorias: []
    property int categoriaSelecionada: 0  // 0 = todas
    property real multiplicador: 1.0

    function formatarBRL(centavos) {
        var v = (Number(centavos || 0) / 100).toFixed(2).replace(".", ",")
        return "R$ " + v.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    function focarBusca() {
        searchField.forceActiveFocus()
        searchField.selectAll()
    }

    Component.onCompleted: {
        categorias = produtosModel.listarCategorias()
    }

    // ─── Messages ───
    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    // ─── Alerta de caixa fechado ───
    Kirigami.InlineMessage {
        visible: !pdvController.caixaAberto
        type: Kirigami.MessageType.Warning
        text: "Caixa fechado — abra um turno antes de vender"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
        actions: QQC2.Button {
            text: "Abrir Caixa"
            onClicked: applicationWindow().irPara("CaixaPage.qml")
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.smallSpacing

        // ─── Barra de contexto superior ───
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            QQC2.Label {
                text: pdvController.mesaIdentificacao
                font.bold: true
                font.pixelSize: Kirigami.Units.gridUnit * 1.1
            }
            QQC2.Label {
                text: pdvController.pessoasQtd + " pessoas"
                visible: pdvController.tipoPedido === "salao"
            }
            QQC2.Label {
                text: pdvController.cpfCliente.length > 0 ? "CPF: " + pdvController.cpfCliente : "CPF: ---"
            }
            Item { Layout.fillWidth: true }
            QQC2.Button {
                text: "Nova Balcão"
                icon.name: "document-new"
                onClicked: {
                    carrinhoModel.limpar()
                    pdvController.cancelarPedidoAtual("Nova venda")
                }
            }
            QQC2.Button {
                text: "Confer."
                icon.name: "document-print"
                visible: pdvController.tipoPedido === "salao"
                onClicked: pdvController.imprimirConferenciaMesa()
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }

        // ─── Busca + multiplicador ───
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.SearchField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: "Buscar produto, código ou EAN (F4)..."
                onTextChanged: {
                    produtosModel.busca = text
                    produtosModel.categoriaId = page.categoriaSelecionada
                }
                Keys.onReturnPressed: {
                    if (text.length > 0) {
                        var result = produtosModel.produtoPorCodigo(text)
                        if (result) {
                            carrinhoModel.adicionar(result.produtoId, page.multiplicador)
                            text = ""
                            page.multiplicador = 1.0
                        }
                    }
                }
            }

            QQC2.Label {
                text: page.multiplicador + "x"
                font.bold: true
                visible: page.multiplicador !== 1.0
                color: Kirigami.Theme.highlightColor
            }
            QQC2.TextField {
                id: multiplicadorField
                placeholderText: "Qtd (F2)"
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Layout.preferredWidth: Kirigami.Units.gridUnit * 5
                onAccepted: {
                    var val = parseFloat(text.replace(",", "."))
                    if (!isNaN(val) && val > 0) {
                        page.multiplicador = val
                        text = ""
                    }
                }
            }
            QQC2.Button {
                text: "Qtd"
                icon.name: "input-keyboard"
                onClicked: quantidadeDialog.open()
            }
        }

        // ─── Chips de categoria com scroll ───
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            clip: true
            contentWidth: catRow.width

            RowLayout {
                id: catRow
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: "Todas"
                    checkable: true
                    checked: page.categoriaSelecionada === 0
                    onClicked: {
                        page.categoriaSelecionada = 0
                        produtosModel.categoriaId = 0
                    }
                }
                Repeater {
                    model: page.categorias
                    delegate: QQC2.Button {
                        text: modelData.nome
                        checkable: true
                        checked: page.categoriaSelecionada === modelData.id
                        onClicked: {
                            page.categoriaSelecionada = modelData.id
                            produtosModel.categoriaId = modelData.id
                        }
                    }
                }
            }
        }

        Kirigami.Separator { Layout.fillWidth: true }

        // ─── Conteúdo principal: grid + carrinho ───
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Kirigami.Units.largeSpacing

            // Coluna esquerda: grid de produtos
            GridView {
                id: productGrid
                Layout.fillWidth: true
                Layout.fillHeight: true
                cellWidth: Math.max(120, width / Math.max(2, Math.floor(width / 140)))
                cellHeight: Kirigami.Units.gridUnit * 6
                model: produtosModel
                cacheBuffer: 200
                reuseItems: true
                ScrollBar.vertical: QQC2.ScrollBar {}

                delegate: ProdutoCard {
                    width: productGrid.cellWidth - Kirigami.Units.smallSpacing
                    height: productGrid.cellHeight - Kirigami.Units.smallSpacing
                    produtoId: model.produtoId
                    nome: model.nome
                    precoTexto: model.precoTexto
                    codigoInterno: model.codigoInterno
                    unidade: model.unidade
                    quantidadeNoCarrinho: carrinhoModel.quantidadeProduto(model.produtoId)
                    onClicado: function(produtoId) {
                        if (unidade === "KG") {
                            quantidadeDialog.produtoNome = nome
                            quantidadeDialog.unidade = unidade
                            quantidadeDialog.modoDecimal = true
                            quantidadeDialog.produtoIdAlvo = produtoId
                            quantidadeDialog.open()
                        } else {
                            carrinhoModel.adicionar(produtoId, page.multiplicador)
                            page.multiplicador = 1.0
                        }
                    }
                }
            }

            // Coluna direita: carrinho
            ColumnLayout {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 16
                Layout.fillHeight: true
                spacing: Kirigami.Units.smallSpacing

                // Cabeçalho do carrinho
                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label {
                        text: "Comanda"
                        font.bold: true
                        font.pixelSize: Kirigami.Units.gridUnit * 1.2
                        Layout.fillWidth: true
                    }
                    Kirigami.InlineMessage {
                        visible: carrinhoModel.itensPendentesCozinha > 0
                        type: Kirigami.MessageType.Information
                        text: carrinhoModel.itensPendentesCozinha + " pend."
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                // Lista do carrinho
                ListView {
                    id: cartList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: carrinhoModel
                    clip: true
                    reuseItems: true
                    ScrollBar.vertical: QQC2.ScrollBar {}

                    delegate: ItemCarrinhoCard {
                        width: cartList.width
                        itemId: model.itemId
                        row: index
                        nome: model.nome
                        qtd: model.qtd
                        unidade: model.unidade
                        precoUnitTexto: model.precoUnitTexto
                        subtotalTexto: model.subtotalTexto
                        observacao: model.observacao
                        adicionais: model.adicionais
                        enviadoCozinha: model.enviadoCozinha
                        descontoCentavos: model.descontoCentavos
                        descontoTexto: model.descontoTexto
                        onRemoverSolicitado: function(row) {
                            if (enviadoCozinha) {
                                cancelDialog.itemId = model.itemId
                                cancelDialog.itemNome = model.nome
                                cancelDialog.itemQtd = model.qtd + "x"
                                cancelDialog.open()
                            } else {
                                carrinhoModel.remover(row)
                            }
                        }
                        onQuantidadeSolicitada: function(row, novaQtd) {
                            if (novaQtd <= 0) {
                                carrinhoModel.remover(row)
                            } else {
                                carrinhoModel.alterarQuantidade(row, novaQtd)
                            }
                        }
                        onQuantidadePersonalizadaSolicitada: function(row) {
                            quantidadeDialog.rowAlvo = row
                            quantidadeDialog.produtoNome = model.nome
                            quantidadeDialog.unidade = model.unidade
                            quantidadeDialog.modoDecimal = model.unidade === "KG"
                            quantidadeDialog.open()
                        }
                        onEditarSolicitado: function(row) {
                            itemDetalhesDialog.row = row
                            itemDetalhesDialog.itemNome = model.nome
                            itemDetalhesDialog.observacaoAtual = model.observacao
                            itemDetalhesDialog.adicionaisAtuais = model.adicionais
                            itemDetalhesDialog.descontoAtualCentavos = model.descontoCentavos
                            itemDetalhesDialog.adicionaisDisponiveis = cadastrosController.listarAdicionais()
                            // Pega a categoria do produto para filtrar adicionais
                            var prodInfo = produtosModel.produtoPorCodigo(model.codigoInterno)
                            itemDetalhesDialog.categoriaProdutoId = prodInfo ? (prodInfo.categoriaId || 0) : 0
                            itemDetalhesDialog.open()
                        }
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                // Totais
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: Kirigami.Units.largeSpacing

                    QQC2.Label { text: "Subtotal:" }
                    QQC2.Label { text: carrinhoModel.subtotalTexto; font.bold: true }

                    QQC2.Label { text: "Desconto:" }
                    RowLayout {
                        QQC2.Label { text: carrinhoModel.descontoTexto }
                        QQC2.ToolButton {
                            icon.name: "edit"
                            onClicked: descontoDialog.open()
                            ToolTip.text: "Aplicar desconto (F9)"
                        }
                    }

                    QQC2.Label { text: "Taxa de serviço:" }
                    RowLayout {
                        QQC2.Label { text: carrinhoModel.taxaServicoTexto }
                        QQC2.CheckBox {
                            checked: carrinhoModel.taxaServicoAtiva
                            onToggled: pdvController.alternarTaxaServico(checked)
                        }
                    }

                    Kirigami.Separator { Layout.columnSpan: 2; Layout.fillWidth: true }

                    QQC2.Label { text: "TOTAL:"; font.bold: true; font.pixelSize: Kirigami.Units.gridUnit * 1.3 }
                    QQC2.Label {
                        text: carrinhoModel.totalTexto
                        font.bold: true
                        font.pixelSize: Kirigami.Units.gridUnit * 1.3
                        color: Kirigami.Theme.highlightColor
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                // Botões de ação
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Button {
                        text: "Enviar coz. (F5)"
                        icon.name: "document-send"
                        Layout.fillWidth: true
                        enabled: carrinhoModel.itensPendentesCozinha > 0
                        onClicked: carrinhoModel.enviarParaCozinha()
                    }

                    QQC2.Button {
                        text: "CPF (F7)"
                        icon.name: "user-info"
                        onClicked: cpfDialog.open()
                    }
                }

                QQC2.Button {
                    text: "Fechar (F8)"
                    icon.name: "go-next"
                    Layout.fillWidth: true
                    highlighted: true
                    enabled: carrinhoModel.totalItens > 0
                    onClicked: {
                        if (pdvController.tipoPedido === "salao" && carrinhoModel.itensPendentesCozinha > 0) {
                            pendenteDialog.open()
                        } else {
                            applicationWindow().irPara("FechamentoPage.qml")
                        }
                    }
                }
            }
        }

        // ─── Barra de atalhos ───
        Kirigami.Separator { Layout.fillWidth: true }
        QQC2.Label {
            text: "Atalhos: F2 Qtd | F4 Busca | F5 Cozinha | F7 CPF | F8 Fechar | F9 Desc | Esc Limpar"
            font.pixelSize: Kirigami.Units.gridUnit * 0.8
            color: Kirigami.Theme.disabledTextColor
            Layout.alignment: Qt.AlignHCenter
        }
    }

    // ─── Diálogos ───
    CancelarItemDialog {
        id: cancelDialog
        onCancelarConfirmado: function(itemId, motivo) {
            pdvController.cancelarItem(itemId, motivo)
        }
    }

    QuantidadeDialog {
        id: quantidadeDialog
        property int produtoIdAlvo: -1
        onQuantidadeConfirmada: function(qtd) {
            if (rowAlvo >= 0) {
                carrinhoModel.alterarQuantidade(rowAlvo, qtd)
                rowAlvo = -1
            } else if (produtoIdAlvo > 0) {
                carrinhoModel.adicionar(produtoIdAlvo, qtd)
                produtoIdAlvo = -1
            } else {
                page.multiplicador = qtd
            }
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

    CpfDialog {
        id: cpfDialog
        totalCentavos: carrinhoModel.totalCentavos
        onCpfConfirmado: function(cpf) {
            pdvController.definirCpf(cpf)
        }
    }

    ItemDetalhesDialog {
        id: itemDetalhesDialog
        onDetalhesConfirmados: function(row, obs, advIds, descCent) {
            carrinhoModel.definirObservacao(row, obs)
            carrinhoModel.aplicarDescontoItem(row, descCent)
            // Adicionais são gerenciados individualmente
        }
    }

    // Diálogo de item pendente ao fechar
    QQC2.Dialog {
        id: pendenteDialog
        title: "Itens pendentes da cozinha"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onAccepted: {
            carrinhoModel.enviarParaCozinha()
            applicationWindow().irPara("FechamentoPage.qml")
        }

        ColumnLayout {
            QQC2.Label {
                text: "Há " + carrinhoModel.itensPendentesCozinha + " item(ns) ainda não enviado(s) à cozinha. Enviar antes de fechar?"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
    }

    // ─── Atalhos de teclado ───
    // F2: foca o campo de multiplicador (digite número + Enter)
    Shortcut { sequence: "F2"; onActivated: multiplicadorField.forceActiveFocus() }
    Shortcut { sequence: "F4"; onActivated: page.focarBusca() }
    Shortcut { sequence: "/"; onActivated: page.focarBusca() }
    Shortcut { sequence: "F5"; onActivated: if (carrinhoModel.itensPendentesCozinha > 0) carrinhoModel.enviarParaCozinha() }
    Shortcut { sequence: "F6"; onActivated: if (pdvController.tipoPedido === "salao") pdvController.imprimirConferenciaMesa() }
    Shortcut { sequence: "F7"; onActivated: cpfDialog.open() }
    // F8: verifica pendências da cozinha antes de fechar
    Shortcut { sequence: "F8"; onActivated: {
        if (carrinhoModel.totalItens > 0) {
            if (pdvController.tipoPedido === "salao" && carrinhoModel.itensPendentesCozinha > 0) {
                pendenteDialog.open()
            } else {
                applicationWindow().irPara("FechamentoPage.qml")
            }
        }
    } }
    Shortcut { sequence: "F9"; onActivated: descontoDialog.open() }
    Shortcut { sequence: "F10"; onActivated: pdvController.alternarTaxaServico(!carrinhoModel.taxaServicoAtiva) }
    // Esc: limpa busca; se vazia, reseta multiplicador
    Shortcut { sequence: "Esc"; onActivated: {
        if (searchField.text.length > 0) {
            searchField.text = ""
        } else {
            page.multiplicador = 1.0
            multiplicadorField.text = ""
        }
    } }

    // ─── Connections para feedback ───
    Connections {
        target: pdvController
        function onErroOcorrido(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onAvisoSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
        function onItemCancelado(itemId) { carrinhoModel.removerPorItemId(itemId) }
    }

    Connections {
        target: carrinhoModel
        function onErroOcorrido(msg) { erroMsg.text = msg; erroMsg.visible = true }
    }
}
