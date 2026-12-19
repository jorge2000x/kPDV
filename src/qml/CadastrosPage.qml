import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Cadastros"

    property var produtosModel: null
    property var conn: null

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // Abas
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
                    onTextChanged: page.produtosModel.busca = text
                }
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: page.produtosModel
                    clip: true
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            ColumnLayout {
                                Layout.fillWidth: true
                                QQC2.Label { text: model.nome; font.bold: true }
                                QQC2.Label { text: model.precoTexto + "  |  " + model.codigoInterno }
                            }
                            QQC2.ToolButton { icon.name: "edit"; onClicked: { /* editar */ } }
                            QQC2.ToolButton { icon.name: "edit-delete"; onClicked: { /* desativar */ } }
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
                    model: ListModel {
                        ListElement { nome: "Lanches"; setor: "cozinha" }
                        ListElement { nome: "Bebidas"; setor: "bar" }
                    }
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            QQC2.Label { text: model.nome; Layout.fillWidth: true }
                            QQC2.Label { text: model.setor }
                        }
                    }
                }
                QQC2.Button { text: "Nova categoria"; icon.name: "list-add"; Layout.fillWidth: true }
            }

            // Adicionais
            ColumnLayout {
                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    model: ListModel {
                        ListElement { nome: "Bacon extra"; preco: "R$ 5,00" }
                        ListElement { nome: "Queijo extra"; preco: "R$ 3,00" }
                    }
                    delegate: Kirigami.Card {
                        width: ListView.view.width
                        contentItem: RowLayout {
                            QQC2.Label { text: model.nome; Layout.fillWidth: true }
                            QQC2.Label { text: model.preco }
                        }
                    }
                }
                QQC2.Button { text: "Novo adicional"; icon.name: "list-add"; Layout.fillWidth: true }
            }
        }
    }

    // Dialog de novo produto
    QQC2.Dialog {
        id: produtoDialog
        title: "Novo produto"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 20

        onAccepted: { /* salvar produto */ }

        ColumnLayout {
            QQC2.TextField { placeholderText: "Nome"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "Preço (R$)"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "Código interno"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "Código de barras"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "NCM"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "CFOP"; text: "5102"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "CSOSN/CST"; text: "102"; Layout.fillWidth: true }
        }
    }
}
