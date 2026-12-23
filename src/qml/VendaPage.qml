import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Venda")

    property var categorias: []
    property int categoriaSelecionada: 0
    property real multiplicador: 1.0
    property var selecaoEnvio: []
    property var comandasMesa: []
    // Desconto em aplicação (para saber, no erro, que foi ele que pediu supervisor)
    // e desconto aguardando a autorização do supervisor para ser reaplicado.
    property var descontoEmAndamento: null
    property var descontoAguardando: null

    function recarregarComandas() {
        comandasMesa = pdvController.mesaAtualId > 0
            ? pdvController.listarComandasMesa(pdvController.mesaAtualId) : []
    }
    property var kotsDoDia: []

    // Envio à cozinha (K-3): itens marcados ou todos os pendentes
    function enviarCozinha() {
        if (selecaoEnvio.length > 0) {
            pdvController.enviarItensSelecionados(selecaoEnvio)
            selecaoEnvio = []
        } else {
            pdvController.enviarParaCozinha()
        }
    }

    function formatarBRL(centavos) {
        return calculosController.formatarBRL(centavos)
    }

    function cancelarComanda() {
        carrinhoModel.limpar()
        pdvController.cancelarPedidoAtual("Nova venda")
    }

    function aplicarDesconto(centavos, percentual) {
        page.descontoEmAndamento = { centavos: centavos, percentual: percentual }
        if (percentual > 0) pdvController.definirDescontoPercentual(percentual)
        else pdvController.definirDesconto(centavos)
        page.descontoEmAndamento = null
    }

    // Erro vindo do backend. Se foi o desconto que exige supervisor, abre a
    // autorização e guarda o desconto para reaplicar depois de autorizado.
    function tratarErro(msg) {
        if (msg.indexOf("requer authorization de supervisor") >= 0 && page.descontoEmAndamento) {
            page.descontoAguardando = page.descontoEmAndamento
            supervisorDialog.acao = "Desconto acima do limite"
            // Adiado: estamos dentro do onAccepted do DescontoDialog, que está fechando.
            Qt.callLater(supervisorDialog.open)
            return
        }
        erroMsg.text = msg
        erroMsg.visible = true
    }

    // Mesmo fluxo para clique no card e Enter na busca: peso (KG) e grade (tamanhos).
    function abrirProduto(produtoId, nome, unidade, precoGrade) {
        var grade = {}
        try { grade = precoGrade ? JSON.parse(precoGrade) : {} } catch (e) { grade = {} }
        if (Object.keys(grade).length > 0) {
            gradeDialog.produtoAlvo = produtoId
            gradeDialog.opcoes = Object.keys(grade).sort().map(function(chave) {
                return { chave: chave, centavos: grade[chave] }
            })
            gradeDialog.open()
        } else if (unidade === "KG") {
            quantidadeDialog.produtoNome = nome
            quantidadeDialog.unidade = unidade
            quantidadeDialog.modoDecimal = true
            quantidadeDialog.rowAlvo = -1
            quantidadeDialog.produtoIdAlvo = produtoId
            quantidadeDialog.open()
        } else {
            carrinhoModel.adicionar(produtoId, page.multiplicador)
            page.multiplicador = 1.0
        }
    }

    function focarBusca() {
        searchField.forceActiveFocus()
        searchField.selectAll()
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: {
        categorias = produtosModel.listarCategorias()
        recarregarComandas()
    }

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: qsTr("Nova Balcão")
            icon.name: "document-new"
            onTriggered: {
                if (carrinhoModel.totalItens > 0) novaBalcaoDialog.open()
                else page.cancelarComanda()
            }
        },
        Kirigami.Action {
            text: qsTr("Conferência")
            icon.name: "document-print"
            visible: pdvController.tipoPedido === "salao"
            onTriggered: pdvController.imprimirConferenciaMesa()
        }
    ]

    // ─── Header: alertas persistentes ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: !pdvController.caixaAberto
            type: Kirigami.MessageType.Warning
            text: qsTr("Caixa fechado — abra um turno antes de vender")
            Layout.fillWidth: true
            showCloseButton: true
            actions: [
    Kirigami.Action {
                text: qsTr("Abrir Caixa")
                onTriggered: applicationWindow().irPara("CaixaPage.qml")
            }
]
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
        Kirigami.InlineMessage {
            visible: pdvController.impressaoComErro > 0
            type: Kirigami.MessageType.Warning
            text: "Impressora com falha — " + pdvController.impressaoComErro + " KOT(s) pendentes de reimpressão"
            Layout.fillWidth: true
            actions: [
    Kirigami.Action {
                text: qsTr("Reimprimir tudo")
                icon.name: "document-print"
                onTriggered: pdvController.reprocessarImpressora()
            }
]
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

            Kirigami.Heading {
                level: 3
                text: pdvController.mesaIdentificacao
                Layout.fillWidth: true
            }
            QQC2.Label {
                text: pdvController.pessoasQtd + " pessoas"
                visible: pdvController.tipoPedido === "salao"
                font: Kirigami.Theme.smallFont
            }
            QQC2.ComboBox {
                visible: pdvController.tipoPedido === "delivery"
                model: [qsTr("Preparo"), qsTr("Saiu"), qsTr("Entregue")]
                currentIndex: pdvController.statusEntrega === "saiu" ? 1
                    : pdvController.statusEntrega === "entregue" ? 2 : 0
                onActivated: pdvController.atualizarStatusEntrega(
                    ["preparo", "saiu", "entregue"][currentIndex])
            }
            QQC2.ToolButton {
                visible: pdvController.tipoPedido === "delivery"
                icon.name: "configure"
                text: qsTr("Editar entrega")
                display: QQC2.AbstractButton.IconOnly
                QQC2.ToolTip.text: qsTr("Editar entrega (entregador, taxa, endereço)")
                Accessible.name: qsTr("Editar entrega")
                onClicked: {
                    var d = pdvController.dadosDelivery()
                    entregaEntregadorField.text = d.entregador || ""
                    entregaTaxaField.text = calculosController.formatarBRL(d.taxaCentavos || 0).replace("R$ ", "")
                    entregaEnderecoField.text = d.endereco || ""
                    entregaDialog.open()
                }
            }
            QQC2.Label {
                text: pdvController.cpfCliente.length > 0 ? "CPF: " + pdvController.cpfCliente : "CPF: ---"
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
            }
            // Abas de comandas da mesa (F-018)
            Repeater {
                visible: page.comandasMesa.length > 1
                model: page.comandasMesa
                QQC2.Button {
                    text: modelData.ticket ? modelData.ticket : "#" + modelData.id
                    highlighted: modelData.id === pdvController.pedidoAtualId
                    onClicked: {
                        page.selecaoEnvio = []
                        pdvController.carregarPedido(modelData.id)
                        carrinhoModel.carregarPedido(modelData.id)
                    }
                }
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
                placeholderText: qsTr("Buscar produto, código ou EAN (F4)...")
                onTextChanged: {
                    produtosModel.busca = text
                    produtosModel.categoriaId = page.categoriaSelecionada
                }
                Keys.onReturnPressed: {
                    var codigo = text.trim()
                    if (codigo.length === 0) return
                    var result = produtosModel.produtoPorCodigo(codigo)
                    if (!result) {
                        erroMsg.text = qsTr("Produto não encontrado: ") + codigo
                        erroMsg.visible = true
                        return
                    }
                    // EAN de balança (2…, 13 dígitos) já traz o peso no código: não pede de novo.
                    var balanca = codigo.length === 13 && codigo.charAt(0) === "2"
                    if (balanca) carrinhoModel.adicionar(result.produtoId, page.multiplicador)
                    else page.abrirProduto(result.produtoId, result.nome, result.unidade, result.precoGrade || "")
                    text = ""
                    page.multiplicador = 1.0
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
                placeholderText: qsTr("Qtd")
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
                text: qsTr("Qtd")
                icon.name: "input-keyboard"
                onClicked: {
                    quantidadeDialog.rowAlvo = -1
                    quantidadeDialog.produtoIdAlvo = -1
                    quantidadeDialog.produtoNome = ""
                    quantidadeDialog.unidade = "UN"
                    quantidadeDialog.modoDecimal = false
                    quantidadeDialog.open()
                }
            }
        }

        // ─── Chips de categoria com scroll ───
        QQC2.ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            clip: true
            contentWidth: catRow.width

            RowLayout {
                id: catRow
                spacing: Kirigami.Units.smallSpacing

                QQC2.Button {
                    text: qsTr("Todas")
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
            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true

                GridView {
                    id: productGrid
                    visible: produtosModel.count > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    cellWidth: Math.max(Kirigami.Units.gridUnit * 7,
                                        width / Math.max(2, Math.floor(width / (Kirigami.Units.gridUnit * 8))))
                    cellHeight: Kirigami.Units.gridUnit * 6
                    model: produtosModel
                    cacheBuffer: 200
                    reuseItems: true
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}

                    delegate: ProdutoCard {
                        width: productGrid.cellWidth - Kirigami.Units.smallSpacing
                        height: productGrid.cellHeight - Kirigami.Units.smallSpacing
                        produtoId: model.produtoId
                        nome: model.nome
                        precoTexto: model.precoTexto
                        codigoInterno: model.codigoInterno
                        unidade: model.unidade
                        fotoPath: model.fotoPath || ""
                        // totalItens é lido só para o binding reagir às mudanças do carrinho
                        // (chamada de método não é rastreada pela QML).
                        quantidadeNoCarrinho: { carrinhoModel.totalItens; return carrinhoModel.quantidadeProduto(model.produtoId) }
                        onClicado: function(produtoId) {
                            page.abrirProduto(produtoId, nome, unidade, model.precoGrade || "")
                        }
                    }
                }

                // Placeholder quando sem produtos
                Kirigami.PlaceholderMessage {
                    visible: produtosModel.count === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    icon.name: "edit-find"
                    text: qsTr("Nenhum produto encontrado")
                    explanation: "Tente outra busca ou categoria"
                    helpfulAction: Kirigami.Action {
                        text: qsTr("Limpar busca")
                        onTriggered: searchField.text = ""
                    }
                }
            }

            // Coluna direita: carrinho
            ColumnLayout {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 20
                Layout.fillHeight: true
                spacing: Kirigami.Units.smallSpacing

                // Cabeçalho do carrinho
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.Heading {
                        level: 3
                        text: qsTr("Comanda")
                        Layout.fillWidth: true
                    }
                    StatusBadge {
                        visible: carrinhoModel.itensPendentesCozinha > 0
                        text: carrinhoModel.itensPendentesCozinha + " pend."
                        tone: "info"
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                // Lista do carrinho
                ListView {
                    id: cartList
                    visible: carrinhoModel.totalItens > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: carrinhoModel
                    clip: true
                    reuseItems: true
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}

                    delegate: ItemCarrinhoCard {
                        width: cartList.width
                        // Explícito: sem isto a ListView mede o delegate antes de
                        // o layout interno calcular a altura e o card colapsa.
                        height: implicitHeight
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
                        envioSelecionado: page.selecaoEnvio.indexOf(model.itemId) >= 0
                        onEnvioSelecaoMudou: function(selecionado) {
                            var nova = page.selecaoEnvio.slice()
                            var pos = nova.indexOf(model.itemId)
                            if (selecionado && pos < 0) nova.push(model.itemId)
                            if (!selecionado && pos >= 0) nova.splice(pos, 1)
                            page.selecaoEnvio = nova
                        }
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
                            quantidadeDialog.produtoIdAlvo = -1
                            quantidadeDialog.produtoNome = model.nome
                            quantidadeDialog.unidade = model.unidade
                            quantidadeDialog.modoDecimal = model.unidade === "KG"
                            quantidadeDialog.open()
                        }
                        onMoverSolicitado: function(row) {
                            moverDialog.itemIdAlvo = model.itemId
                            moverDialog.destinos = pdvController.listarPedidosAbertos()
                                .filter(function(d) { return d.id !== pdvController.pedidoAtualId })
                            moverDialog.open()
                        }
                        onEditarSolicitado: function(row) {
                            itemDetalhesDialog.row = row
                            itemDetalhesDialog.itemNome = model.nome
                            itemDetalhesDialog.observacaoAtual = model.observacao
                            itemDetalhesDialog.adicionaisAtuais = model.adicionais
                            itemDetalhesDialog.descontoAtualCentavos = model.descontoCentavos
                            itemDetalhesDialog.adicionaisDisponiveis =
                                cadastrosController.listarAdicionaisDoProduto(model.produtoId)
                            itemDetalhesDialog.open()
                        }
                    }
                }

                // Placeholder quando carrinho vazio
                Kirigami.PlaceholderMessage {
                    visible: carrinhoModel.totalItens === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    icon.name: "shoppingcart"
                    text: qsTr("Nenhum item na comanda")
                    explanation: "Toque em um produto ou busque com F4"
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
                            text: qsTr("Aplicar desconto (F9)");
                            display: QQC2.AbstractButton.IconOnly
                            onClicked: descontoDialog.open()
                            QQC2.ToolTip.text: "Aplicar desconto (F9)"
                            Accessible.name: qsTr("Aplicar desconto")
                        }
                    }

                    QQC2.Label { text: "Taxa de serviço:" }
                    RowLayout {
                        QQC2.Label { text: carrinhoModel.taxaServicoTexto }
                        QQC2.Switch {
                            checked: carrinhoModel.taxaServicoAtiva
                            onClicked: pdvController.alternarTaxaServico(checked)
                        }
                    }

                    Kirigami.Separator { Layout.columnSpan: 2; Layout.fillWidth: true }

                    Kirigami.Heading {
                        level: 2
                        text: qsTr("TOTAL")
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                    }
                    Kirigami.Heading {
                        level: 1
                        type: Kirigami.Heading.Primary
                        text: carrinhoModel.totalTexto
                        Layout.columnSpan: 2
                        Layout.fillWidth: true
                        color: Kirigami.Theme.highlightColor
                    }
                }

                Kirigami.Separator { Layout.fillWidth: true }

                // Botões de ação
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Button {
                        text: qsTr("Enviar coz. (F5)")
                        icon.name: "document-send"
                        Layout.fillWidth: true
                        enabled: carrinhoModel.itensPendentesCozinha > 0
                        onClicked: page.enviarCozinha()
                    }

                    QQC2.ToolButton {
                        icon.name: "document-print"
                        text: qsTr("KOTs do dia — reimprimir");
                        display: QQC2.AbstractButton.IconOnly
                        QQC2.ToolTip.text: "KOTs do dia — reimprimir"
                        Accessible.name: qsTr("KOTs do dia")
                        onClicked: {
                            page.kotsDoDia = pdvController.listarKotsDoDia()
                            kotDialog.open()
                        }
                    }

                    QQC2.Button {
                        text: qsTr("Meio a meio")
                        icon.name: "view-split-left-right"
                        onClicked: meioDialog.open()
                    }

                    QQC2.Button {
                        text: qsTr("CPF… (F7)")
                        icon.name: "user-info"
                        onClicked: cpfDialog.open()
                    }
                }

                QQC2.Button {
                    text: qsTr("Fechar (F8)")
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
            text: qsTr("Atalhos: F2 Nova venda | F4 Busca | F5 Cozinha | F7 CPF | F8 Fechar | F9 Desc | Esc Limpar")
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            Layout.alignment: Qt.AlignHCenter
        }
    }

    // ─── Diálogos ───
    Kirigami.Dialog {
        id: gradeDialog
        property int produtoAlvo: -1
        property var opcoes: []
        title: qsTr("Tamanho")
        standardButtons: Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        modal: true

        ColumnLayout {
            Repeater {
                model: gradeDialog.opcoes
                QQC2.Button {
                    Layout.fillWidth: true
                    Layout.preferredHeight: Kirigami.Units.gridUnit * 2.4
                    text: modelData.chave + " — " + calculosController.formatarBRL(modelData.centavos)
                    onClicked: {
                        carrinhoModel.adicionarComGrade(gradeDialog.produtoAlvo, page.multiplicador, modelData.chave)
                        page.multiplicador = 1.0
                        gradeDialog.close()
                    }
                }
            }
        }
    }

    Kirigami.Dialog {
        id: kotDialog
        title: qsTr("KOTs do dia")
        standardButtons: Kirigami.Dialog.Close
        preferredWidth: Kirigami.Units.gridUnit * 20
        preferredHeight: Kirigami.Units.gridUnit * 24
        modal: true

        ColumnLayout {
            anchors.fill: parent
            ListView {
                visible: page.kotsDoDia.length > 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: page.kotsDoDia
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: "KOT " + modelData.estacao + " Nº " + modelData.numero
                              + " — Pedido #" + modelData.pedidoId
                              + (modelData.reimpressoes > 0 ? " (reimpresso " + modelData.reimpressoes + "x)" : "")
                    }
                    QQC2.ToolButton {
                        icon.name: "document-print"
                        text: qsTr("Reimprimir este KOT");
                        display: QQC2.AbstractButton.IconOnly
                        QQC2.ToolTip.text: "Reimprimir este KOT"
                        Accessible.name: qsTr("Reimprimir este KOT")
                        onClicked: {
                            pdvController.reimprimirKot(modelData.id)
                            page.kotsDoDia = pdvController.listarKotsDoDia()
                        }
                    }
                }
            }
            Kirigami.PlaceholderMessage {
                visible: page.kotsDoDia.length === 0
                Layout.fillWidth: true
                icon.name: "document-print"
                text: qsTr("Nenhum KOT emitido hoje")
            }
        }
    }

    Kirigami.Dialog {
        id: meioDialog
        property var produtosSimples: []
        title: qsTr("Pizza meio a meio")
        standardButtons: Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        modal: true

        function atualizarTamanhos() {
            var chaves = {}
            ;[comboA.currentIndex, comboB.currentIndex].forEach(function(idx) {
                var prod = meioDialog.produtosSimples[idx]
                if (prod && prod.precoGrade) {
                    try {
                        Object.keys(JSON.parse(prod.precoGrade)).forEach(function(k) { chaves[k] = true })
                    } catch (e) { }
                }
            })
            var lista = Object.keys(chaves).sort()
            tamanhoCombo.model = lista.length > 0 ? lista : [""]
        }

        onOpened: {
            produtosSimples = pdvController.listarProdutosSimples()
            comboA.model = produtosSimples
            comboB.model = produtosSimples
            atualizarTamanhos()
        }

        ColumnLayout {
            QQC2.Label { text: qsTr("Primeiro sabor") }
            QQC2.ComboBox {
                id: comboA
                Layout.fillWidth: true
                textRole: "nome"
                onCurrentIndexChanged: meioDialog.atualizarTamanhos()
            }
            QQC2.Label { text: qsTr("Segundo sabor") }
            QQC2.ComboBox {
                id: comboB
                Layout.fillWidth: true
                textRole: "nome"
                onCurrentIndexChanged: meioDialog.atualizarTamanhos()
            }
            QQC2.Label { text: qsTr("Tamanho (preço = maior metade)") }
            QQC2.ComboBox { id: tamanhoCombo; Layout.fillWidth: true }
            QQC2.Button {
                text: qsTr("Adicionar meio a meio")
                icon.name: "list-add"
                Layout.fillWidth: true
                enabled: comboA.currentIndex >= 0 && comboB.currentIndex >= 0
                         && comboA.currentIndex !== comboB.currentIndex
                onClicked: {
                    carrinhoModel.adicionarMeioAMeio(
                        meioDialog.produtosSimples[comboA.currentIndex].id,
                        meioDialog.produtosSimples[comboB.currentIndex].id,
                        tamanhoCombo.currentText || "")
                    meioDialog.close()
                }
            }
        }
    }

    Kirigami.Dialog {
        id: moverDialog
        property int itemIdAlvo: -1
        property var destinos: []
        title: qsTr("Mover item para…")
        standardButtons: Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 20
        preferredHeight: Kirigami.Units.gridUnit * 18
        modal: true

        ColumnLayout {
            anchors.fill: parent
            ListView {
                visible: moverDialog.destinos.length > 0
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: moverDialog.destinos
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: (modelData.mesaNumero ? qsTr("Mesa ") + modelData.mesaNumero + " · " : "")
                              + (modelData.ticket ? modelData.ticket : "#" + modelData.id)
                              + " — " + formatarBRL(modelData.totalCentavos)
                    }
                    QQC2.Button {
                        text: qsTr("Mover")
                        onClicked: {
                            pdvController.moverItemParaMesa(moverDialog.itemIdAlvo, modelData.id, "")
                            if (pdvController.pedidoAtualId > 0)
                                carrinhoModel.carregarPedido(pdvController.pedidoAtualId)
                            moverDialog.close()
                        }
                    }
                }
            }
            Kirigami.PlaceholderMessage {
                visible: moverDialog.destinos.length === 0
                Layout.fillWidth: true
                icon.name: "go-jump"
                text: qsTr("Nenhuma outra comanda aberta")
            }
        }
    }

    CancelarItemDialog {
        id: cancelDialog
        onCancelarConfirmado: function(itemId, motivo) {
            pdvController.cancelarItem(itemId, motivo)
        }
    }

    QuantidadeDialog {
        id: quantidadeDialog
        property int produtoIdAlvo: -1
        // Zera o alvo ao fechar (confirmado ou cancelado), para o próximo "Qtd" não
        // alterar uma linha antiga nem adicionar o produto anterior.
        onClosed: { rowAlvo = -1; produtoIdAlvo = -1 }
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
            page.aplicarDesconto(centavos, percentual)
        }
    }

    // Autorização de supervisor para desconto acima do limite. Ao autorizar,
    // reaplica o desconto que ficou pendente.
    SupervisorDialog {
        id: supervisorDialog
        supervisorAuth: supervisorAuth
        onAutorizado: {
            var pendente = page.descontoAguardando
            page.descontoAguardando = null
            if (pendente) page.aplicarDesconto(pendente.centavos, pendente.percentual)
        }
    }

    // Confirma antes de cancelar a comanda atual (antes era imediato).
    Kirigami.PromptDialog {
        id: novaBalcaoDialog
        title: qsTr("Nova venda")
        subtitle: qsTr("A comanda atual será cancelada e o carrinho esvaziado. Continuar?")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: page.cancelarComanda()
    }

    Kirigami.Dialog {
        id: entregaDialog
        title: qsTr("Editar entrega")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        modal: true
        onAccepted: {
            pdvController.configurarDelivery(entregaEntregadorField.text, entregaTaxaField.text, entregaEnderecoField.text)
        }
        ColumnLayout {
            QQC2.TextField { id: entregaEntregadorField; placeholderText: qsTr("Entregador"); Layout.fillWidth: true }
            QQC2.TextField {
                id: entregaTaxaField
                placeholderText: qsTr("Taxa de entrega (R$)")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Layout.fillWidth: true
            }
            QQC2.TextField { id: entregaEnderecoField; placeholderText: qsTr("Endereço de entrega"); Layout.fillWidth: true }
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
            // A regra (o que adicionar/remover) fica no backend.
            carrinhoModel.aplicarAdicionaisSelecionados(row, advIds)
        }
    }

    // Diálogo de item pendente ao fechar
    Kirigami.PromptDialog {
        id: pendenteDialog
        title: qsTr("Itens pendentes da cozinha")
        subtitle: "Há " + carrinhoModel.itensPendentesCozinha + " item(ns) ainda não enviado(s) à cozinha. Enviar antes de fechar?"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel

        onAccepted: {
            page.enviarCozinha()
            applicationWindow().irPara("FechamentoPage.qml")
        }
    }

    // ─── Atalhos de teclado ───
    Shortcut { sequence: "/"; onActivated: page.focarBusca() }
    Shortcut { sequence: "F5"; onActivated: if (carrinhoModel.itensPendentesCozinha > 0) page.enviarCozinha() }
    Shortcut { sequence: "F6"; onActivated: if (pdvController.tipoPedido === "salao") pdvController.imprimirConferenciaMesa() }
    Shortcut { sequence: "F7"; onActivated: cpfDialog.open() }
    Shortcut { sequence: "F10"; onActivated: pdvController.alternarTaxaServico(!carrinhoModel.taxaServicoAtiva) }
    // Respostas aos atalhos globais de Main.qml (F4, F8, F9, Esc), que chamam
    // estas funções na página ativa. Não há Shortcut local para essas teclas.
    // F2 é global (nova venda balcão), sem override aqui.
    function acaoF4() { page.focarBusca() }
    function acaoF8() {
        if (carrinhoModel.totalItens > 0) {
            if (pdvController.tipoPedido === "salao" && carrinhoModel.itensPendentesCozinha > 0) {
                pendenteDialog.open()
            } else {
                applicationWindow().irPara("FechamentoPage.qml")
            }
        }
    }
    function acaoF9() { descontoDialog.open() }
    function acaoEsc() {
        if (searchField.text.length > 0) {
            searchField.text = ""
        } else {
            page.multiplicador = 1.0
            multiplicadorField.text = ""
        }
    }

    // ─── Connections para feedback ───
    Connections {
        target: pdvController
        function onPedidoAlterado() { page.recarregarComandas() }
        function onMesaAlterada() { page.recarregarComandas() }
        function onErroOcorrido(msg) { page.tratarErro(msg) }
        function onAvisoSucesso(msg) { page.notificarSucesso(msg) }
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
        function onItemCancelado(itemId) { carrinhoModel.removerPorItemId(itemId) }
    }

    Connections {
        target: carrinhoModel
        function onErroOcorrido(msg) { erroMsg.text = msg; erroMsg.visible = true }
    }
}
