import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Usuários")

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
            text: qsTr("Novo usuário")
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
            text: qsTr("Gerenciar usuários do sistema")
        }

        ListView {
            id: userList
            visible: page.usuarios.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.usuarios
            clip: true
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            delegate: Rectangle {
                height: cartaoLinha.implicitHeight + Kirigami.Units.smallSpacing * 2
                radius: Kirigami.Units.smallRadius
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Kirigami.Theme.disabledTextColor
                width: userList.width
                    RowLayout {
                    id: cartaoLinha
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.smallSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: modelData.nome; font.bold: true }
                        QQC2.Label {
                            text: modelData.login + "  |  " + modelData.papel + (modelData.ativo ? "" : "  |  INATIVO")
                            font: Kirigami.Theme.smallFont
                            color: modelData.ativo ? Kirigami.Theme.textColor : Kirigami.Theme.disabledTextColor
                        }
                    }
                    StatusBadge {
                        visible: !modelData.ativo
                        text: qsTr("Inativo")
                        tone: "negative"
                    }
                    QQC2.ToolButton {
                        icon.name: "edit"
                        text: qsTr("Editar usuário")
                        display: QQC2.AbstractButton.IconOnly
                        QQC2.ToolTip.text: qsTr("Editar nome/papel")
                        Accessible.name: qsTr("Editar usuário")
                        onClicked: {
                            editarDialog.usuarioIdAlvo = modelData.usuarioId
                            nomeEditField.text = modelData.nome
                            papelEditCombo.currentIndex =
                                ["garcom", "caixa", "admin"].indexOf(modelData.papel)
                            editarDialog.open()
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: "key"
                        text: qsTr("Redefinir senha")
                        display: QQC2.AbstractButton.IconOnly
                        QQC2.ToolTip.text: qsTr("Redefinir senha")
                        Accessible.name: qsTr("Redefinir senha")
                        onClicked: {
                            senhaDialog.usuarioIdAlvo = modelData.usuarioId
                            novaSenhaField.text = ""
                            senhaDialog.open()
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: "lock"
                        text: qsTr("Definir PIN")
                        display: QQC2.AbstractButton.IconOnly
                        QQC2.ToolTip.text: qsTr("Definir PIN pessoal")
                        Accessible.name: qsTr("Definir PIN pessoal")
                        onClicked: {
                            pinDialog.usuarioIdAlvo = modelData.usuarioId
                            pinField.text = ""
                            pinDialog.open()
                        }
                    }
                    QQC2.ToolButton {
                        icon.name: modelData.ativo ? "edit-delete" : "edit-redo"
                        text: modelData.ativo ? qsTr("Desativar") : qsTr("Reativar")
                        display: QQC2.AbstractButton.IconOnly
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
            text: qsTr("Nenhum usuário encontrado")
            explanation: "Clique em 'Novo usuário' para começar"
        }
    }

    // ─── Diálogo de novo usuário ───
    Kirigami.Dialog {
        id: userDialog
        title: qsTr("Novo usuário")
        // Limpa a senha a cada abertura: não reaproveitar o que foi digitado antes
        onOpened: {
            nomeField.text = ""
            loginField.text = ""
            senhaField.text = ""
            pinNovoField.text = ""
            papelCombo.currentIndex = 0
        }
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

        // OK só habilita com campos obrigatórios; a senha mínima repete a regra do backend
        // (criarUsuario) para não fechar o diálogo e descartar a entrada.
        readonly property string erroFormulario: {
            if (nomeField.text.trim().length === 0) return qsTr("Informe o nome completo.")
            if (loginField.text.trim().length === 0) return qsTr("Informe o login.")
            if (senhaField.text.length < 8) return qsTr("A senha deve ter pelo menos 8 caracteres.")
            if (papelCombo.currentIndex < 0) return qsTr("Escolha o papel do usuário.")
            return ""
        }
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return userDialog.erroFormulario === "" })

        onAccepted: {
            if (erroFormulario !== "") return
            usuariosController.criarUsuario(
                nomeField.text, loginField.text, senhaField.text,
                papelCombo.currentText, pinNovoField.text
            )
            page.carregarUsuarios()
        }

        ColumnLayout {
            QQC2.Label {
                visible: userDialog.erroFormulario !== ""
                text: userDialog.erroFormulario
                color: Kirigami.Theme.negativeTextColor
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            QQC2.TextField { id: nomeField; placeholderText: "Nome completo"; Layout.fillWidth: true }
            QQC2.TextField { id: loginField; placeholderText: "Login"; Layout.fillWidth: true }
            Kirigami.PasswordField { id: senhaField; placeholderText: "Senha"; Layout.fillWidth: true }
            Kirigami.PasswordField { id: pinNovoField; placeholderText: qsTr("PIN pessoal (opcional, 4–6 dígitos)"); Layout.fillWidth: true }
            QQC2.ComboBox {
                id: papelCombo
                model: ["garcom", "caixa", "admin"]
                Layout.fillWidth: true
            }
        }
    }

    Kirigami.Dialog {
        id: editarDialog
        property int usuarioIdAlvo: -1
        title: qsTr("Editar usuário")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        modal: true
        // OK só habilita com nome e papel preenchidos (regra de negócio fica no backend)
        readonly property string erroFormulario: {
            if (nomeEditField.text.trim().length === 0) return qsTr("Informe o nome completo.")
            if (papelEditCombo.currentIndex < 0) return qsTr("Escolha o papel do usuário.")
            return ""
        }
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return editarDialog.erroFormulario === "" })
        onAccepted: {
            if (erroFormulario !== "") return
            usuariosController.editarUsuario(
                usuarioIdAlvo, nomeEditField.text, papelEditCombo.currentText)
            page.carregarUsuarios()
        }
        ColumnLayout {
            QQC2.Label {
                visible: editarDialog.erroFormulario !== ""
                text: editarDialog.erroFormulario
                color: Kirigami.Theme.negativeTextColor
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
            QQC2.TextField { id: nomeEditField; placeholderText: qsTr("Nome completo"); Layout.fillWidth: true }
            QQC2.ComboBox {
                id: papelEditCombo
                model: ["garcom", "caixa", "admin"]
                Layout.fillWidth: true
            }
        }
    }

    Kirigami.Dialog {
        id: senhaDialog
        property int usuarioIdAlvo: -1
        title: qsTr("Redefinir senha")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 14
        modal: true
        // OK só habilita com senha válida (mesma regra do backend): sem isto
        // o diálogo fecha no OK e a senha digitada se perde no erro.
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return novaSenhaField.text.length >= 8 })
        onAccepted: usuariosController.redefinirSenha(usuarioIdAlvo, novaSenhaField.text)
        ColumnLayout {
            Kirigami.PasswordField { id: novaSenhaField; placeholderText: qsTr("Nova senha (mín. 8 caracteres)"); Layout.fillWidth: true }
        }
    }

    Kirigami.Dialog {
        id: pinDialog
        property int usuarioIdAlvo: -1
        title: qsTr("Definir PIN pessoal")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 14
        modal: true
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() { return /^\d{4,6}$/.test(pinField.text) })
        onAccepted: usuariosController.definirPin(usuarioIdAlvo, pinField.text)
        ColumnLayout {
            QQC2.Label { text: qsTr("PIN de 4 a 6 dígitos para login rápido:") }
            Kirigami.PasswordField { id: pinField; placeholderText: qsTr("PIN"); Layout.fillWidth: true }
        }
    }

    Kirigami.PromptDialog {
        id: confirmarDialog
        title: qsTr("Confirmar")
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
