import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Estoque"

    property var insumos: []
    property var abaixoMinimo: []
    property int insumoSelecionadoId: -1
    property var movimentacoes: []

    function carregar() {
        insumos = estoqueController.listarInsumos()
        abaixoMinimo = estoqueController.listarAbaixoMinimo()
    }

    Component.onCompleted: carregar()

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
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
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: "Controle de Estoque"
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
        }

        // Alerta de insumos abaixo do mínimo
        Kirigami.InlineMessage {
            visible: abaixoMinimo.length > 0
            type: Kirigami.MessageType.Warning
            text: abaixoMinimo.length + " insumo(s) abaixo do estoque mínimo"
            Layout.fillWidth: true
            icon: Kirigami.Icon { source: "data-warning" }
        }

        // Lista de insumos
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Insumos & Saldo"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                model: page.insumos
                clip: true
                delegate: RowLayout {
                    QQC2.Label {
                        text: modelData.nome
                        Layout.fillWidth: true
                        font.bold: true
                        color: modelData.abaixo_minimo ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
                    }
                    QQC2.Label {
                        text: modelData.estoque_atual + " " + modelData.unidade
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                    }
                    QQC2.Label {
                        text: "Min: " + modelData.estoque_minimo
                        Layout.preferredWidth: Kirigami.Units.gridUnit * 8
                    }
                    QQC2.Button {
                        text: "Mov"
                        onClicked: {
                            page.insumoSelecionadoId = modelData.id
                            page.movimentacoes = estoqueController.listarMovimentacoes(modelData.id)
                            movDialog.open()
                        }
                    }
                }
            }
        }

        // Botões de ação
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Novo Insumo"
                icon.name: "list-add"
                Layout.fillWidth: true
                onClicked: novoInsumoDialog.open()
            }
            QQC2.Button {
                text: "Importar XML"
                icon.name: "document-import"
                Layout.fillWidth: true
                onClicked: importarXmlDialog.open()
            }
            QQC2.Button {
                text: "Atualizar"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregar()
            }
        }
    }

    // Diálogo de importar XML de compra
    QQC2.Dialog {
        id: importarXmlDialog
        title: "Importar XML de NF-e de Compra"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onAccepted: {
            var resultado = estoqueController.importarXmlCompra(
                caminhoXmlField.text, 1 // usuario_id —TODO: pegar do contexto
            )
            if (resultado) {
                sucessoMsg.text = "Compra importada: " + resultado.fornecedor
                sucessoMsg.visible = true
                page.carregar()
            }
        }

        ColumnLayout {
            QQC2.Label {
                text: "Selecione o arquivo XML da NF-e de fornecedor"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            QQC2.TextField {
                id: caminhoXmlField
                placeholderText: "/caminho/para/nfe.xml"
                Layout.fillWidth: true
            }
            QQC2.Button {
                text: "Procurar..."
                icon.name: "document-open"
                onClicked: {
                    // TODO: abrir file dialog nativo
                    caminhoXmlField.text = "/caminho/exemplo.xml"
                }
            }
        }
    }

    // Diálogo de novo insumo
    QQC2.Dialog {
        id: novoInsumoDialog
        title: "Novo Insumo"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onAccepted: {
            estoqueController.criarInsumo(
                nomeField.text, unidadeCombo.currentText,
                estoqueField.text, minimoField.text, 0
            )
            page.carregar()
        }

        ColumnLayout {
            QQC2.TextField { id: nomeField; placeholderText: "Nome do insumo"; Layout.fillWidth: true }
            QQC2.ComboBox {
                id: unidadeCombo
                model: ["UN", "KG", "G", "L", "ML"]
                Layout.fillWidth: true
            }
            QQC2.TextField { id: estoqueField; placeholderText: "Estoque inicial"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: minimoField; placeholderText: "Estoque mínimo"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
        }
    }

    // Diálogo de movimentação
    QQC2.Dialog {
        id: movDialog
        title: "Movimentações"
        standardButtons: QQC2.Dialog.Close
        width: Kirigami.Units.gridUnit * 20

        ColumnLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Histórico de Movimentações"; font.bold: true }
            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: page.movimentacoes
                clip: true
                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    RowLayout {
                        QQC2.Label { text: modelData.tipo; font.bold: true; Layout.fillWidth: true }
                        QQC2.Label { text: modelData.quantidade; Layout.alignment: Qt.AlignRight }
                    }
                    QQC2.Label { text: modelData.motivo; font.pixelSize: Kirigami.Units.gridUnit * 0.9 }
                    QQC2.Label { text: modelData.criado_em; font.pixelSize: Kirigami.Units.gridUnit * 0.8; color: Kirigami.Theme.disabledTextColor }
                }
            }
            RowLayout {
                QQC2.Button {
                    text: "Entrada"
                    onClicked: movInputDialog.tipo = "entrada_compra"; movInputDialog.open()
                }
                QQC2.Button {
                    text: "Ajuste"
                    onClicked: movInputDialog.tipo = "ajuste"; movInputDialog.open()
                }
                QQC2.Button {
                    text: "Perda"
                    onClicked: movInputDialog.tipo = "perda"; movInputDialog.open()
                }
            }
        }
    }

    // Diálogo de entrada de movimentação
    QQC2.Dialog {
        id: movInputDialog
        title: "Registrar Movimentação"
        property string tipo: ""
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            estoqueController.registrarMovimentacao(
                page.insumoSelecionadoId, tipo,
                parseFloat(qtdField.text) || 0, motivoField.text
            )
            page.movimentacoes = estoqueController.listarMovimentacoes(page.insumoSelecionadoId)
            page.carregar()
        }

        ColumnLayout {
            QQC2.TextField { id: qtdField; placeholderText: "Quantidade"; inputMethodHints: Qt.ImhFormattedNumbersOnly; Layout.fillWidth: true }
            QQC2.TextField { id: motivoField; placeholderText: "Motivo"; Layout.fillWidth: true }
        }
    }

    Connections {
        target: estoqueController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
        function onEstoqueAlterado() { page.carregar() }
    }
}
