import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Auditoria"

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por ação, usuário ou detalhe..."
            onTextChanged: auditoriaModel.buscar(text)
        }

        ListView {
            id: auditList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: auditoriaModel
            clip: true
            delegate: Kirigami.Card {
                width: auditList.width
                contentItem: ColumnLayout {
                    RowLayout {
                        QQC2.Label { text: model.acao; font.bold: true; Layout.fillWidth: true }
                        QQC2.Label {
                            text: model.criadoEm
                            color: Kirigami.Theme.disabledTextColor
                            font: Kirigami.Theme.smallFont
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
}
