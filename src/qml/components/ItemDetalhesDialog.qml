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

    title: qsTr("Detalhes do item")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 20
    modal: true

    signal detalhesConfirmados(int row, string observacao, var adicionaisIds, int descontoCentavos)

    // Lista exibida: os adicionais ofertáveis do produto (o backend já filtra
    // por grupos/categoria) + os já presentes no item que saíram dessa lista,
    // para que apareçam marcados e não sejam removidos em silêncio.
    function adicionaisMostrados() {
        var ids = adicionaisDisponiveis.map(function(a) { return a.id })
        var extras = adicionaisAtuais
            .filter(function(a) {
                var aid = a.id !== undefined ? a.id : a.adicionalId
                return aid !== undefined && ids.indexOf(aid) < 0
            })
            .map(function(a) {
                return {
                    "id": a.id !== undefined ? a.id : a.adicionalId,
                    "nome": a.nome,
                    "precoCentavos": a.precoCentavos !== undefined ? a.precoCentavos : (a.preco || 0)
                }
            })
        return adicionaisDisponiveis.concat(extras)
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
            visible: adicionaisMostrados().length > 0
        }
        ColumnLayout {
            id: adicionaisCheckboxes
            Layout.fillWidth: true
            visible: adicionaisMostrados().length > 0
            Repeater {
                model: adicionaisMostrados()
                delegate: QQC2.CheckBox {
                    property int adicionalId: modelData.id
                    text: modelData.nome + "  (+" + calculosController.formatarBRL((modelData.precoCentavos !== undefined ? modelData.precoCentavos : modelData.preco) || 0) + ")"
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
            text: calculosController.formatarBRL(root.descontoAtualCentavos).replace("R$ ", "")
            placeholderText: qsTr("0,00")
            inputMethodHints: Qt.ImhFormattedNumbersOnly
            Layout.fillWidth: true
        }
    }
}
