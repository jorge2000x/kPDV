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

    function fecharEEmitir() {
        // Delegação para a FechamentoPage
        applicationWindow().irPara("FechamentoPage.qml")
    }

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // Coluna esquerda: busca + produtos
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Kirigami.Units.smallSpacing

            Kirigami.SearchField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: "Buscar produto (F4)..."
                onTextChanged: {
                    if (page.produtosModel) page.produtosModel.busca = text
                }
                Keys.onReturnPressed: {
                    if (page.pdvController && text.length > 0) {
                        var result = page.produtosModel.produtoPorCodigo(text)
                        if (result) {
                            if (page.carrinhoModel) page.carrinhoModel.adicionar(result.produtoId, 1)
                            text = ""
                        }
                    }
                }
            }

            // Grid de produtos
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
                    contentItem: RowLayout {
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
                        }
                        QQC2.Label {
                            text: model.subtotalTexto
                            font.bold: true
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-delete"
                            onClicked: page.carrinhoModel.remover(index)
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
                        // Fonte única de verdade: pdvController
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
