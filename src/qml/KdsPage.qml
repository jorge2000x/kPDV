import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

// KDS — itens enviados aguardando produção/serviço (M3/K-3).
Kirigami.Page {
    id: page
    title: qsTr("Cozinha (KDS)")

    property var itens: []

    function carregar() {
        var filtro = filtroCombo.currentIndex === 1 ? "cozinha"
            : filtroCombo.currentIndex === 2 ? "bar" : ""
        // O Timer de 10s recarrega a lista: sem preservar, o scroll volta
        // ao topo a cada ciclo e quem está lendo a fila perde a posição.
        var y = kdsList.contentY
        itens = pdvController.listarItensKds(filtro)
        Qt.callLater(function() { kdsList.contentY = y })
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    Component.onCompleted: carregar()

    Timer {
        interval: 10000
        running: true
        repeat: true
        onTriggered: page.carregar()
    }

    header: ColumnLayout {
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
        RowLayout {
            Layout.fillWidth: true
            QQC2.Label { text: qsTr("Estação:") }
            QQC2.ComboBox {
                id: filtroCombo
                model: ["Todas", "Cozinha", "Bar"]
                onCurrentIndexChanged: page.carregar()
            }
            Item { Layout.fillWidth: true }
            QQC2.ToolButton {
                icon.name: "view-refresh"
                text: qsTr("Atualizar")
                display: QQC2.AbstractButton.IconOnly
                QQC2.ToolTip.text: qsTr("Atualizar")
                Accessible.name: qsTr("Atualizar")
                onClicked: page.carregar()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing

        ListView {
            id: kdsList
            visible: page.itens.length > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: page.itens
            clip: true
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}
            delegate: Rectangle {
                width: kdsList.width
                height: kdsLinha.implicitHeight + Kirigami.Units.smallSpacing * 2
                radius: Kirigami.Units.smallRadius
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Kirigami.Theme.disabledTextColor
                RowLayout {
                    id: kdsLinha
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.smallSpacing
                    ColumnLayout {
                        Layout.fillWidth: true
                        QQC2.Label {
                            text: modelData.quantidade + "x " + modelData.produto
                            font.bold: true
                        }
                        QQC2.Label {
                            text: (modelData.mesaNumero ? qsTr("Mesa ") + modelData.mesaNumero + " · " : "")
                                  + (modelData.ticket ? qsTr("Comanda ") + modelData.ticket + " · " : "")
                                  + modelData.estacao + " · " + modelData.enviadoEm.slice(11, 16)
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                        }
                        QQC2.Label {
                            visible: modelData.observacao.length > 0
                            text: "Obs: " + modelData.observacao
                            font: Kirigami.Theme.smallFont
                        }
                    }
                    QQC2.ToolButton {
                        visible: !modelData.pronto
                        icon.name: "object-ok"
                        text: qsTr("Pronto")
                        QQC2.ToolTip.text: qsTr("Marcar pronto")
                        Accessible.name: qsTr("Marcar pronto")
                        onClicked: {
                            pdvController.marcarItemPronto(modelData.itemId)
                            page.carregar()
                        }
                    }
                    QQC2.ToolButton {
                        visible: modelData.pronto
                        icon.name: "go-next"
                        text: qsTr("Servir")
                        QQC2.ToolTip.text: qsTr("Marcar servido")
                        Accessible.name: qsTr("Marcar servido")
                        onClicked: {
                            pdvController.marcarItemServido(modelData.itemId)
                            page.carregar()
                        }
                    }
                }
            }
        }

        Kirigami.PlaceholderMessage {
            visible: page.itens.length === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "document-print"
            text: qsTr("Nada em produção no momento")
            explanation: qsTr("Itens enviados da venda aparecem aqui")
        }
    }

    Connections {
        target: pdvController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) { page.notificarSucesso(msg) }
    }
}
