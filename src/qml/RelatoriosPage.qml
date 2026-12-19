import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Relatórios"

    property var faturamento: []
    property var curvaAbc: []
    property var ticketMedio: []
    property var vendasPeriodo: ({})
    property var vendasForma: []
    property var vendasOperador: []
    property var auditoria: []
    property int diasSelecionados: 7

    function carregarRelatorios() {
        faturamento = configController.relatorioFaturamento()
        curvaAbc = configController.relatorioCurvaAbc()
        ticketMedio = configController.relatorioTicketMedio()
        vendasPeriodo = configController.relatorioVendasPeriodo(diasSelecionados)
        vendasForma = configController.relatorioVendasForma(diasSelecionados)
        vendasOperador = configController.relatorioVendasOperador(diasSelecionados)
        auditoria = configController.relatorioAuditoria(diasSelecionados)
    }

    Component.onCompleted: carregarRelatorios()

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
            text: "Relatórios Gerenciais"
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
        }

        // Seletor de período
        RowLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Período:"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
            QQC2.Button {
                text: "Hoje"
                checkable: true
                checked: page.diasSelecionados === 1
                onClicked: { page.diasSelecionados = 1; page.carregarRelatorios() }
            }
            QQC2.Button {
                text: "7 dias"
                checkable: true
                checked: page.diasSelecionados === 7
                onClicked: { page.diasSelecionados = 7; page.carregarRelatorios() }
            }
            QQC2.Button {
                text: "30 dias"
                checkable: true
                checked: page.diasSelecionados === 30
                onClicked: { page.diasSelecionados = 30; page.carregarRelatorios() }
            }
        }

        // Resumo do período
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Resumo do Período (" + page.diasSelecionados + " dias)"

            FormCard.FormTextDelegate { text: "Faturamento total"; description: page.vendasPeriodo.total || "R$ 0,00" }
            FormCard.FormTextDelegate { text: "Número de pedidos"; description: page.vendasPeriodo.num_pedidos || 0 }
            FormCard.FormTextDelegate { text: "Ticket médio"; description: page.vendasPeriodo.ticket_medio || "R$ 0,00" }
            FormCard.FormTextDelegate { text: "Descontos"; description: page.vendasPeriodo.descontos || "R$ 0,00" }
        }

        // Vendas por forma de pagamento
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Vendas por Forma de Pagamento"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.vendasForma
                clip: true
                delegate: RowLayout {
                    QQC2.Label { text: modelData.forma; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.num_transacoes + " trans"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Vendas por operador
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Vendas por Operador"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.vendasOperador
                clip: true
                delegate: RowLayout {
                    QQC2.Label { text: modelData.operador; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.num_pedidos + " ped"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Auditoria de cancelamentos/descontos
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Auditoria — Cancelamentos e Descontos"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.auditoria
                clip: true
                delegate: ColumnLayout {
                    Layout.fillWidth: true
                    RowLayout {
                        QQC2.Label { text: modelData.data; Layout.fillWidth: true; font.bold: true }
                        QQC2.Label { text: modelData.acao; Layout.alignment: Qt.AlignRight }
                    }
                    QQC2.Label {
                        text: modelData.usuario + ": " + modelData.detalhes
                        font.pixelSize: Kirigami.Units.gridUnit * 0.9
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }
        }

        // Faturamento mensal (histórico)
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Faturamento Mensal (histórico)"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.faturamento
                clip: true
                delegate: RowLayout {
                    QQC2.Label { text: modelData.periodo; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                    QQC2.Label { text: modelData.num_pedidos + " ped"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: "Ticket: " + modelData.ticket_medio; Layout.preferredWidth: Kirigami.Units.gridUnit * 10 }
                }
            }
        }

        // Curva ABC
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Top 10 Produtos Mais Vendidos"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: page.curvaAbc
                clip: true
                delegate: RowLayout {
                    QQC2.Label { text: modelData.nome; Layout.fillWidth: true }
                    QQC2.Label { text: modelData.quantidade + " un"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Ticket médio diário
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Ticket Médio Diário (30 dias)"

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.ticketMedio
                clip: true
                delegate: RowLayout {
                    QQC2.Label { text: modelData.dia; Layout.fillWidth: true }
                    QQC2.Label { text: modelData.total; Layout.preferredWidth: Kirigami.Units.gridUnit * 10 }
                    QQC2.Label { text: modelData.num_pedidos + " ped"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: "Ticket: " + modelData.ticket_medio; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Botões de ação
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Atualizar"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarRelatorios()
            }
            QQC2.Button {
                text: "Exportar CSV"
                icon.name: "document-save-as"
                Layout.fillWidth: true
                onClicked: {
                    var path = configController.exportarRelatorioCsv()
                    if (path) {
                        sucessoMsg.text = "CSV exportado: " + path
                        sucessoMsg.visible = true
                    }
                }
            }
        }
    }

    Connections {
        target: configController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
    }
}
