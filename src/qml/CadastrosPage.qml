import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Cadastros")

    property var categorias: []
    property var adicionais: []
    property var clientes: []
    property var grupos: []
    property var gruposCombo: []
    property string statusFiltro: "ativos"

    function formatarBRL(centavos) {
        return calculosController.formatarBRL(centavos)
    }

    // "P=29,90; M=39,90" -> '{"P":2990,"M":3990}' para a grade de preço
    function gradeJsonDe(texto) {
        var g = {}
        if (texto) {
            texto.split(";").forEach(function(parte) {
                var kv = parte.split("=")
                if (kv.length === 2) {
                    var c = cadastrosController.parseDinheiro(kv[1].trim())
                    if (c > 0) g[kv[0].trim()] = c
                }
            })
        }
        return JSON.stringify(g)
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    // Índice no combo de categoria do adicional: 0 = Global, i = categorias[i-1]
    function indiceCategoria(categoriaId) {
        if (!categoriaId) return 0
        for (var i = 0; i < categorias.length; i++) {
            if (categorias[i].id === categoriaId) return i + 1
        }
        return 0
    }

    // Ações destrutivas passam por confirmação antes de executar
    function pedirConfirmacao(texto, acao) {
        confirmarDialog.subtitle = texto
        confirmarDialog.acao = acao
        confirmarDialog.open()
    }

    // Troca a ordem da categoria com a vizinha (delta -1 = acima, +1 = abaixo)
    function moverCategoria(idx, delta) {
        var j = idx + delta
        if (j < 0 || j >= categorias.length) return
        var ids = categorias.map(function(c) { return c.id })
        var tmp = ids[idx]
        ids[idx] = ids[j]
        ids[j] = tmp
        cadastrosController.reordenarCategorias(ids)
        carregarCategorias()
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

    function carregarGrupos() {
        grupos = cadastrosController.listarGruposModificadores()
        gruposCombo = [{ "id": -1, "nome": qsTr("Nenhum grupo") }].concat(grupos)
    }

    Component.onCompleted: {
        carregarCategorias()
        carregarAdicionais()
        carregarClientes()
        carregarGrupos()
    }

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: qsTr("Novo produto")
            icon.name: "list-add"
            onTriggered: {
                produtoDialog.categorias = page.categorias
                produtoDialog.carregarProduto({})
                produtoDialog.open()
            }
        },
        Kirigami.Action {
            text: qsTr("Nova categoria")
            icon.name: "list-add"
            onTriggered: {
                categoriaDialog.categoriaId = -1
                categoriaDialog.nomeField.text = ""
                categoriaDialog.setorCombo.currentIndex = 0
                categoriaDialog.ordemField.text = "0"
                categoriaDialog.open()
            }
        },
        Kirigami.Action {
            text: qsTr("Novo adicional")
            icon.name: "list-add"
            onTriggered: {
                adicionalDialog.adicionalId = -1
                adicionalDialog.nomeField.text = ""
                adicionalDialog.precoField.text = ""
                adicionalDialog.categoriaCombo.currentIndex = 0
                adicionalDialog.open()
            }
        },
        Kirigami.Action {
            text: qsTr("Novo cliente")
            icon.name: "list-add"
            onTriggered: clienteDialog.open()
        }
    ]

    // ─── Header: erros ───
    header: Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        Layout.fillWidth: true
        showCloseButton: true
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
            QQC2.TabButton { text: qsTr("Modificadores") }
        }

        StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabBar.currentIndex

            // ─── Aba Produtos ───
            ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.SearchField {
                        Layout.fillWidth: true
                        placeholderText: qsTr("Buscar produto...")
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
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Rectangle {
                        height: cadLinhaA.implicitHeight + Kirigami.Units.smallSpacing * 2
                        radius: Kirigami.Units.smallRadius
                        color: Kirigami.Theme.backgroundColor
                        border.width: 1
                        border.color: Kirigami.Theme.disabledTextColor
                        width: ListView.view.width
                            RowLayout {
                                id: cadLinhaA
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                RowLayout {
                                    QQC2.Label { text: model.nome; font.bold: true; Layout.fillWidth: true }
                                    QQC2.Label {
                                        text: model.ativo ? "" : "Inativo"
                                        color: Kirigami.Theme.negativeTextColor
                                        font: Kirigami.Theme.smallFont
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
                                            text: qsTr("NCM")
                                            color: Kirigami.Theme.warningTextColor
                                            font: Kirigami.Theme.smallFont
                                        }
                                    }
                                }
                            }
                            RowLayout {
                                QQC2.ToolButton {
                                    icon.name: "configure"
                                    text: qsTr("Grupos do produto");
                                    display: QQC2.AbstractButton.IconOnly
                                    QQC2.ToolTip.text: qsTr("Grupos de modificadores do produto")
                                    Accessible.name: qsTr("Grupos de modificadores do produto")
                                    onClicked: {
                                        gruposProdutoDialog.produtoIdAlvo = model.produtoId
                                        gruposProdutoDialog.produtoNome = model.nome
                                        gruposProdutoDialog.gruposVinculados =
                                            cadastrosController.listarGruposDoProduto(model.produtoId)
                                                .map(function(g) { return g.grupoId })
                                        gruposProdutoDialog.open()
                                    }
                                }
                                QQC2.ToolButton {
                                    icon.name: "edit"
                                    text: qsTr("Editar");
                                    display: QQC2.AbstractButton.IconOnly
                                    QQC2.ToolTip.text: "Editar"
                                    Accessible.name: qsTr("Editar produto")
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
                                            precoGrade: model.precoGrade || "",
                                            fotoPath: model.fotoPath || "",
                                            estacao: model.estacao || "",
                                        })
                                        produtoDialog.open()
                                    }
                                }
                                QQC2.ToolButton {
                                    icon.name: model.ativo ? "edit-delete" : "edit-undo"
                                    text: model.ativo ? qsTr("Desativar") : qsTr("Reativar")
                                    display: QQC2.AbstractButton.IconOnly
                                    QQC2.ToolTip.text: model.ativo ? "Desativar" : "Reativar"
                                    Accessible.name: model.ativo ? "Desativar produto" : "Reativar produto"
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
            }

            // ─── Aba Categorias ───
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.categorias
                    clip: true
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Rectangle {
                        height: cadLinhaB.implicitHeight + Kirigami.Units.smallSpacing * 2
                        radius: Kirigami.Units.smallRadius
                        color: Kirigami.Theme.backgroundColor
                        border.width: 1
                        border.color: Kirigami.Theme.disabledTextColor
                        width: ListView.view.width
                            RowLayout {
                                id: cadLinhaB
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; font.bold: true }
                                QQC2.Label { text: "Setor: " + modelData.setor + "  |  Ordem: " + modelData.ordem; font: Kirigami.Theme.smallFont; color: Kirigami.Theme.disabledTextColor }
                            }
                            QQC2.ToolButton {
                                icon.name: "go-up"
                                text: qsTr("Mover acima");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Mover acima"
                                Accessible.name: qsTr("Mover categoria acima")
                                enabled: index > 0
                                onClicked: page.moverCategoria(index, -1)
                            }
                            QQC2.ToolButton {
                                icon.name: "go-down"
                                text: qsTr("Mover abaixo");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Mover abaixo"
                                Accessible.name: qsTr("Mover categoria abaixo")
                                enabled: index < page.categorias.length - 1
                                onClicked: page.moverCategoria(index, 1)
                            }
                            QQC2.ToolButton {
                                icon.name: "edit"
                                text: qsTr("Editar");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Editar"
                                Accessible.name: qsTr("Editar item")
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
                                text: qsTr("Excluir");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Excluir"
                                Accessible.name: qsTr("Excluir categoria")
                                onClicked: {
                                    var cid = modelData.id
                                    page.pedirConfirmacao("Excluir a categoria \"" + modelData.nome + "\"?", function() {
                                        cadastrosController.excluirCategoria(cid)
                                        page.carregarCategorias()
                                    })
                                }
                            }
                        }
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
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Rectangle {
                        height: cadLinhaC.implicitHeight + Kirigami.Units.smallSpacing * 2
                        radius: Kirigami.Units.smallRadius
                        color: Kirigami.Theme.backgroundColor
                        border.width: 1
                        border.color: Kirigami.Theme.disabledTextColor
                        width: ListView.view.width
                            RowLayout {
                                id: cadLinhaC
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; Layout.fillWidth: true }
                                QQC2.Label {
                                    text: formatarBRL(modelData.preco) + "  |  " + (modelData.categoriaId > 0 ? "Cat #" + modelData.categoriaId : "Global")
                                    font: Kirigami.Theme.smallFont
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }
                            QQC2.ComboBox {
                                Layout.preferredWidth: Kirigami.Units.gridUnit * 9
                                model: page.gruposCombo
                                textRole: "nome"
                                currentIndex: {
                                    var gid = modelData.grupoId || 0
                                    for (var i = 0; i < page.gruposCombo.length; i++)
                                        if (page.gruposCombo[i].id === gid) return i
                                    return 0
                                }
                                onActivated: {
                                    cadastrosController.atribuirAdicionalGrupo(
                                        modelData.id, page.gruposCombo[currentIndex].id)
                                    page.carregarAdicionais()
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit"
                                text: qsTr("Editar");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Editar"
                                Accessible.name: qsTr("Editar item")
                                onClicked: {
                                    adicionalDialog.adicionalId = modelData.id
                                    adicionalDialog.nomeField.text = modelData.nome
                                    adicionalDialog.precoField.text = calculosController.formatarBRL(modelData.preco).replace("R$ ", "")
                                    adicionalDialog.categoriaCombo.currentIndex = page.indiceCategoria(modelData.categoriaId)
                                    adicionalDialog.open()
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                text: qsTr("Desativar");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Desativar"
                                Accessible.name: qsTr("Desativar adicional")
                                onClicked: {
                                    var aid = modelData.id
                                    page.pedirConfirmacao("Desativar o adicional \"" + modelData.nome + "\"?", function() {
                                        cadastrosController.desativarAdicional(aid)
                                        page.carregarAdicionais()
                                    })
                                }
                            }
                        }
                    }
                }
            }

            // ─── Aba Clientes ───
            ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    Kirigami.SearchField {
                        Layout.fillWidth: true
                        placeholderText: qsTr("Buscar cliente por nome, CPF/CNPJ...")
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
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Rectangle {
                        height: cadLinhaD.implicitHeight + Kirigami.Units.smallSpacing * 2
                        radius: Kirigami.Units.smallRadius
                        color: Kirigami.Theme.backgroundColor
                        border.width: 1
                        border.color: Kirigami.Theme.disabledTextColor
                        width: ListView.view.width
                            RowLayout {
                                id: cadLinhaD
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; font.bold: true }
                                QQC2.Label {
                                    text: modelData.tipo + "  |  " + modelData.cpf_cnpj
                                    font: Kirigami.Theme.smallFont
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                text: qsTr("Remover");
                                display: QQC2.AbstractButton.IconOnly
                                QQC2.ToolTip.text: "Remover"
                                Accessible.name: qsTr("Remover cliente")
                                onClicked: {
                                    var clid = modelData.id
                                    page.pedirConfirmacao("Remover o cliente \"" + modelData.nome + "\"?", function() {
                                        clientController.removerCliente(clid)
                                        page.carregarClientes()
                                    })
                                }
                            }
                        }
                    }
                }
            }

            // ─── Aba Modificadores (grupos min/max/free) ───
            ColumnLayout {
                RowLayout {
                    Layout.fillWidth: true
                    QQC2.Button {
                        text: qsTr("Novo grupo")
                        icon.name: "list-add"
                        onClicked: grupoDialog.open()
                    }
                    QQC2.Button {
                        text: qsTr("Atualizar")
                        icon.name: "view-refresh"
                        onClicked: page.carregarGrupos()
                    }
                }
                ListView {
                    visible: page.grupos.length > 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.grupos
                    clip: true
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                    delegate: Rectangle {
                        height: cadLinhaE.implicitHeight + Kirigami.Units.smallSpacing * 2
                        radius: Kirigami.Units.smallRadius
                        color: Kirigami.Theme.backgroundColor
                        border.width: 1
                        border.color: Kirigami.Theme.disabledTextColor
                        width: ListView.view.width
                            RowLayout {
                                id: cadLinhaE
                                anchors.fill: parent
                                anchors.margins: Kirigami.Units.smallSpacing
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: modelData.nome; font.bold: true }
                                QQC2.Label {
                                    text: qsTr("min ") + modelData.minSelect + " · " + qsTr("máx ") + modelData.maxSelect + " · " + qsTr("grátis ") + modelData.freeQty
                                    font: Kirigami.Theme.smallFont
                                    color: Kirigami.Theme.disabledTextColor
                                }
                            }
                        }
                    }
                }
                Kirigami.PlaceholderMessage {
                    visible: page.grupos.length === 0
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    icon.name: "edit-group"
                    text: qsTr("Nenhum grupo de modificadores")
                    explanation: qsTr("Crie grupos como 'Ponto da carne' (obrigatório) e vincule aos produtos")
                }
            }
        }
    }

    Kirigami.Dialog {
        id: grupoDialog
        title: qsTr("Novo grupo de modificadores")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        modal: true
        onOpened: {
            grupoNomeField.text = ""
            grupoMinSpin.value = 0
            grupoMaxSpin.value = 1
            grupoFreeSpin.value = 0
        }
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() {
                return grupoNomeField.text.trim().length > 0
                    && grupoMinSpin.value <= grupoMaxSpin.value
            })
        onAccepted: {
            cadastrosController.criarGrupoModificador(
                grupoNomeField.text, grupoMinSpin.value, grupoMaxSpin.value, grupoFreeSpin.value)
            page.carregarGrupos()
            page.carregarAdicionais()
        }
        ColumnLayout {
            QQC2.TextField { id: grupoNomeField; placeholderText: qsTr("Nome do grupo"); Layout.fillWidth: true }
            QQC2.Label { text: qsTr("Mínimo de opções:") }
            QQC2.SpinBox { id: grupoMinSpin; from: 0; to: 50; value: 0 }
            QQC2.Label { text: qsTr("Máximo de opções:") }
            QQC2.SpinBox { id: grupoMaxSpin; from: 1; to: 50; value: 1 }
            QQC2.Label { text: qsTr("Grátis por item:") }
            QQC2.SpinBox { id: grupoFreeSpin; from: 0; to: 50; value: 0 }
        }
    }

    Kirigami.Dialog {
        id: gruposProdutoDialog
        property int produtoIdAlvo: -1
        property string produtoNome: ""
        property var gruposVinculados: []
        title: qsTr("Grupos do produto")
        standardButtons: Kirigami.Dialog.Close
        preferredWidth: Kirigami.Units.gridUnit * 18
        modal: true
        ColumnLayout {
            QQC2.Label { text: gruposProdutoDialog.produtoNome; font.bold: true }
            Repeater {
                model: page.grupos
                QQC2.CheckBox {
                    text: modelData.nome
                    checked: gruposProdutoDialog.gruposVinculados.indexOf(modelData.id) >= 0
                    // onClicked: trocar o produto recalcula o binding e
                    // onToggled dispararia vincular/desvincular sozinho.
                    onClicked: {
                        if (checked)
                            cadastrosController.vincularGrupoProduto(gruposProdutoDialog.produtoIdAlvo, modelData.id, index)
                        else
                            cadastrosController.desvincularGrupoProduto(gruposProdutoDialog.produtoIdAlvo, modelData.id)
                    }
                }
            }
            Kirigami.PlaceholderMessage {
                visible: page.grupos.length === 0
                Layout.fillWidth: true
                icon.name: "edit-group"
                text: qsTr("Nenhum grupo cadastrado")
            }
        }
    }

    // ─── Diálogo de produto ───
    ProdutoDialog {
        id: produtoDialog
        onProdutoSalvo: function(dados) {
            var gradeJson = page.gradeJsonDe(dados.precoGradeTexto)
            if (dados.produtoId < 0) {
                var novoId = cadastrosController.criarProduto(
                    dados.categoriaId, dados.nome, dados.precoCentavos,
                    dados.ncm, dados.csosnOuCst, dados.cfop,
                    dados.codigoInterno, dados.codigoBarras,
                    dados.unidade, "", dados.aliquotaIcms, dados.aliquotaPis, dados.aliquotaCofins,
                    dados.cstIbsCbs, dados.cClassTrib, dados.aliquotaIbs, dados.aliquotaCbs,
                    gradeJson, dados.estacao || ""
                )
                if (novoId > 0 && dados.fotoCaminho)
                    cadastrosController.definirFotoProduto(novoId, dados.fotoCaminho)
            } else {
                cadastrosController.atualizarProduto(
                    dados.produtoId, dados.nome, dados.precoCentavos,
                    dados.ncm, dados.csosnOuCst, dados.cfop,
                    dados.codigoInterno, dados.codigoBarras,
                    dados.unidade, dados.cest,
                    dados.aliquotaIcms, dados.aliquotaPis, dados.aliquotaCofins,
                    dados.cstIbsCbs, dados.cClassTrib, dados.aliquotaIbs, dados.aliquotaCbs,
                    gradeJson, dados.estacao || ""
                )
                if (dados.fotoCaminho)
                    cadastrosController.definirFotoProduto(dados.produtoId, dados.fotoCaminho)
            }
            produtosModel.refresh()
        }
    }

    // ─── Diálogo de categoria ───
    Kirigami.Dialog {
        id: categoriaDialog
        title: categoriaId < 0 ? "Nova categoria" : "Editar categoria"
        property int categoriaId: -1
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

        property alias nomeField: catNomeField
        property alias setorCombo: catSetorCombo
        property alias ordemField: catOrdemField

        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return catNomeField.text.trim().length > 0 })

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
    Kirigami.Dialog {
        id: adicionalDialog
        title: adicionalId < 0 ? "Novo adicional" : "Editar adicional"
        property int adicionalId: -1
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

        property alias nomeField: advNomeField
        property alias precoField: advPrecoField
        property alias categoriaCombo: advCategoriaCombo

        // Preço pode ser zero (adicional grátis); vazio/nome vazio não salva.
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() {
                return advNomeField.text.trim().length > 0 && advPrecoField.text.trim().length > 0
            })

        onAccepted: {
            var preco = cadastrosController.parseDinheiro(advPrecoField.text)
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
    Kirigami.Dialog {
        id: clienteDialog
        title: qsTr("Novo cliente")
        // Zera os campos a cada abertura: sem isso o cliente anterior vira duplicata
        onOpened: {
            tipoCombo.currentIndex = 0
            docField.text = ""
            nomeField.text = ""
            ieCombo.currentIndex = 0
            ieField.text = ""
            telField.text = ""
            emailField.text = ""
            cepField.text = ""
            ufField.text = "PB"
            endField.text = ""
            numField.text = ""
            bairroField.text = ""
            munField.text = ""
            ibgeField.text = ""
        }
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 20
        preferredHeight: Kirigami.Units.gridUnit * 30
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() {
                return nomeField.text.trim().length > 0
                    && calculosController.documentoValido(docField.text.trim())
            })

        onAccepted: {
            clientController.criarCliente(
                tipoCombo.currentText, docField.text, nomeField.text, "",
                ieCombo.currentIndex, ieField.text, telField.text, emailField.text,
                cepField.text, endField.text, numField.text, "",
                bairroField.text, munField.text, ibgeField.text, ufField.text
            )
            page.carregarClientes()
        }

        QQC2.ScrollView {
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

    Kirigami.PromptDialog {
        id: confirmarDialog
        title: qsTr("Confirmar")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        property var acao: null
        onAccepted: { if (acao) acao(); acao = null }
        onRejected: acao = null
    }

    Connections {
        target: cadastrosController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
    }

    Connections {
        target: clientController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
    }
}
