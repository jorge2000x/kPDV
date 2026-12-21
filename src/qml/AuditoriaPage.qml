import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Auditoria")

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 2
            text: qsTr("Auditoria do sistema")
        }

        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: qsTr("Buscar por ação, usuário ou detalhe...")
            onTextChanged: auditoriaModel.buscar(text)
        }

        ListView {
            id: auditList
            visible: auditoriaModel.count > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: auditoriaModel
            clip: true
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            delegate: Kirigami.Card {
                width: auditList.width
                contentItem: Item {
                    implicitWidth: wrapAud.implicitWidth
                    implicitHeight: wrapAud.implicitHeight
                    ColumnLayout {
                        id: wrapAud
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                    RowLayout {
                        QQC2.Label { text: model.acao; font.bold: true; Layout.fillWidth: true }
                        QQC2.Label {
                            text: model.criadoEm
                            color: Kirigami.Theme.disabledTextColor
                            font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                        }
                    }
                    QQC2.Label {
                        text: (model.usuarioNome || "Sistema") + ": " + (model.detalhe || "")
                        wrapMode: Text.WordWrap
                        font: Kirigami.Theme.smallFont
                    }
                }
                }
            }
        }

        // Placeholder quando sem logs
        Kirigami.PlaceholderMessage {
            visible: auditoriaModel.count === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "view-history"
            text: qsTr("Nenhum evento de auditoria registrado")
            explanation: "Os eventos aparecerão aqui conforme o sistema é usado"
        }
    }
}
