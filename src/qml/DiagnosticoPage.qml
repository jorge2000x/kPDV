import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: qsTr("Diagnóstico")

    property var logLinhas: []
    property var infoSistema: ({})
    property string buracosTexto: "—"

    function carregarLog() {
        configController.carregarLog()
    }

    function carregarInfo() {
        configController.carregarInfo()
        var buracos = notasController.detectarBuracos(
            configController.serieNfce, configController.ambiente)
        buracosTexto = buracos.length === 0
            ? qsTr("nenhum")
            : buracos.map(function(b) { return b.inicial + "–" + b.final }).join(", ")
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: {
        carregarLog()
        carregarInfo()
    }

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

        QQC2.Label {
            text: qsTr("Diagnóstico do sistema")
            font.bold: true
        }

        // Informações do sistema
        FormCard.FormHeader { title: "Informações" }
        FormCard.FormCard {
            Layout.fillWidth: true

            FormCard.FormTextDelegate { text: "Versão do app"; description: page.infoSistema.versao_app || "—" }
            FormCard.FormTextDelegate { text: "Python"; description: page.infoSistema.python || "—" }
            FormCard.FormTextDelegate { text: "PySide6"; description: page.infoSistema.pyside6 || "—" }
            FormCard.FormTextDelegate { text: "Qt"; description: page.infoSistema.qt || "—" }
            FormCard.FormTextDelegate { text: "SQLite"; description: page.infoSistema.sqlite || "—" }
            FormCard.FormTextDelegate { text: "Banco (MB)"; description: page.infoSistema.db_mb !== undefined ? page.infoSistema.db_mb : "—" }
            FormCard.FormTextDelegate { text: "Notas em contingência"; description: page.infoSistema.notas_contingencia !== undefined ? page.infoSistema.notas_contingencia : "—" }
            FormCard.FormTextDelegate { text: "Fila de impressão pendente"; description: page.infoSistema.fila_pendente !== undefined ? page.infoSistema.fila_pendente : "—" }
            FormCard.FormTextDelegate { text: qsTr("Buracos de numeração"); description: page.buracosTexto }
        }

        // Últimas linhas do log
        FormCard.FormHeader { title: "Últimas linhas do log" }
        FormCard.FormCard {
            Layout.fillWidth: true

            ListView {
                id: logList
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 10
                model: page.logLinhas
                clip: true
                QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
                delegate: QQC2.Label {
                    width: ListView.view.width
                    text: modelData
                    font.family: "monospace"
                    font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                    wrapMode: Text.WordWrap
                }
            }
        }

        // Botões de ação
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            QQC2.Button {
                text: qsTr("Atualizar log")
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: {
                    page.carregarLog()
                    page.carregarInfo()
                }
            }

            QQC2.Button {
                text: qsTr("Gerar pacote de suporte")
                icon.name: "document-send"
                Layout.fillWidth: true
                onClicked: configController.gerarPacoteSuporte()
            }
        }
    }

    Connections {
        target: configController
        function onSucesso(msg) { page.notificarSucesso(msg) }
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onLogPronto(linhas) { page.logLinhas = linhas }
        function onInfoPronta(info) { page.infoSistema = info }
        function onPacotePronto(caminho) { page.notificarSucesso("Pacote gerado: " + caminho) }
    }
}
