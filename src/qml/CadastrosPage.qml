import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Cadastros"

    property var categorias: []
    property var adicionais: []

    function carregarCategorias() {
        categorias = cadastrosController.listarCategorias()
    }

    function carregarAdicionais() {
        adicionais = cadastrosController.listarAdicionais()
    }

    Component.onCompleted: {
        carregarCategorias()
        carregarAdicionais()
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
        }

        QQC2.StackLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            currentIndex: tabBar.currentIndex

            // Produtos
            ColumnLayout {
                Kirigami.SearchField {
                    Layout.fillWidth: true
                    placeholderText: "Buscar produto..."
                    onTextChanged: produtosModel.busca = text
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: produtosModel
                    clip: true
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: model.nome; font.bold: true }
                                QQC2.Label { text: model.precoTexto + "  |  " + model.codigoInterno }
                                RowLayout {
                                    QQC2.Label {
                                        text: "Custo: " + model.custoTexto
                                        visible: model.custoCentavos > 0
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.9
                                    }
                                    QQC2.Label {
                                        text: "Margem: " + model.margemPercentual + "%"
                                        visible: model.margemPercentual > 0
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.9
                                        color: model.margemPercentual < 30
                                            ? Kirigami.Theme.negativeTextColor
                                            : Kirigami.Theme.positiveTextColor
                                    }
                                    QQC2.Label {
                                        text: "📦 Estoque"
                                        visible: model.controlaEstoque
                                        font.pixelSize: Kirigami.Units.gridUnit * 0.9
                                    }
                                }
                            }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
                                onClicked: cadastrosController.desativarProduto(model.produtoId)
                            }
                        }
                    }
                }
                QQC2.Button {
                    text: "Novo produto"
                    icon.name: "list-add"
                    Layout.fillWidth: true
                    onClicked: produtoDialog.open()
                }
            }

            // Categorias
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.categorias
                    clip: true
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            QQC2.Label { text: modelData.nome; Layout.fillWidth: true; font.bold: true }
                            QQC2.Label { text: modelData.setor }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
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
                    onClicked: categoriaDialog.open()
                }
            }

            // Adicionais
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.adicionais
                    clip: true
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            QQC2.Label { text: modelData.nome; Layout.fillWidth: true }
                            QQC2.Label { text: "R$ " + (modelData.preco / 100).toFixed(2) }
                            QQC2.ToolButton {
                                icon.name: "edit-delete"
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
                    onClicked: adicionalDialog.open()
                }
            }
        }
    }

    // Dialog de novo produto
    QQC2.Dialog {
        id: produtoDialog
        title: "Novo produto"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 20

        onAccepted: {
            var preco = Math.round(parseFloat(precoField.text.replace(",", ".")) * 100)
            cadastrosController.criarProduto(
                1, nomeField.text, preco, ncmField.text, csosnField.text,
                cfopField.text, codigoField.text, barrasField.text,
                "UN", "", 0.0, 0.0, 0.0,
                cstIbsCbsField.text, cClassTribField.text,
                parseFloat(aliqIbsField.text.replace(",", ".")) || 0.0,
                parseFloat(aliqCbsField.text.replace(",", ".")) || 0.0
            )
            produtosModel.refresh()
        }

        ColumnLayout {
            QQC2.TextField { id: nomeField; placeholderText: "Nome"; Layout.fillWidth: true }
            QQC2.TextField { id: precoField; placeholderText: "Preço (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: codigoField; placeholderText: "Código interno"; Layout.fillWidth: true }
            QQC2.TextField { id: barrasField; placeholderText: "Código de barras"; Layout.fillWidth: true }
            QQC2.TextField { id: ncmField; placeholderText: "NCM"; Layout.fillWidth: true }
            QQC2.TextField { id: cfopField; placeholderText: "CFOP"; text: "5102"; Layout.fillWidth: true }
            QQC2.TextField { id: csosnField; placeholderText: "CSOSN/CST"; text: "102"; Layout.fillWidth: true }
            QQC2.Label { text: "Reforma Tributária (IBS/CBS):"; font.bold: true; Layout.topMargin: Kirigami.Units.smallSpacing }
            QQC2.TextField { id: cstIbsCbsField; placeholderText: "CST IBS/CBS"; Layout.fillWidth: true }
            QQC2.TextField { id: cClassTribField; placeholderText: "cClassTrib"; Layout.fillWidth: true }
            QQC2.TextField { id: aliqIbsField; placeholderText: "Alíquota IBS (%)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: aliqCbsField; placeholderText: "Alíquota CBS (%)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
        }
    }

    // Dialog de nova categoria
    QQC2.Dialog {
        id: categoriaDialog
        title: "Nova categoria"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            cadastrosController.criarCategoria(catNomeField.text, "cozinha", 0)
            page.carregarCategorias()
        }

        ColumnLayout {
            QQC2.TextField { id: catNomeField; placeholderText: "Nome da categoria"; Layout.fillWidth: true }
        }
    }

    // Dialog de novo adicional
    QQC2.Dialog {
        id: adicionalDialog
        title: "Novo adicional"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var preco = Math.round(parseFloat(advPrecoField.text.replace(",", ".")) * 100)
            cadastrosController.criarAdicional(advNomeField.text, preco, 0)
            page.carregarAdicionais()
        }

        ColumnLayout {
            QQC2.TextField { id: advNomeField; placeholderText: "Nome do adicional"; Layout.fillWidth: true }
            QQC2.TextField { id: advPrecoField; placeholderText: "Preço (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
        }
    }

    Connections {
        target: cadastrosController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
    }
}
