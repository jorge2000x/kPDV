import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: "Cadastros"

    property var categorias: []
    property var adicionais: []
    property var clientes: []
    property string statusFiltro: "ativos"  // ativos, inativos, todos

    function formatarBRL(centavos) {
        var v = (Number(centavos || 0) / 100).toFixed(2).replace(".", ",")
        return "R$ " + v.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    function carregarCategorias() {
        categorias = cadastrosController.listarCategorias()
    }

    function carregarAdicionais() {
        adicionais = cadastrosController.listarAdicionais()
    }

    function carregarClientes() {
        clientes = clientController.listarClientes()
    }

    Component.onCompleted: {
        carregarCategorias()
        carregarAdicionais()
        carregarClientes()
    }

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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        QQC2.TabBar {
            id: tabBar
            Layout.fillWidth: true
            QQC2.TabButton { text: "Produtos" }
            QQC2.TabButton { text: "Categorias" }
            QQC2.TabButton { text: "Adicionais" }
            QQC2.TabButton { text: "Clientes" }
        }

        QQC2.StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabBar.currentIndex

            // ─── Aba Produtos ───
            ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.SearchField {
                        Layout.fillWidth: true
                        placeholderText: "Buscar produto..."
                        onTextChanged: produtosModel.busca = text
                    }
                    QQC2.ComboBox {
                        id: statusCombo
                        model: ["Ativos", "Inativos", "Todos"]
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                        onCurrentIndexChanged: {
                            page.statusFiltro = ["ativos", "inativos", "todos"][currentIndex]
                            produtosModel.refresh()
                        }
                    }
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: produtosModel
                    clip: true
                    ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                RowLayout {
                                    QQC2.Label { text: model.nome; font.bold: true; Layout.fillWidth: true }
                                    QQC2.Label {
                                        text: model.ativo ? "" : "Inativo"
                                        color: Kirigami.Theme.negativeTextColor
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.8
                                        visible: !model.ativo
                                    }
                                }
                                QQC2.Label { text: model.precoTexto + "  |  " + model.codigoInterno }
                                RowLayout {
                                    QQC2.Label {
                                        text: "Custo: " + model.custoTexto
                                        visible: model.custoCentavos > 0
                                        font: Kirigami.Theme.smallFont
                                    }
                                    QQC2.Label {
                                        text: "Margem: " + model.margemPercentual + "%"
                                        visible: model.margemPercentual > 0
                                        font: Kirigami.Theme.smallFont
                                        color: model.margemPercentual < 30
                                            ? Kirigami.Theme.negativeTextColor
                                            : Kirigami.Theme.positiveTextColor
                                    }
                                    Kirigami.Icon {
                                        source: "package-x-generic"
                                        visible: model.controlaEstoque
                                        Layout.preferredWidth: Kirigami.Units.iconSizes.small
                                        Layout.preferredHeight: Kirigami.Units.iconSizes.small
                                    }
                                    RowLayout {
                                        visible: model.ncm.length < 8
                                        Kirigami.Icon {
                                            source: "data-warning"
                                            color: Kirigami.Theme.warningTextColor
                                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                                        }
                                        QQC2.Label {
                                            text: "NCM"
                                            color: Kirigami.Theme.warningTextColor
                                            font: Kirigami.Theme.smallFont
                                        }
                                    }
                                }
                            }
                            RowLayout {
                                QQC2.ToolButton {
                                    icon.name: "edit"
                                    ToolTip.text: "Editar"
                                    onClicked: {
                                        produtoDialog.categorias = page.categorias
                                        produtoDialog.carregarProduto({
                                            produtoId: model.produtoId,
                                            nome: model.nome,
                                            categoriaId: model.categoriaId,
                                            precoCentavos: model.precoCentavos,
                                            custoCentavos: model.custoCentavos,
                                            codigoInterno: model.codigoInterno,
                                            codigoBarras: model.codigoBarras,
                                            ncm: model.ncm,
                                            cest: model.cest || "",
                                            cfop: model.cfop,
                                            csosnOuCst: model.csosnOuCst || "102",
                                            unidade: model.unidade,
                                            origem: model.origem || 0,
                                            aliquotaIcms: model.aliquotaIcms || 0,
                                            aliquotaPis: model.aliquotaPis || 0,
                                            aliquotaCofins: model.aliquotaCofins || 0,
                                            cstIbsCbs: model.cstIbsCbs || "",
                                            cClassTrib: model.cClassTrib || "",
                                            aliquotaIbs: model.aliquotaIbs || 0,
                                            aliquotaCbs: model.aliquotaCbs || 0,
                                            controlaEstoque: model.controlaEstoque,
                                            ativo: model.ativo,
                                        })
                                        produtoDialog.open()
                                    }
                                }
                                QQC2.ToolButton {
                                    icon.name: model.ativo ? "edit-delete" : "edit-undo"
                                    ToolTip.text: model.ativo ? "Desativar" : "Reativar"
                                    onClicked: {
                                        if (model.ativo) {
                                            cadastrosController.desativarProduto(model.produtoId)
                                        } else {
                                            cadastrosController.reativarProduto(model.produtoId)
                                        }
                                        produtosModel.refresh()
                                    }
                                }
                            }
                        }
                    }
                }

                QQC2.Button {
                    text: "Novo produto"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        produtoDialog.categorias = page.categorias
                        produtoDialog.carregarProduto({})
                        produtoDialog.open()
                    }
                }
            }

            // ─── Aba Categorias ───
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.categorias
                    clip: true
                    ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; font.bold: true }
                                QQC2.Label { text: "Setor: " + modelData.setor + "  |  Ordem: " + modelData.ordem; font.pixelSize: Kirigami.Units.gridUnit * 0.8; color: Kirigami.Theme.disabledTextColor }
                            }
                            QQC2.ToolButton {
                                icon.name: "go-up"
                                ToolTip.text: "Mover acima"
                                onClicked: {
                                    // TODO: reordenar
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "go-down"
                                ToolTip.text: "Mover abaixo"
                                onClicked: {
                                    // TODO: reordenar
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit"
                                ToolTip.text: "Editar"
                                onClicked: {
                                    categoriaDialog.categoriaId = modelData.id
                                    categoriaDialog.nomeField.text = modelData.nome
                                    categoriaDialog.setorCombo.currentIndex = ["cozinha", "bar", "nenhum"].indexOf(modelData.setor)
                                    categoriaDialog.ordemField.text = modelData.ordem
                                    categoriaDialog.open()
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                ToolTip.text: "Excluir"
                                onClicked: {
                                    cadastrosController.excluirCategoria(modelData.id)
                                    page.carregarCategorias()
                                }
                            }
                        }
                    }
                }

                QQC2.Button {
                    text: "Nova categoria"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        categoriaDialog.categoriaId = -1
                        categoriaDialog.nomeField.text = ""
                        categoriaDialog.setorCombo.currentIndex = 0
                        categoriaDialog.ordemField.text = "0"
                        categoriaDialog.open()
                    }
                }
            }

            // ─── Aba Adicionais ───
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.adicionais
                    clip: true
                    ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; Layout.fillWidth: true }
                                QQC2.Label {
                                    text: formatarBRL(modelData.preco) + "  |  " + (modelData.categoriaId > 0 ? "Cat #" + modelData.categoriaId : "Global")
                                    font.pixelSize: Kirigami.Units.gridUnit * 0.8
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit"
                                ToolTip.text: "Editar"
                                onClicked: {
                                    adicionalDialog.adicionalId = modelData.id
                                    adicionalDialog.nomeField.text = modelData.nome
                                    adicionalDialog.precoField.text = (modelData.preco / 100).toFixed(2).replace(".", ",")
                                    adicionalDialog.categoriaCombo.currentIndex = modelData.categoriaId || 0
                                    adicionalDialog.open()
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                ToolTip.text: "Desativar"
                                onClicked: {
                                    cadastrosController.desativarAdicional(modelData.id)
                                    page.carregarAdicionais()
                                }
                            }
                        }
                    }
                }

                QQC2.Button {
                    text: "Novo adicional"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: {
                        adicionalDialog.adicionalId = -1
                        adicionalDialog.nomeField.text = ""
                        adicionalDialog.precoField.text = ""
                        adicionalDialog.categoriaCombo.currentIndex = 0
                        adicionalDialog.open()
                    }
                }
            }

            // ─── Aba Clientes ───
            ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.SearchField {
                        Layout.fillWidth: true
                        placeholderText: "Buscar cliente por nome, CPF/CNPJ..."
                        onTextChanged: {
                            if (text.length >= 3) {
                                page.clientes = clientController.buscarClientesPorNome(text)
                            } else {
                                page.carregarClientes()
                            }
                        }
                    }
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.clientes
                    clip: true
                    ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; font.bold: true }
                                QQC2.Label {
                                    text: modelData.tipo + "  |  " + modelData.cpf_cnpj
                                    font.pixelSize: Kirigami.Units.gridUnit * 0.8
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                ToolTip.text: "Remover"
                                onClicked: {
                                    clientController.removerCliente(modelData.id)
                                    page.carregarClientes()
                                }
                            }
                        }
                    }
                }

                QQC2.Button {
                    text: "Novo cliente"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: clienteDialog.open()
                }
            }
        }
    }

    // ─── Diálogo de produto ───
    ProdutoDialog {
        id: produtoDialog
        onProdutoSalvo: function(dados) {
            if (dados.produtoId < 0) {
                cadastrosController.criarProduto(
                    dados.categoriaId, dados.nome, dados.precoCentavos,
                    dados.ncm, dados.csosnOuCst, dados.cfop,
                    dados.codigoInterno, dados.codigoBarras,
                    dados.unidade, "", dados.aliquotaIcms, dados.aliquotaPis, dados.aliquotaCofins,
                    dados.cstIbsCbs, dados.cClassTrib, dados.aliquotaIbs, dados.aliquotaCbs
                )
            } else {
                cadastrosController.atualizarProduto(
                    dados.produtoId, dados.nome, dados.precoCentavos,
                    dados.ncm, dados.csosnOuCst, dados.cfop,
                    dados.codigoInterno, dados.codigoBarras,
                    dados.unidade, dados.cest,
                    dados.aliquotaIcms, dados.aliquotaPis, dados.aliquotaCofins
                )
            }
            produtosModel.refresh()
        }
    }

    // ─── Diálogo de categoria ───
    QQC2.Dialog {
        id: categoriaDialog
        title: categoriaId < 0 ? "Nova categoria" : "Editar categoria"
        property int categoriaId: -1
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        property alias nomeField: catNomeField
        property alias setorCombo: catSetorCombo
        property alias ordemField: catOrdemField

        onAccepted: {
            if (categoriaId < 0) {
                cadastrosController.criarCategoria(
                    catNomeField.text,
                    ["cozinha", "bar", "nenhum"][catSetorCombo.currentIndex],
                    parseInt(catOrdemField.text) || 0
                )
            } else {
                cadastrosController.atualizarCategoria(
                    categoriaId, catNomeField.text,
                    ["cozinha", "bar", "nenhum"][catSetorCombo.currentIndex],
                    parseInt(catOrdemField.text) || 0
                )
            }
            page.carregarCategorias()
        }

        ColumnLayout {
            QQC2.TextField { id: catNomeField; placeholderText: "Nome da categoria"; Layout.fillWidth: true }
            QQC2.ComboBox {
                id: catSetorCombo
                model: ["cozinha", "bar", "nenhum"]
                Layout.fillWidth: true
            }
            QQC2.TextField { id: catOrdemField; placeholderText: "Ordem"; text: "0"; inputMethodHints: Qt.ImhDigitsOnly; Layout.fillWidth: true }
        }
    }

    // ─── Diálogo de adicional ───
    QQC2.Dialog {
        id: adicionalDialog
        title: adicionalId < 0 ? "Novo adicional" : "Editar adicional"
        property int adicionalId: -1
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        property alias nomeField: advNomeField
        property alias precoField: advPrecoField
        property alias categoriaCombo: advCategoriaCombo

        onAccepted: {
            var preco = Math.round((parseFloat(advPrecoField.text.replace(",", ".")) || 0) * 100)
            var catId = advCategoriaCombo.currentIndex === 0 ? 0 : page.categorias[advCategoriaCombo.currentIndex - 1].id
            if (adicionalId < 0) {
                cadastrosController.criarAdicional(advNomeField.text, preco, catId)
            } else {
                cadastrosController.atualizarAdicional(
                    adicionalId, advNomeField.text, preco, catId
                )
            }
            page.carregarAdicionais()
        }

        ColumnLayout {
            QQC2.TextField { id: advNomeField; placeholderText: "Nome do adicional"; Layout.fillWidth: true }
            QQC2.TextField { id: advPrecoField; placeholderText: "Preço (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.ComboBox {
                id: advCategoriaCombo
                model: ["Global"].concat(page.categorias.map(function(c) { return c.nome }))
                Layout.fillWidth: true
            }
        }
    }

    // ─── Diálogo de cliente ───
    QQC2.Dialog {
        id: clienteDialog
        title: "Novo cliente"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 20

        onAccepted: {
            clientController.criarCliente(
                tipoCombo.currentText, docField.text, nomeField.text, "",
                ieCombo.currentIndex, ieField.text, telField.text, emailField.text,
                cepField.text, endField.text, numField.text, "",
                bairroField.text, munField.text, ibgeField.text, ufField.text
            )
            page.carregarClientes()
        }

        ScrollView {
            anchors.fill: parent
            clip: true
            ColumnLayout {
                width: clienteDialog.availableWidth
                QQC2.ComboBox { id: tipoCombo; model: ["PF", "PJ"]; Layout.fillWidth: true }
                QQC2.TextField { id: docField; placeholderText: "CPF/CNPJ"; Layout.fillWidth: true }
                QQC2.TextField { id: nomeField; placeholderText: "Nome/Razão social"; Layout.fillWidth: true }
                RowLayout {
                    QQC2.ComboBox { id: ieCombo; model: ["Não contrib. (9)", "Contribuinte (1)", "Isento (2)"]; Layout.fillWidth: true }
                    QQC2.TextField { id: ieField; placeholderText: "Inscrição Estadual"; Layout.fillWidth: true }
                }
                RowLayout {
                    QQC2.TextField { id: telField; placeholderText: "Telefone"; Layout.fillWidth: true }
                    QQC2.TextField { id: emailField; placeholderText: "E-mail"; Layout.fillWidth: true }
                }
                RowLayout {
                    QQC2.TextField { id: cepField; placeholderText: "CEP"; Layout.fillWidth: true }
                    QQC2.TextField { id: ufField; placeholderText: "UF"; text: "PB"; Layout.preferredWidth: Kirigami.Units.gridUnit * 4 }
                }
                QQC2.TextField { id: endField; placeholderText: "Logradouro"; Layout.fillWidth: true }
                RowLayout {
                    QQC2.TextField { id: numField; placeholderText: "Número"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.TextField { id: bairroField; placeholderText: "Bairro"; Layout.fillWidth: true }
                }
                RowLayout {
                    QQC2.TextField { id: munField; placeholderText: "Município"; Layout.fillWidth: true }
                    QQC2.TextField { id: ibgeField; placeholderText: "Código IBGE"; Layout.fillWidth: true }
                }
            }
        }
    }

    Connections {
        target: cadastrosController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
    }

    Connections {
        target: clientController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
    }
}
