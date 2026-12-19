import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.Dialog {
    id: root

    property int row: -1
    property string itemNome: ""
    property string observacaoAtual: ""
    property var adicionaisDisponiveis: []
    property var adicionaisAtuais: []
    property int descontoAtualCentavos: 0
    property int categoriaProdutoId: 0  // 0 = todos

    title: "Detalhes do item"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 20
    modal: true

    signal detalhesConfirmados(int row, string observacao, var adicionaisIds, int descontoCentavos)

    function adicionaisFiltrados() {
        if (categoriaProdutoId === 0) return adicionaisDisponiveis
        return adicionaisDisponiveis.filter(function(a) {
            return a.categoriaId === categoriaProdutoId || a.categoriaId === 0
        })
    }

    onAccepted: {
        var ids = []
        for (var i = 0; i < adicionaisCheckboxes.children.length; i++) {
            var child = adicionaisCheckboxes.children[i]
            if (child instanceof QQC2.CheckBox && child.checked) {
                ids.push(child.adicionalId)
            }
        }
        var descTxt = descontoField.text.replace(/\./g, "").replace(",", ".")
        var descCent = Math.round((parseFloat(descTxt) || 0) * 100)
        root.detalhesConfirmados(root.row, obsField.text, ids, descCent)
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: root.itemNome
            font.bold: true
            font: Kirigami.Theme.defaultFont
        }

        // Observações rápidas
        QQC2.Label { text: "Observações rápidas:"; font.bold: true }
        Flow {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            Repeater {
                model: ["Sem cebola", "Sem gelo", "Bem passado", "Para viagem", "Sem molho"]
                delegate: QQC2.Button {
                    text: modelData
                    onClicked: {
                        var atual = obsField.text
                        if (atual.length > 0) atual += ", "
                        obsField.text = atual + modelData
                    }
                }
            }
        }

        QQC2.TextField {
            id: obsField
            text: root.observacaoAtual
            placeholderText: "Observação livre..."
            Layout.fillWidth: true
        }

        // Adicionais (filtrados por categoria do produto)
        QQC2.Label {
            text: "Adicionais:"
            font.bold: true
            visible: adicionaisFiltrados().length > 0
        }
        ColumnLayout {
            id: adicionaisCheckboxes
            Layout.fillWidth: true
            visible: adicionaisFiltrados().length > 0
            Repeater {
                model: adicionaisFiltrados()
                delegate: QQC2.CheckBox {
                    property int adicionalId: modelData.id
                    text: modelData.nome + "  (+R$ " + (modelData.precoCentavos / 100).toFixed(2).replace(".", ",") + ")"
                    checked: root.adicionaisAtuais.some(function(a) { return a.id === modelData.id })
                }
            }
        }

        // Desconto do item
        QQC2.Label { text: "Desconto no item (R$):"; font.bold: true }
        QQC2.TextField {
            id: descontoField
            text: (root.descontoAtualCentavos / 100).toFixed(2).replace(".", ",")
            placeholderText: "0,00"
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
        }
    }
}
