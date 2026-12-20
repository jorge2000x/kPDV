import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: "Usuários"

    property var usuarios: []

    function carregarUsuarios() {
        usuarios = usuariosController.listarUsuarios()
    }

    function pedirConfirmacao(texto, acao) {
        confirmarDialog.subtitle = texto
        confirmarDialog.acao = acao
        confirmarDialog.open()
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: carregarUsuarios()

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: "Novo usuário"
            icon.name: "list-add"
            onTriggered: userDialog.open()
        }
    ]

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

        Kirigami.Heading {
            level: 2
            text: "Gerenciar usuários do sistema"
        }

        ListView {
            id: userList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.usuarios
            clip: true
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            delegate: Kirigami.Card {
                width: userList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: modelData.nome; font.bold: true }
                        QQC2.Label {
                            text: modelData.login + "  |  " + modelData.papel + (modelData.ativo ? "" : "  |  INATIVO")
                            font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                            color: modelData.ativo ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                        }
                    }
                    StatusBadge {
                        visible: !modelData.ativo
                        text: "Inativo"
                        tone: "negative"
                    }
                    QQC2.ToolButton {
                        icon.name: modelData.ativo ? "edit-delete" : "edit-redo"
                        QQC2.ToolTip.text: modelData.ativo ? "Desativar" : "Reativar"
                        Accessible.name: modelData.ativo ? "Desativar usuário" : "Reativar usuário"
                        onClicked: {
                            var uid = modelData.usuarioId
                            var acao = function() {
                                usuariosController.alternarAtivo(uid)
                                page.carregarUsuarios()
                            }
                            // Só pede confirmação ao desativar; reativar é direto
                            if (modelData.ativo) {
                                page.pedirConfirmacao("Desativar o usuário \"" + modelData.nome + "\"?", acao)
                            } else {
                                acao()
                            }
                        }
                    }
                }
            }
        }

        // Placeholder quando sem usuários
        Kirigami.PlaceholderMessage {
            visible: page.usuarios.length === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "user-group-properties"
            text: "Nenhum usuário encontrado"
            explanation: "Clique em 'Novo usuário' para começar"
        }
    }

    // ─── Diálogo de novo usuário ───
    Kirigami.Dialog {
        id: userDialog
        title: "Novo usuário"
        // Limpa a senha a cada abertura: não reaproveitar o que foi digitado antes
        onOpened: {
            nomeField.text = ""
            loginField.text = ""
            senhaField.text = ""
            papelCombo.currentIndex = 0
        }
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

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

    Kirigami.PromptDialog {
        id: confirmarDialog
        title: "Confirmar"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        property var acao: null
        onAccepted: { if (acao) acao(); acao = null }
        onRejected: acao = null
    }

    Connections {
        target: usuariosController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
    }
}
