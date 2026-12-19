import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.Page {
    id: page
    title: "Primeiro acesso"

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
            text: qsTr("Crie o administrador")
            level: 1
            Layout.alignment: Qt.AlignHCenter
        }

        QQC2.Label {
            text: qsTr("Nenhum usuário cadastrado ainda. Este usuário terá acesso total.")
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            color: Kirigami.Theme.disabledTextColor
        }

        QQC2.TextField {
            id: nomeField
            placeholderText: qsTr("Nome completo")
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: loginField.forceActiveFocus()
        }

        QQC2.TextField {
            id: loginField
            placeholderText: qsTr("Login (mín. 3 caracteres)")
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: senhaField.forceActiveFocus()
        }

        QQC2.TextField {
            id: senhaField
            placeholderText: qsTr("Senha (mín. 8 caracteres)")
            echoMode: TextInput.Password
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: confirmarField.forceActiveFocus()
        }

        QQC2.TextField {
            id: confirmarField
            placeholderText: qsTr("Confirme a senha")
            echoMode: TextInput.Password
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.5
            Keys.onReturnPressed: btnCriar.clicked()
        }

        QQC2.Button {
            id: btnCriar
            text: qsTr("Criar administrador")
            icon.name: "list-add-user"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            highlighted: true
            onClicked: {
                erroMsg.visible = false
                setupController.criarAdmin(nomeField.text, loginField.text,
                                           senhaField.text, confirmarField.text)
            }
        }

        Connections {
            target: setupController
            function onErro(msg) {
                erroMsg.text = msg
                erroMsg.visible = true
            }
        }
    }
}
