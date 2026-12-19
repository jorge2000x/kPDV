import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.Page {
    id: page
    title: "Login"

    property var authController: null
    property var onLoginSuccess: null

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
        anchors.top: parent.top
        anchors.topMargin: Kirigami.Units.largeSpacing
    }

    ColumnLayout {
        anchors.centerIn: parent
        width: Kirigami.Units.gridUnit * 16
        spacing: Kirigami.Units.largeSpacing

        Kirigami Heading {
            text: "kPDV"
            level: 1
            Layout.alignment: Qt.AlignHCenter
        }

        QQC2.Label {
            text: "Entre com seu usuário e senha"
            Layout.alignment: Qt.AlignHCenter
            color: Kirigami.Theme.disabledTextColor
        }

        QQC2.TextField {
            id: loginField
            placeholderText: "Usuário"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
            Keys.onReturnPressed: senhaField.forceActiveFocus()
        }

        QQC2.TextField {
            id: senhaField
            placeholderText: "Senha"
            echoMode: TextInput.Password
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
            Keys.onReturnPressed: btnLogin.clicked()
        }

        QQC2.Button {
            id: btnLogin
            text: "Entrar"
            icon.name: "system-log-in"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            highlighted: true
            font.pixelSize: Kirigami.Units.gridUnit * 1.2
            onClicked: {
                erroMsg.visible = false
                if (page.authController) {
                    page.authController.login(loginField.text, senhaField.text)
                }
            }
        }

        // Conecta sinais do AuthController
        Connections {
            target: page.authController
            function onErro(msg) {
                erroMsg.text = msg
                erroMsg.visible = true
            }
            function onSucesso(msg) {
                if (page.onLoginSuccess) page.onLoginSuccess()
            }
        }
    }
}
