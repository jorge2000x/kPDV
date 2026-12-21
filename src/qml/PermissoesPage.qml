import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

// Matriz granular papel × permissão (M1/C-2): linhas = permissões do
// catálogo, colunas = papéis. Editar exige admin (gerenciar_usuarios).
Kirigami.Page {
    id: page
    title: qsTr("Permissões")

    property var matriz: []
    readonly property var papeis: page.matriz.length > 0 ? Object.keys(page.matriz[0].papeis) : []

    function carregarMatriz() {
        matriz = configController.listarMatrizPermissoes()
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: carregarMatriz()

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
            text: qsTr("Matriz de permissões por papel")
        }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Label { text: qsTr("Permissão"); Layout.fillWidth: true; font.bold: true }
            Repeater {
                model: page.papeis
                QQC2.Label {
                    text: modelData
                    font.bold: true
                    Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }

        ListView {
            id: matrizList
            visible: page.matriz.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.matriz
            clip: true
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            // Rectangle com largura/altura explícitas: o Kirigami.Card com
            // implicitWidth preso ao RowLayout ancorado deixava cada linha
            // com uma largura (escada desalinhada das colunas do cabeçalho).
            delegate: Rectangle {
                id: cardItem
                property var perm: modelData
                width: matrizList.width
                height: wrapPerm.implicitHeight + Kirigami.Units.smallSpacing * 2
                radius: Kirigami.Units.smallRadius
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Kirigami.Theme.disabledTextColor
                RowLayout {
                    id: wrapPerm
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.smallSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label { text: cardItem.perm.chave; font.bold: true }
                        QQC2.Label {
                            text: cardItem.perm.descricao
                            font.pixelSize: Kirigami.Theme.smallFont.pixelSize
                            color: Kirigami.Theme.disabledTextColor
                        }
                    }
                    Repeater {
                        model: page.papeis
                        QQC2.CheckBox {
                            Layout.preferredWidth: Kirigami.Units.gridUnit * 3
                            checked: cardItem.perm.papeis[modelData] === true
                            onToggled: {
                                configController.definirPermissao(cardItem.perm.chave, modelData, checked)
                                page.carregarMatriz()
                            }
                        }
                    }
                }
            }
        }

        Kirigami.PlaceholderMessage {
            visible: page.matriz.length === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "system-lock-screen"
            text: qsTr("Nenhuma permissão carregada (requer usuário administrador)")
        }
    }

    Connections {
        target: configController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
    }
}
