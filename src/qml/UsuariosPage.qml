import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Usuários"

    property var usuarios: []

    function carregarUsuarios() {
        usuarios = usuariosController.listarUsuarios()
    }

    Component.onCompleted: carregarUsuarios()

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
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
            model: page.usuarios
            clip: true
            delegate: Kirigami.Card {
                width: userList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: modelData.nome; font.bold: true }
                        QQC2.Label {
                            text: modelData.login + "  |  " + modelData.papel + (modelData.ativo ? "" : "  |  INATIVO")
                            color: modelData.ativo ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: modelData.ativo ? "edit-delete" : "edit-redo"
                        ToolTip.text: modelData.ativo ? "Desativar" : "Reativar"
                        onClicked: {
                            usuariosController.alternarAtivo(modelData.usuarioId)
                            page.carregarUsuarios()
                        }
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
            page.carregarUsuarios()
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
        function onSucesso(msg) { sucessoMsg.text = msg; sucessoMsg.visible = true }
    }
}
