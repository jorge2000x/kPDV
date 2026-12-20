import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Login")

    // ─── Header: erros ───
    header: Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        Layout.fillWidth: true
        showCloseButton: true
    }

    ColumnLayout {
        anchors.centerIn: parent
        width: Kirigami.Units.gridUnit * 16
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            text: qsTr("kPDV")
            level: 1
            Layout.alignment: Qt.AlignHCenter
        }

        QQC2.Label {
            text: qsTr("Entre com seu usuário e senha")
            Layout.alignment: Qt.AlignHCenter
            color: Kirigami.Theme.disabledTextColor
        }

        QQC2.TextField {
            id: loginField
            placeholderText: qsTr("Usuário")
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: senhaField.forceActiveFocus()
        }

        Kirigami.PasswordField {
            id: senhaField
            placeholderText: qsTr("Senha")
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: btnLogin.clicked()
        }

        QQC2.Button {
            id: btnLogin
            text: qsTr("Entrar")
            icon.name: "system-log-in"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            highlighted: true
            onClicked: {
                erroMsg.visible = false
                authController.login(loginField.text, senhaField.text)
            }
        }

        QQC2.Label {
            text: qsTr("Entrar com PIN pessoal")
            color: Kirigami.Theme.disabledTextColor
            Layout.alignment: Qt.AlignHCenter
        }

        PinPad {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Kirigami.Units.gridUnit * 13
            onPinEntered: function(pinDigitado) {
                erroMsg.visible = false
                authController.loginPin(pinDigitado)
            }
        }

        // Conecta sinais do AuthController
        Connections {
            target: authController
            function onErro(msg) {
                erroMsg.text = msg
                erroMsg.visible = true
            }
        }
    }
}
