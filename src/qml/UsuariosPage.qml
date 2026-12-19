import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Usuários"

    property var conn: null

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        QQC2.Label {
            text: "Gerenciar usuários do sistema"
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
        }

        ListView {
            id: userList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: ListModel {
                ListElement { nome: "Administrador"; login: "admin"; papel: "admin"; ativo: true }
            }
            clip: true
            delegate: Kirigami.Card {
                width: userList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: model.nome; font.bold: true }
                        QQC2.Label { text: model.login + "  |  " + model.papel }
                    }
                    QQC2.ToolButton {
                        icon.name: model.ativo ? "edit-delete" : "edit-undo"
                        onClicked: { /* alternar ativo */ }
                    }
                }
            }
        }

        QQC2.Button {
            text: "Novo usuário"
            icon.name: "list-add"
            Layout.fillWidth: true
            onClicked: userDialog.open()
        }
    }

    QQC2.Dialog {
        id: userDialog
        title: "Novo usuário"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: { /* criar usuário */ }

        ColumnLayout {
            QQC2.TextField { placeholderText: "Nome completo"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "Login"; Layout.fillWidth: true }
            QQC2.TextField { placeholderText: "Senha"; echoMode: TextInput.Password; Layout.fillWidth: true }
            QQC2.ComboBox {
                model: ["garcom", "caixa", "admin"]
                Layout.fillWidth: true
            }
        }
    }
}
