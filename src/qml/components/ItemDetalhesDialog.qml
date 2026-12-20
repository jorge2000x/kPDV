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
    property bool usarGrupos: false  // adicionais já vêm filtrados pelos grupos do produto

    title: qsTr("Detalhes do item")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 20
    modal: true

    signal detalhesConfirmados(int row, string observacao, var adicionaisIds, int descontoCentavos)

    function adicionaisFiltrados() {
        var base = (usarGrupos || categoriaProdutoId === 0)
            ? adicionaisDisponiveis
            : adicionaisDisponiveis.filter(function(a) {
                return a.categoriaId === categoriaProdutoId || a.categoriaId === 0
            })
        // Adicionais já no item mas fora da lista ofertável (ex.: categoria,
        // produto com grupos) continuam visíveis/marcados — confirmar o
        // diálogo não os remove em silêncio.
        var idsBase = base.map(function(a) { return a.id })
        var extras = adicionaisAtuais
            .filter(function(a) {
                var aid = a.id !== undefined ? a.id : a.adicionalId
                return aid !== undefined && idsBase.indexOf(aid) < 0
            })
            .map(function(a) {
                return {
                    "id": a.id !== undefined ? a.id : a.adicionalId,
                    "nome": a.nome,
                    "precoCentavos": a.precoCentavos !== undefined ? a.precoCentavos : (a.preco || 0),
                    "categoriaId": 0
                }
            })
        return base.concat(extras)
    }

    onAccepted: {
        var ids = []
        for (var i = 0; i < adicionaisCheckboxes.children.length; i++) {
            var child = adicionaisCheckboxes.children[i]
            if (child instanceof QQC2.CheckBox && child.checked) {
                ids.push(child.adicionalId)
            }
        }
        var descCent = calculosController.parseDinheiro(descontoField.text)
        root.detalhesConfirmados(root.row, obsField.text, ids, descCent)
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: root.itemNome
            font.bold: true
        }

        // Observações rápidas
        Kirigami.Heading { level: 4; text: qsTr("Observações rápidas:") }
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
            placeholderText: qsTr("Observação livre...")
            Layout.fillWidth: true
        }

        // Adicionais (filtrados por categoria do produto)
        Kirigami.Heading {
            level: 4
            text: qsTr("Adicionais:")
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
                    text: modelData.nome + "  (+R$ " + (((modelData.precoCentavos !== undefined ? modelData.precoCentavos : modelData.preco) || 0) / 100).toFixed(2).replace(".", ",") + ")"
                    checked: root.adicionaisAtuais.some(function(a) {
                        return (a.id !== undefined ? a.id : a.adicionalId) === modelData.id
                    })
                }
            }
        }

        // Desconto do item
        Kirigami.Heading { level: 4; text: qsTr("Desconto no item (R$):") }
        QQC2.TextField {
            id: descontoField
            text: (root.descontoAtualCentavos / 100).toFixed(2).replace(".", ",")
            placeholderText: qsTr("0,00")
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
        }
    }
}
