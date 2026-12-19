import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Diagnóstico"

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
                model: ListModel {
                    ListElement { linha: "2026-12-18 14:00:00 INFO kpdv: App iniciado" }
                    ListElement { linha: "2026-12-18 14:01:00 INFO kpdv: Login bem-sucedido" }
                    ListElement { linha: "2026-12-18 14:05:00 INFO kpdv: NFC-e autorizada" }
                }
                clip: true
                delegate: QQC2.Label {
                    text: model.linha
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
                onClicked: { /* recarregar log */ }
            }

            QQC2.Button {
                text: "Gerar pacote de suporte"
                icon.name: "document-send"
                Layout.fillWidth: true
                onClicked: { /* TODO: gerar zip com log+versões */ }
            }
        }
    }
}
