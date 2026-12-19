import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Venda"

    property var categorias: []
    property var adicionais: []
    property int categoriaSelecionada: 0  // 0 = todas

    function focarBusca() {
        searchField.forceActiveFocus()
    }

    Component.onCompleted: {
        categorias = produtosModel.listarCategorias()
        adicionais = cadastrosController.listarAdicionais()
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
                    produtosModel.busca = text
                    produtosModel.categoriaId = page.categoriaSelecionada
                }
                Keys.onReturnPressed: {
                    if (text.length > 0) {
                        var result = produtosModel.produtoPorCodigo(text)
                        if (result) {
                            carrinhoModel.adicionar(result.produtoId, 1)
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
                        produtosModel.categoriaId = modelData.id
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
                model: produtosModel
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
                        carrinhoModel.adicionar(model.produtoId, 1)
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
                    model: carrinhoModel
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
                                        if (novaQtd <= 0) carrinhoModel.remover(index)
                                        else carrinhoModel.alterarQuantidade(index, novaQtd)
                                    }
                                }
                                QQC2.Label { text: model.qtd; Layout.alignment: Qt.AlignHCenter }
                                QQC2.ToolButton {
                                    icon.name: "list-add"
                                    onClicked: carrinhoModel.alterarQuantidade(index, model.qtd + 1)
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
                                    onClicked: {
                                        if (model.enviadoCozinha) {
                                            cancelItemDialog.itemIndex = index
                                            cancelItemDialog.open()
                                        } else {
                                            carrinhoModel.remover(index)
                                        }
                                    }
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
                    QQC2.Label { text: carrinhoModel.subtotalTexto; font.bold: true }

                    QQC2.Label { text: "Desconto:" }
                    QQC2.Label { text: carrinhoModel.descontoTexto }

                    QQC2.Label { text: "Taxa de serviço:" }
                    QQC2.Label { text: carrinhoModel.taxaServicoTexto }

                    Kirigami.Separator { Layout.columnSpan: 2; Layout.fillWidth: true }

                    QQC2.Label { text: "TOTAL:"; font.bold: true; font.pixelSize: Kirigami.Units.gridUnit * 1.2 }
                    QQC2.Label {
                        text: carrinhoModel.totalTexto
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
                        onClicked: pdvController.enviarParaCozinha()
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

    // Dialog de cancelamento de item já enviado
    QQC2.Dialog {
        id: cancelItemDialog
        title: "Cancelar item enviado"
        property int itemIndex: -1
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onAccepted: {
            if (itemIndex >= 0 && motivoField.text.trim().length >= 5) {
                // Pega o item_id do carrinho
                var itemId = carrinhoModel.data(carrinhoModel.index(itemIndex, 0), 1) // ProdutoId role
                // Para cancelar por item_id do banco, precisamos do ID do item
                // Usa o índice para obter o item_id via modelo
                pdvController.cancelarItem(itemIndex, motivoField.text)
                carrinhoModel.remover(itemIndex)
                motivoField.text = ""
            } else {
                erroMsg.text = "Motivo deve ter pelo menos 5 caracteres"
                erroMsg.visible = true
            }
        }

        ColumnLayout {
            QQC2.Label { text: "Motivo do cancelamento:"; font.bold: true }
            QQC2.TextField {
                id: motivoField
                placeholderText: "Ex: cliente desistiu, erro no preparo..."
                Layout.fillWidth: true
            }
            QQC2.Label {
                text: "Este item já foi enviado à cozinha. Um ticket de cancelamento será impresso."
                color: Kirigami.Theme.warningTextColor
                wrapMode: Text.WordWrap
                font.pixelSize: Kirigami.Units.gridUnit * 0.8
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
            if (itemIndex >= 0) {
                obsField.text = carrinhoModel.obterObservacao(itemIndex)
            }
        }

        onAccepted: {
            if (itemIndex >= 0) {
                carrinhoModel.definirObservacao(itemIndex, obsField.text)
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
            // Lista de adicionais disponíveis (do banco via CadastrosController)
            ListView {
                id: advList
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.adicionais
                delegate: QQC2.CheckBox {
                    text: modelData.nome + " (R$ " + (modelData.preco/100).toFixed(2) + ")"
                    checked: itemDialog.itemIndex >= 0 && carrinhoModel.temAdicional(itemDialog.itemIndex, modelData.id)
                    onToggled: {
                        if (itemDialog.itemIndex < 0) return
                        if (checked) {
                            carrinhoModel.adicionarAdicional(itemDialog.itemIndex, modelData.id)
                        } else {
                            carrinhoModel.removerAdicional(itemDialog.itemIndex, modelData.id)
                        }
                    }
                }
            }
        }
    }
}
