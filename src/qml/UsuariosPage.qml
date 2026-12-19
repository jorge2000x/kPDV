import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Usuários"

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
            text: "Gerenciar usuários do sistema"
            font.bold: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
        }

        ListView {
            id: userList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: ListModel {
                // TODO: carregar do banco via UsuariosController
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
                        icon.name: "edit-delete"
                        onClicked: usuariosController.alternarAtivo(model.usuarioId)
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

        onAccepted: {
            usuariosController.criarUsuario(
                nomeField.text, loginField.text, senhaField.text,
                papelCombo.currentText
            )
        }

        ColumnLayout {
            QQC2.TextField { id: nomeField; placeholderText: "Nome completo"; Layout.fillWidth: true }
            QQC2.TextField { id: loginField; placeholderText: "Login"; Layout.fillWidth: true }
            QQC2.TextField { id: senhaField; placeholderText: "Senha"; echoMode: TextInput.Password; Layout.fillWidth: true }
            QQC2.ComboBox {
                id: papelCombo
                model: ["garcom", "caixa", "admin"]
                Layout.fillWidth: true
            }
        }
    }

    Connections {
        target: usuariosController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
    }
}
