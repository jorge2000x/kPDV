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
    property var infoSistema: ({})

    function carregarLog() {
        logLinhas = configController.lerLog()
    }

    function carregarInfo() {
        infoSistema = configController.obterInfoSistema()
    }

    Component.onCompleted: {
        carregarLog()
        carregarInfo()
    }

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

            FormCard.FormTextDelegate { text: "Versão do app"; description: page.infoSistema.versao_app || "—" }
            FormCard.FormTextDelegate { text: "Python"; description: page.infoSistema.python || "—" }
            FormCard.FormTextDelegate { text: "PySide6"; description: page.infoSistema.pyside6 || "—" }
            FormCard.FormTextDelegate { text: "Qt"; description: page.infoSistema.qt || "—" }
            FormCard.FormTextDelegate { text: "SQLite"; description: page.infoSistema.sqlite || "—" }
            FormCard.FormTextDelegate { text: "Banco (MB)"; description: page.infoSistema.db_mb !== undefined ? page.infoSistema.db_mb : "—" }
            FormCard.FormTextDelegate { text: "Notas em contingência"; description: page.infoSistema.notas_contingencia !== undefined ? page.infoSistema.notas_contingencia : "—" }
            FormCard.FormTextDelegate { text: "Fila de impressão pendente"; description: page.infoSistema.fila_pendente !== undefined ? page.infoSistema.fila_pendente : "—" }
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
                onClicked: {
                    page.carregarLog()
                    page.carregarInfo()
                }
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
