import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Venda"

    property var produtosModel: null
    property var carrinhoModel: null
    property var pdvController: null
    property var conn: null

    property var categorias: []
    property int categoriaSelecionada: 0  // 0 = todas

    function focarBusca() {
        searchField.forceActiveFocus()
    }

    function carregarCategorias() {
        // Carrega categorias do banco
        if (page.conn) {
            var stmt = page.conn.prepare("SELECT id, nome FROM categorias ORDER BY ordem, nome")
            var cats = [{ id: 0, nome: "Todas" }]
            for (var row = stmt.execute(); row; row = stmt.execute()) {
                cats.push({ id: row.values[0], nome: row.values[1] })
            }
            stmt.finish()
            page.categorias = cats
        }
    }

    Component.onCompleted: page.carregarCategorias()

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
        spacing: Kirigami.Units.smallSpacing

        // Busca + filtro de categoria
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.SearchField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: "Buscar produto (F4)..."
                onTextChanged: {
                    if (page.produtosModel) {
                        page.produtosModel.busca = text
                        page.produtosModel.categoriaId = page.categoriaSelecionada
                    }
                }
                Keys.onReturnPressed: {
                    if (page.pdvController && text.length > 0 && page.produtosModel) {
                        var result = page.produtosModel.produtoPorCodigo(text)
                        if (result && page.carrinhoModel) {
                            page.carrinhoModel.adicionar(result.produtoId, 1)
                            text = ""
                        }
                    }
                }
            }
        }

        // Chips de categoria (filtro)
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            Repeater {
                model: page.categorias
                delegate: QQC2.Button {
                    text: modelData.nome
                    checkable: true
                    checked: page.categoriaSelecionada === modelData.id
                    onClicked: {
                        page.categoriaSelecionada = modelData.id
                        if (page.produtosModel) page.produtosModel.categoriaId = modelData.id
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Kirigami.Units.largeSpacing

            // Coluna esquerda: grid de produtos
            GridView {
                id: productGrid
                Layout.fillWidth: true
                Layout.fillHeight: true
                cellWidth: width / 3
                cellHeight: Kirigami.Units.gridUnit * 6
                model: page.produtosModel
                cacheBuffer: 200
                reuseItems: true

                delegate: Kirigami.Card {
                    width: productGrid.cellWidth - Kirigami.Units.smallSpacing
                    height: productGrid.cellHeight - Kirigami.Units.smallSpacing

                    contentItem: ColumnLayout {
                        QQC2.Label {
                            text: model.nome
                            elide: Text.ElideRight
                            Layout.fillWidth: true
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: model.precoTexto
                            font.bold: true
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }

                    onClicked: {
                        if (page.carrinhoModel) {
                            page.carrinhoModel.adicionar(model.produtoId, 1)
                        }
                    }
                }
            }

            // Coluna direita: carrinho
            ColumnLayout {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 14
                Layout.fillHeight: true
                spacing: Kirigami.Units.smallSpacing

                QQC2.Label {
                    text: "Comanda"
                    font.bold: true
                    font.pixelSize: Kirigami.Units.gridUnit * 1.2
                }

                ListView {
                    id: cartList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.carrinhoModel
                    clip: true
                    reuseItems: true

                    delegate: Kirigami.Card {
                        width: cartList.width
                        contentItem: ColumnLayout {
                            RowLayout {
                                Layout.fillWidth: true
                                ColumnLayout {
                                    Layout.fillWidth: true
                                    QQC2.Label { text: model.nome; elide: Text.ElideRight; Layout.fillWidth: true }
                                    QQC2.Label {
                                        text: model.qtd + "x " + model.precoUnitTexto
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.8
                                    }
                                    QQC2.Label {
                                        visible: model.observacao !== ""
                                        text: "Obs: " + model.observacao
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.7
                                        color: Kirigami.Theme.highlightColor
                                    }
                                    // Adicionais
                                    Repeater {
                                        model: model.adicionais
                                        delegate: QQC2.Label {
                                            text: "+ " + modelData.nome
                                            font.pixelSize: Kirigami.Units.gridUnit * 0.7
                                            color: Kirigami.Theme.disabledTextColor
                                        }
                                    }
                                }
                                QQC2.Label {
                                    text: model.subtotalTexto
                                    font.bold: true
                                }
                            }
                            // Controles de quantidade
                            RowLayout {
                                Layout.fillWidth: true
                                QQC2.ToolButton {
                                    icon.name: "list-remove"
                                    onClicked: {
                                        var novaQtd = model.qtd - 1
                                        if (novaQtd <= 0) page.carrinhoModel.remover(index)
                                        else page.carrinhoModel.alterarQuantidade(index, novaQtd)
                                    }
                                }
                                QQC2.Label { text: model.qtd; Layout.alignment: Qt.AlignHCenter }
                                QQC2.ToolButton {
                                    icon.name: "list-add"
                                    onClicked: page.carrinhoModel.alterarQuantidade(index, model.qtd + 1)
                                }
                                Item { Layout.fillWidth: true }
                                QQC2.ToolButton {
                                    icon.name: "settings-configure"
                                    ToolTip.text: "Adicionar adicional/observação"
                                    onClicked: {
                                        itemDialog.itemIndex = index
                                        itemDialog.open()
                                    }
                                }
                                QQC2.ToolButton {
                                    icon.name: "edit-delete"
                                    onClicked: page.carrinhoModel.remover(index)
                                }
                            }
                        }
                    }
                }

                // Totais
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: Kirigami.Units.largeSpacing

                    QQC2.Label { text: "Subtotal:" }
                    QQC2.Label { text: page.carrinhoModel ? page.carrinhoModel.subtotalTexto : "R$ 0,00"; font.bold: true }

                    QQC2.Label { text: "Desconto:" }
                    QQC2.Label { text: page.carrinhoModel ? page.carrinhoModel.descontoTexto : "R$ 0,00" }

                    QQC2.Label { text: "Taxa de serviço:" }
                    QQC2.Label { text: page.carrinhoModel ? page.carrinhoModel.taxaServicoTexto : "R$ 0,00" }

                    Kirigami.Separator { Layout.columnSpan: 2; Layout.fillWidth: true }

                    QQC2.Label { text: "TOTAL:"; font.bold: true; font.pixelSize: Kirigami.Units.gridUnit * 1.2 }
                    QQC2.Label {
                        text: page.carrinhoModel ? page.carrinhoModel.totalTexto : "R$ 0,00"
                        font.bold: true
                        font.pixelSize: Kirigami.Units.gridUnit * 1.2
                        color: Kirigami.Theme.highlightColor
                    }
                }

                // Botões de ação
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Kirigami.Units.smallSpacing

                    QQC2.Button {
                        text: "Enviar cozinha"
                        icon.name: "document-send"
                        Layout.fillWidth: true
                        onClicked: {
                            if (page.pdvController) page.pdvController.enviarParaCozinha()
                        }
                    }

                    QQC2.Button {
                        text: "Fechar (F8)"
                        icon.name: "go-next"
                        Layout.fillWidth: true
                        highlighted: true
                        onClicked: applicationWindow().irPara("FechamentoPage.qml")
                    }
                }
            }
        }
    }

    // Dialog de adicionais e observação
    QQC2.Dialog {
        id: itemDialog
        title: "Item"
        property int itemIndex: -1
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onOpened: {
            if (page.carrinhoModel && itemIndex >= 0) {
                obsField.text = page.carrinhoModel.data(page.carrinhoModel.index(itemIndex, 0), 8) || ""
            }
        }

        onAccepted: {
            if (page.carrinhoModel && itemIndex >= 0) {
                page.carrinhoModel.definirObservacao(itemIndex, obsField.text)
            }
        }

        ColumnLayout {
            spacing: Kirigami.Units.smallSpacing

            QQC2.Label { text: "Observação:"; font.bold: true }
            QQC2.TextField {
                id: obsField
                placeholderText: "Ex: sem cebola, bem passado..."
                Layout.fillWidth: true
            }

            QQC2.Label { text: "Adicionais:"; font.bold: true; Layout.topMargin: Kirigami.Units.smallSpacing }
            // Lista de adicionais disponíveis (carregada do banco)
            ListView {
                id: advList
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: ListModel {
                    ListElement { nome: "Bacon extra"; preco: 500 }
                    ListElement { nome: "Queijo extra"; preco: 300 }
                }
                delegate: QQC2.CheckBox {
                    text: model.nome + " (R$ " + (model.preco/100).toFixed(2) + ")"
                    onToggled: {
                        // Adiciona/remove adicional no item
                        if (page.carrinhoModel && itemIndex >= 0) {
                            if (checked) page.carrinhoModel.adicionarAdicional(itemIndex, model.preco)
                        }
                    }
                }
            }
        }
    }
}
