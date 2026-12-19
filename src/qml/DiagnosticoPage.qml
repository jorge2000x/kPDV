import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Diagnóstico"

    property var logLinhas: []

    function carregarLog() {
        logLinhas = configController.lerLog()
    }

    Component.onCompleted: carregarLog()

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
            text: "Diagnóstico do sistema"
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
        }

        // Informações do sistema
        FormCard.FormCard {
            Layout.fillWidth: true
            title: "Informações"

            FormCard.FormTextDelegate { text: "Versão"; description: "0.1.0" }
            FormCard.FormTextDelegate { text: "Python"; description: "3.11+" }
            FormCard.FormTextDelegate { text: "Qt"; description: "6.x" }
            FormCard.FormTextDelegate { text: "Banco"; description: "SQLite WAL" }
        }

        // Últimas linhas do log
        FormCard.FormCard {
            Layout.fillWidth: true
            Layout.fillHeight: true
            title: "Últimas linhas do log"

            ListView {
                id: logList
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: page.logLinhas
                clip: true
                delegate: QQC2.Label {
                    text: modelData
                    font.family: "monospace"
                    font.pixelSize: Kirigami.Units.gridUnit * 0.8
                    wrapMode: Text.WordWrap
                }
            }
        }

        // Botões de ação
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            QQC2.Button {
                text: "Atualizar log"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: page.carregarLog()
            }

            QQC2.Button {
                text: "Gerar pacote de suporte"
                icon.name: "document-send"
                Layout.fillWidth: true
                onClicked: {
                    var path = configController.gerarPacoteSuporte()
                    if (path) {
                        sucessoMsg.text = "Pacote gerado: " + path
                        sucessoMsg.visible = true
                    }
                }
            }
        }
    }

    Connections {
        target: configController
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
    }
}
