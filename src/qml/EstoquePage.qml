import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.Page {
    id: page
    title: qsTr("Estoque")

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
            text: qsTr("Novo Insumo")
            icon.name: "list-add"
            onTriggered: novoInsumoDialog.open()
        },
        Kirigami.Action {
            text: qsTr("Importar XML")
            icon.name: "document-import"
            onTriggered: importarXmlDialog.open()
        },
        Kirigami.Action {
            text: qsTr("Ficha técnica")
            icon.name: "document-properties"
            onTriggered: {
                fichaProdutoCombo.model = pdvController.listarProdutosSimples()
                fichaDialog.open()
            }
        }
    ]

    // ─── Header: alertas ───
    header: ColumnLayout {
        RowLayout {
            visible: estoqueController.busy
            spacing: Kirigami.Units.smallSpacing
            QQC2.BusyIndicator {
                running: estoqueController.busy
                Layout.preferredWidth: Kirigami.Units.iconSizes.medium
                Layout.preferredHeight: Kirigami.Units.iconSizes.medium
            }
            QQC2.Label { text: qsTr("Importando XML…") }
        }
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
            text: qsTr("Controle de Estoque")
        }

        // ─── Lista de insumos ───
        FormCard.FormHeader { title: "Insumos & Saldo" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                // Exclusiva com o PlaceholderMessage abaixo: as duas visíveis
                // ocupam altura juntas e o placeholder é espremido/clipado.
                visible: page.insumos.length > 0
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 12
                model: page.insumos
                clip: true
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                delegate: RowLayout {
                    width: ListView.view.width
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
                        text: qsTr("Mov")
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
                text: qsTr("Nenhum insumo cadastrado")
                explanation: "Clique em 'Novo Insumo' para começar"
            }
        }

        // ─── Botões de ação ───
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: qsTr("Atualizar")
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregar()
            }
        }
    }

    // ─── Diálogo de novo insumo ───
    Kirigami.Dialog {
        id: novoInsumoDialog
        title: qsTr("Novo Insumo")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return nomeField.text.trim().length > 0 })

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
        title: qsTr("Importar XML de NF-e de Compra")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return caminhoXmlField.text.trim().length > 0 })

        onAccepted: {
            // A compra é atribuída ao usuário logado, não a um id fixo.
            // Importação roda em worker; o sucesso chega pelo sinal sucesso.
            var uid = authController.usuarioAtual ? authController.usuarioAtual.id : 0
            if (!uid) return
            estoqueController.importarXmlCompra(caminhoXmlField.text, uid)
        }

        ColumnLayout {
            QQC2.Label {
                text: qsTr("Selecione o arquivo XML da NF-e de fornecedor")
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font: Kirigami.Theme.smallFont
            }
            QQC2.TextField {
                id: caminhoXmlField
                placeholderText: qsTr("/caminho/para/nfe.xml")
                Layout.fillWidth: true
            }
            Kirigami.Separator { Layout.fillWidth: true }
            QQC2.Label { text: qsTr("Mapeamento fornecedor → insumo (opcional):") }
            QQC2.TextField {
                id: mapCnpjField
                placeholderText: qsTr("CNPJ do fornecedor")
                Layout.fillWidth: true
            }
            QQC2.TextField {
                id: mapCodField
                placeholderText: qsTr("Código do produto no fornecedor")
                Layout.fillWidth: true
            }
            QQC2.ComboBox {
                id: mapInsumoCombo
                model: page.insumos
                textRole: "nome"
                Layout.fillWidth: true
            }
            QQC2.TextField {
                id: mapFatorField
                placeholderText: qsTr("Fator de conversão (ex: 1)")
                Layout.fillWidth: true
            }
            QQC2.Button {
                text: qsTr("Salvar mapeamento")
                icon.name: "document-save"
                enabled: mapCnpjField.text.length > 0 && mapCodField.text.length > 0
                         && page.insumos.length > 0
                onClicked: estoqueController.salvarMapeamento(
                    mapCnpjField.text, mapCodField.text,
                    page.insumos[mapInsumoCombo.currentIndex].id,
                    mapFatorField.text)  // backend valida: fator > 0 (antes virava 1 em silêncio)
            }
        }
    }

    Kirigami.Dialog {
        id: fichaDialog
        title: qsTr("Ficha técnica do produto")
        standardButtons: Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        modal: true

        function atualizarFichaAtual() {
            var prod = fichaProdutoCombo.model[fichaProdutoCombo.currentIndex]
            if (!prod) { fichaAtualLabel.text = ""; return }
            var itens = estoqueController.obterFichaTecnica(prod.id)
            fichaAtualLabel.text = itens.length === 0
                ? qsTr("Sem ficha definida")
                : itens.map(function(f) {
                    var ins = page.insumos.find(function(i) { return i.id === f.insumo_id })
                    return (ins ? ins.nome : "#" + f.insumo_id) + ": " + f.quantidade
                           + " (perda " + f.fator_perda_pct + "%)"
                  }).join("\n")
        }

        ColumnLayout {
            QQC2.Label { text: qsTr("Produto:") }
            QQC2.ComboBox {
                id: fichaProdutoCombo
                Layout.fillWidth: true
                textRole: "nome"
                onActivated: fichaDialog.atualizarFichaAtual()
            }
            QQC2.Label { text: qsTr("Insumo:") }
            QQC2.ComboBox {
                id: fichaInsumoCombo
                model: page.insumos
                textRole: "nome"
                Layout.fillWidth: true
            }
            QQC2.TextField {
                id: fichaQtdField
                placeholderText: qsTr("Quantidade por produto")
                Layout.fillWidth: true
            }
            QQC2.TextField {
                id: fichaFatorField
                placeholderText: qsTr("Fator de perda (%)")
                Layout.fillWidth: true
            }
            QQC2.Label {
                id: fichaAtualLabel
                text: ""
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
            }
            QQC2.Button {
                text: qsTr("Definir ficha técnica")
                icon.name: "document-save"
                Layout.fillWidth: true
                enabled: fichaProdutoCombo.currentIndex >= 0 && page.insumos.length > 0
                onClicked: {
                    estoqueController.definirFichaTecnica(
                        fichaProdutoCombo.model[fichaProdutoCombo.currentIndex].id,
                        String(page.insumos[fichaInsumoCombo.currentIndex].id),
                        fichaQtdField.text, fichaFatorField.text)
                    fichaDialog.atualizarFichaAtual()
                }
            }
        }
    }

    // ─── Diálogo de movimentação ───
    Kirigami.Dialog {
        id: movDialog
        title: qsTr("Movimentações")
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
                    width: ListView.view.width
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
                    text: qsTr("Entrada")
                    onClicked: { movInputDialog.tipo = "entrada_compra"; movInputDialog.open() }
                }
                QQC2.Button {
                    text: qsTr("Ajuste")
                    onClicked: { movInputDialog.tipo = "ajuste"; movInputDialog.open() }
                }
                QQC2.Button {
                    text: qsTr("Perda")
                    onClicked: { movInputDialog.tipo = "perda"; movInputDialog.open() }
                }
            }
        }
    }

    // ─── Diálogo de entrada de movimentação ───
    Kirigami.Dialog {
        id: movInputDialog
        title: qsTr("Registrar Movimentação")
        property string tipo: ""
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() {
                return !isNaN(parseFloat(qtdField.text.trim().replace(",", ".")))
            })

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
