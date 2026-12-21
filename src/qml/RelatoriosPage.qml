import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: qsTr("Relatórios")

    property var faturamento: []
    property var curvaAbc: []
    property var ticketMedio: []
    property var vendasPeriodo: ({})
    property var vendasForma: []
    property var vendasOperador: []
    property var auditoria: []
    property int diasSelecionados: 7

    // Lê em segundo plano; o resultado chega em onRelatoriosPronto
    function carregarRelatorios() {
        configController.carregarRelatorios(diasSelecionados)
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: carregarRelatorios()

    // ─── Header: erros ───
    header: Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        Layout.fillWidth: true
        showCloseButton: true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 2
            text: qsTr("Relatórios Gerenciais")
        }

        // Seletor de período
        RowLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Período:"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
            QQC2.Button {
                text: qsTr("Hoje")
                checkable: true
                autoExclusive: true
                checked: page.diasSelecionados === 1
                onClicked: { page.diasSelecionados = 1; page.carregarRelatorios() }
            }
            QQC2.Button {
                text: qsTr("7 dias")
                checkable: true
                autoExclusive: true
                checked: page.diasSelecionados === 7
                onClicked: { page.diasSelecionados = 7; page.carregarRelatorios() }
            }
            QQC2.Button {
                text: qsTr("30 dias")
                checkable: true
                autoExclusive: true
                checked: page.diasSelecionados === 30
                onClicked: { page.diasSelecionados = 30; page.carregarRelatorios() }
            }
        }

        // Resumo do período
        FormCard.FormHeader { title: "Resumo do Período (" + page.diasSelecionados + " dias)" }
        FormCard.FormCard {
            Layout.fillWidth: true

            FormCard.FormTextDelegate { text: "Faturamento total"; description: page.vendasPeriodo.total || "R$ 0,00" }
            FormCard.FormTextDelegate { text: "Número de pedidos"; description: page.vendasPeriodo.num_pedidos || 0 }
            FormCard.FormTextDelegate { text: "Ticket médio"; description: page.vendasPeriodo.ticket_medio || "R$ 0,00" }
            FormCard.FormTextDelegate { text: "Descontos"; description: page.vendasPeriodo.descontos || "R$ 0,00" }
        }

        // Vendas por forma de pagamento
        FormCard.FormHeader { title: "Vendas por Forma de Pagamento" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.vendasForma
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label { text: modelData.forma; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.num_transacoes + " trans"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Vendas por operador
        FormCard.FormHeader { title: "Vendas por Operador" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 6
                model: page.vendasOperador
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label { text: modelData.operador; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.num_pedidos + " ped"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Auditoria de cancelamentos/descontos
        FormCard.FormHeader { title: "Auditoria — Cancelamentos e Descontos" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.auditoria
                clip: true
                delegate: ColumnLayout {
                    width: ListView.view.width
                    Layout.fillWidth: true
                    RowLayout {
                        QQC2.Label { text: modelData.data; Layout.fillWidth: true; font.bold: true }
                        QQC2.Label { text: modelData.acao; Layout.alignment: Qt.AlignRight }
                    }
                    QQC2.Label {
                        text: modelData.usuario + ": " + modelData.detalhes
                        font: Kirigami.Theme.smallFont
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }
        }

        // Faturamento mensal (histórico)
        FormCard.FormHeader { title: "Faturamento Mensal (histórico)" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.faturamento
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label { text: modelData.periodo; Layout.fillWidth: true; font.bold: true }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                    QQC2.Label { text: modelData.num_pedidos + " ped"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: "Ticket: " + modelData.ticket_medio; Layout.preferredWidth: Kirigami.Units.gridUnit * 10 }
                }
            }
        }

        // Curva ABC
        FormCard.FormHeader { title: "Top 10 Produtos Mais Vendidos" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: page.curvaAbc
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
                    QQC2.Label { text: modelData.nome; Layout.fillWidth: true }
                    QQC2.Label { text: modelData.quantidade + " un"; Layout.preferredWidth: Kirigami.Units.gridUnit * 6 }
                    QQC2.Label { text: modelData.total; Layout.alignment: Qt.AlignRight }
                }
            }
        }

        // Ticket médio diário
        FormCard.FormHeader { title: "Ticket Médio Diário (30 dias)" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 8
                model: page.ticketMedio
                clip: true
                delegate: RowLayout {
                    width: ListView.view.width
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
                text: qsTr("Atualizar")
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarRelatorios()
            }
            QQC2.Button {
                text: qsTr("Exportar CSV")
                icon.name: "document-save-as"
                Layout.fillWidth: true
                onClicked: configController.exportarRelatorioCsv()
            }
        }
    }

    Connections {
        target: configController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
        function onRelatoriosPronto(d) {
            page.faturamento = d.faturamento
            page.curvaAbc = d.curvaAbc
            page.ticketMedio = d.ticketMedio
            page.vendasPeriodo = d.vendasPeriodo
            page.vendasForma = d.vendasForma
            page.vendasOperador = d.vendasOperador
            page.auditoria = d.auditoria
        }
        function onExportacaoPronta(caminho) { page.notificarSucesso("CSV exportado: " + caminho) }
    }
}
