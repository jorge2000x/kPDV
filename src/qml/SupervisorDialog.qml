import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

// Dialog reutilizável de autorização de supervisor (PIN/senha de admin)
Kirigami.Dialog {
    id: dialog
    title: "Autorização de supervisor"
    standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
    preferredWidth: Kirigami.Units.gridUnit * 16
    modal: true

    property var supervisorAuth: null
    property string acao: ""

    signal autorizado()

    onOpened: {
        pinPad.limpar()
        loginField.text = ""
        senhaField.text = ""
        erroMsg.visible = false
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
            placeholderText: "Login do administrador"
            Layout.fillWidth: true
            Keys.onReturnPressed: senhaField.forceActiveFocus()
        }

        QQC2.TextField {
            id: senhaField
            placeholderText: "Senha"
            echoMode: TextInput.Password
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
