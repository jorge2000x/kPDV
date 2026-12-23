import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

// Dialog reutilizável de autorização de supervisor (PIN/senha de admin)
Kirigami.Dialog {
    id: dialog
    title: qsTr("Autorização de supervisor")
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 16
    modal: true

    property var supervisorAuth: null
    property string acao: ""

    signal autorizado()

    // Após senha errada o diálogo é reaberto com o aviso (o OK sempre fecha o Kirigami.Dialog).
    property bool reabrindo: false

    onOpened: {
        if (!reabrindo) {
            pinPad.limpar()
            loginField.text = ""
            erroMsg.visible = false
        }
        reabrindo = false
        senhaField.text = ""
        loginField.forceActiveFocus()
    }

    onAccepted: {
        if (dialog.supervisorAuth) {
            var ok = dialog.supervisorAuth.autorizar(loginField.text, senhaField.text)
            if (ok) {
                dialog.autorizado()
            } else {
                erroMsg.text = "Credenciais inválidas"
                erroMsg.visible = true
                dialog.reabrindo = true
                Qt.callLater(dialog.open)
            }
        }
    }

    ColumnLayout {
        spacing: Kirigami.Units.largeSpacing

        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }

        QQC2.Label {
            text: "Esta ação requer autorização de administrador:\n" + dialog.acao
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            font: Kirigami.Theme.smallFont
        }

        QQC2.TextField {
            id: loginField
            placeholderText: qsTr("Login do administrador")
            Layout.fillWidth: true
            Keys.onReturnPressed: senhaField.forceActiveFocus()
        }

        Kirigami.PasswordField {
            id: senhaField
            placeholderText: qsTr("Senha")
            Layout.fillWidth: true
            Keys.onReturnPressed: dialog.accept()
        }

        QQC2.Label {
            text: qsTr("ou PIN do supervisor")
            color: Kirigami.Theme.disabledTextColor
            Layout.alignment: Qt.AlignHCenter
        }

        PinPad {
            id: pinPad
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.gridUnit * 11
            onPinEntered: function(pinSupervisor) {
                if (dialog.supervisorAuth && dialog.supervisorAuth.autorizarPin(pinSupervisor)) {
                    dialog.autorizado()
                    dialog.close()
                }
            }
        }
    }

    Connections {
        target: dialog.supervisorAuth
        function onErro(msg) {
            erroMsg.text = msg
            erroMsg.visible = true
        }
    }
}
