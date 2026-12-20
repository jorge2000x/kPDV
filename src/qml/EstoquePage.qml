import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv
import "components"

Kirigami.Page {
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

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: carregar()

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: "Novo Insumo"
            icon.name: "list-add"
            onTriggered: novoInsumoDialog.open()
        },
        Kirigami.Action {
            text: "Importar XML"
            icon.name: "document-import"
            onTriggered: importarXmlDialog.open()
        }
    ]

    // ─── Header: alertas ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: abaixoMinimo.length > 0
            type: Kirigami.MessageType.Warning
            text: abaixoMinimo.length + " insumo(s) abaixo do estoque mínimo"
            Layout.fillWidth: true
            icon.name: "data-warning"
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 2
            text: "Controle de Estoque"
        }

        // ─── Lista de insumos ───
        FormCard.FormHeader { title: "Insumos & Saldo" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                model: page.insumos
                clip: true
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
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
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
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

            // Placeholder quando sem insumos
            Kirigami.PlaceholderMessage {
                visible: page.insumos.length === 0
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                icon.name: "package-x-generic"
                text: "Nenhum insumo cadastrado"
                explanation: "Clique em 'Novo Insumo' para começar"
            }
        }

        // ─── Botões de ação ───
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Atualizar"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregar()
            }
        }
    }

    // ─── Diálogo de novo insumo ───
    Kirigami.Dialog {
        id: novoInsumoDialog
        title: "Novo Insumo"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18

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

    // ─── Diálogo de importação XML ───
    Kirigami.Dialog {
        id: importarXmlDialog
        title: "Importar XML de NF-e de Compra"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18

        onAccepted: {
            // A compra é atribuída ao usuário logado, não a um id fixo
            var uid = authController.usuarioAtual ? authController.usuarioAtual.id : 0
            if (!uid) return
            var resultado = estoqueController.importarXmlCompra(
                caminhoXmlField.text, uid
            )
            if (resultado) {
                page.notificarSucesso("Compra importada: " + resultado.fornecedor)
                page.carregar()
            }
        }

        ColumnLayout {
            QQC2.Label {
                text: "Selecione o arquivo XML da NF-e de fornecedor"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font: Kirigami.Theme.smallFont
            }
            QQC2.TextField {
                id: caminhoXmlField
                placeholderText: "/caminho/para/nfe.xml"
                Layout.fillWidth: true
            }
        }
    }

    // ─── Diálogo de movimentação ───
    Kirigami.Dialog {
        id: movDialog
        title: "Movimentações"
        standardButtons: Kirigami.Dialog.Close
        preferredWidth: Kirigami.Units.gridUnit * 20

        ColumnLayout {
            Layout.fillWidth: true
            Kirigami.Heading { level: 4; text: "Histórico de Movimentações" }
            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: page.movimentacoes
                clip: true
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    RowLayout {
                        QQC2.Label { text: modelData.tipo; font.bold: true; Layout.fillWidth: true }
                        QQC2.Label { text: modelData.quantidade; Layout.alignment: Qt.AlignRight }
                    }
                    QQC2.Label {
                        text: modelData.motivo
                        font: Kirigami.Theme.smallFont
                    }
                    QQC2.Label {
                        text: modelData.criado_em
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }
                }
            }
            RowLayout {
                QQC2.Button {
                    text: "Entrada"
                    onClicked: { movInputDialog.tipo = "entrada_compra"; movInputDialog.open() }
                }
                QQC2.Button {
                    text: "Ajuste"
                    onClicked: { movInputDialog.tipo = "ajuste"; movInputDialog.open() }
                }
                QQC2.Button {
                    text: "Perda"
                    onClicked: { movInputDialog.tipo = "perda"; movInputDialog.open() }
                }
            }
        }
    }

    // ─── Diálogo de entrada de movimentação ───
    Kirigami.Dialog {
        id: movInputDialog
        title: "Registrar Movimentação"
        property string tipo: ""
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

        onAccepted: {
            estoqueController.registrarMovimentacao(
                page.insumoSelecionadoId, tipo,
                qtdField.text, motivoField.text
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
        function onSucesso(msg) { page.notificarSucesso(msg) }
        function onEstoqueAlterado() { page.carregar() }
    }
}
