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

    function carregarRelatorios() {
        faturamento = configController.relatorioFaturamento()
        curvaAbc = configController.relatorioCurvaAbc()
        ticketMedio = configController.relatorioTicketMedio()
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

        // Faturamento mensal
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Faturamento Mensal"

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
