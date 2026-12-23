import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: qsTr("Mesas")

    property int mesaSelecionada: -1
    property string modoSelecao: ""
    property bool modoEdicao: false
    property bool modoMapa: false

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    // ─── Header: alertas ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: page.mesaSelecionada >= 0
            type: Kirigami.MessageType.Information
            text: page.modoSelecao === "transferir"
                ? "Selecione uma mesa LIVRE para transferir"
                : "Selecione uma mesa OCUPADA para juntar"
            Layout.fillWidth: true
            showCloseButton: true
            onVisibleChanged: {
                if (!visible) {
                    page.mesaSelecionada = -1
                    page.modoSelecao = ""
                }
            }
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
    }

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: page.modoMapa ? qsTr("Ver grade") : qsTr("Ver mapa")
            icon.name: "edit-map"
            onTriggered: page.modoMapa = !page.modoMapa
        },
        Kirigami.Action {
            text: page.modoEdicao ? "Concluir edição do layout" : "Editar layout das mesas"
            icon.name: "edit-map"
            onTriggered: page.modoEdicao = !page.modoEdicao
        },
        Kirigami.Action {
            text: qsTr("Venda rápida (F2)")
            icon.name: "shoppingcart"
            onTriggered: {
                if (pdvController.novaVendaBalcao())
                    applicationWindow().irPara("VendaPage.qml")
            }
        },
        Kirigami.Action {
            text: qsTr("Delivery")
            icon.name: "vehicle"
            onTriggered: {
                if (caixaController.turnoAberto) {
                    deliveryEntregadorField.text = ""
                    deliveryTaxaField.text = "0,00"
                    deliveryEnderecoField.text = ""
                    deliveryDialog.open()
                } else {
                    erroMsg.text = "Abra o caixa primeiro"
                    erroMsg.visible = true
                }
            }
        }
    ]

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        Kirigami.Heading {
            level: 2
            text: qsTr("Mesas do salão")
        }

        GridView {
            id: grid
            visible: !page.modoMapa && mesasModel.count > 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: Math.max(Kirigami.Units.gridUnit * 9,
                                width / Math.max(2, Math.floor(width / (Kirigami.Units.gridUnit * 10))))
            cellHeight: Kirigami.Units.gridUnit * 12
            model: mesasModel
            cacheBuffer: 200
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}

            delegate: Rectangle {
                width: grid.cellWidth - Kirigami.Units.largeSpacing
                height: grid.cellHeight - Kirigami.Units.largeSpacing

                radius: Kirigami.Units.smallRadius
                color: Kirigami.Theme.backgroundColor
                border.width: 1
                border.color: Kirigami.Theme.disabledTextColor
                    // Clique no card (selecionar/abrir mesa). Fica abaixo dos botões internos.
                    MouseArea {
                        anchors.fill: parent
                        onClicked: {
                            if (page.mesaSelecionada >= 0 && page.mesaSelecionada !== model.mesaId) {
                                if (page.modoSelecao === "transferir" && model.status === "livre") {
                                    pdvController.transferirMesa(page.mesaSelecionada, model.mesaId, "")
                                    page.mesaSelecionada = -1
                                    page.modoSelecao = ""
                                } else if (page.modoSelecao === "juntar" && model.status === "ocupada") {
                                    pdvController.juntarMesas(page.mesaSelecionada, model.mesaId, "")
                                    page.mesaSelecionada = -1
                                    page.modoSelecao = ""
                                } else {
                                    erroMsg.text = page.modoSelecao === "transferir"
                                        ? "Mesa de destino deve estar LIVRE"
                                        : "Mesa de destino deve estar OCUPADA"
                                    erroMsg.visible = true
                                }
                                return
                        }
                        if ((model.status === "livre" || model.status === "ocupada")
                                && pdvController.abrirMesa(model.mesaId))
                            applicationWindow().irPara("VendaPage.qml")
                        }
                    }
                    ColumnLayout {
                    id: mesaCard
                    anchors.fill: parent
                    anchors.margins: Kirigami.Units.largeSpacing
                    spacing: Kirigami.Units.smallSpacing

                    RowLayout {
                        Layout.fillWidth: true
                        Kirigami.Heading {
                            level: 4
                            text: "Mesa " + model.numero
                            Layout.fillWidth: true
                        }
                        StatusBadge {
                            text: model.status
                            tone: model.status === "livre" ? "positive"
                                : model.status === "ocupada" ? "warning"
                                : model.status === "fechamento" ? "negative" : "neutral"
                        }
                    }

                    QQC2.Label {
                        text: model.identificacao
                        Layout.alignment: Qt.AlignHCenter
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                    }

                    QQC2.Label {
                        visible: model.status !== "livre"
                        text: model.totalTexto
                        font.bold: true
                        Layout.alignment: Qt.AlignHCenter
                    }

                    QQC2.Label {
                        visible: model.abertaDesde !== ""
                        text: model.itens + " item(s)"
                        font: Kirigami.Theme.smallFont
                        Layout.alignment: Qt.AlignHCenter
                    }

                    QQC2.Label {
                        visible: model.comandas > 1
                        text: model.comandas + " comandas"
                        font: Kirigami.Theme.smallFont
                        font.bold: true
                        Layout.alignment: Qt.AlignHCenter
                    }

                    QQC2.Label {
                        visible: model.abertaDesde !== ""
                        text: "Aberta: " + model.abertaDesde
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        Layout.alignment: Qt.AlignHCenter
                    }

                    // Botões de ação para mesas ocupadas
                    RowLayout {
                        visible: model.status === "ocupada"
                        Layout.fillWidth: true
                        spacing: Kirigami.Units.smallSpacing

                        QQC2.ToolButton {
                            icon.name: "go-jump"
                            text: qsTr("Transferir para outra mesa");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Transferir para outra mesa"
                            Accessible.name: qsTr("Transferir mesa")
                            onClicked: {
                                page.mesaSelecionada = model.mesaId
                                page.modoSelecao = "transferir"
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-join"
                            text: qsTr("Juntar com outra mesa");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Juntar com outra mesa"
                            Accessible.name: qsTr("Juntar mesas")
                            onClicked: {
                                page.mesaSelecionada = model.mesaId
                                page.modoSelecao = "juntar"
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "view-list-details"
                            text: qsTr("Ver comandas da mesa");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Ver comandas da mesa"
                            Accessible.name: qsTr("Ver comandas da mesa")
                            onClicked: {
                                comandasDialog.mesaNumero = model.numero
                                comandasDialog.comandas = pdvController.listarComandasMesa(model.mesaId)
                                comandasDialog.open()
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "document-print"
                            text: qsTr("Imprimir pré-conta");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Imprimir pré-conta"
                            Accessible.name: qsTr("Imprimir pré-conta")
                            onClicked: {
                                if (pdvController.abrirMesa(model.mesaId))
                                    pdvController.imprimirConferenciaMesa()
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "list-add"
                            text: qsTr("Nova comanda nesta mesa");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Nova comanda nesta mesa"
                            Accessible.name: qsTr("Nova comanda")
                            onClicked: {
                                comandaDialog.mesaId = model.mesaId
                                pessoasSpin.value = 1
                                comandaDialog.open()
                            }
                        }
                        QQC2.ToolButton {
                            // x/y/w/h só valem no mapa; na grade não há efeito
                            visible: page.modoEdicao && page.modoMapa
                            icon.name: "edit"
                            text: qsTr("Editar posição/tamanho/setor");
                            display: QQC2.AbstractButton.IconOnly
                            QQC2.ToolTip.text: "Editar posição/tamanho/setor"
                            Accessible.name: qsTr("Editar layout da mesa")
                            onClicked: {
                                layoutDialog.mesaId = model.mesaId
                                layoutDialog.mesaNumero = model.numero
                                xField.text = model.x
                                yField.text = model.y
                                wField.text = model.w
                                hField.text = model.h
                                areaField.text = model.area
                                layoutDialog.open()
                            }
                        }
                    }
                }
            }
        }

        // Modo mapa: retângulos por x/y/w/h persistidos; arrastar grava a posição
        Item {
            id: mapaArea
            visible: page.modoMapa
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true

            QQC2.Label {
                anchors.top: parent.top
                anchors.horizontalCenter: parent.horizontalCenter
                text: qsTr("Arraste as mesas para reposicionar · duplo clique abre a mesa")
                color: Kirigami.Theme.disabledTextColor
                font: Kirigami.Theme.smallFont
            }

            Repeater {
                model: mesasModel
                Rectangle {
                    id: mesaRet
                    property bool temLayout: model.w > 0 && model.h > 0
                    x: temLayout ? model.x : Kirigami.Units.largeSpacing + (index % 6) * Kirigami.Units.gridUnit * 11
                    y: temLayout ? model.y : Kirigami.Units.gridUnit * 3 + Math.floor(index / 6) * Kirigami.Units.gridUnit * 8
                    width: temLayout ? model.w : Kirigami.Units.gridUnit * 10
                    height: temLayout ? model.h : Kirigami.Units.gridUnit * 6
                    radius: Kirigami.Units.cornerRadius
                    color: model.status === "livre" ? Kirigami.Theme.backgroundColor
                        : model.status === "ocupada" ? Kirigami.Theme.alternateBackgroundColor
                        : Kirigami.Theme.negativeBackgroundColor
                    border.width: 1
                    border.color: Kirigami.Theme.disabledTextColor

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: Kirigami.Units.smallSpacing
                        QQC2.Label {
                            text: qsTr("Mesa ") + model.numero
                            font.bold: true
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: model.status + (model.comandas > 1 ? " · " + model.comandas + " comandas" : "")
                            font: Kirigami.Theme.smallFont
                            Layout.alignment: Qt.AlignHCenter
                        }
                        QQC2.Label {
                            text: model.area
                            font: Kirigami.Theme.smallFont
                            color: Kirigami.Theme.disabledTextColor
                            Layout.alignment: Qt.AlignHCenter
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        drag.target: mesaRet
                        drag.minimumX: 0
                        drag.minimumY: 0
                        drag.maximumX: Math.max(0, mapaArea.width - mesaRet.width)
                        drag.maximumY: Math.max(0, mapaArea.height - mesaRet.height)
                        onReleased: mesasModel.salvarLayout(
                            model.mesaId, mesaRet.x, mesaRet.y, mesaRet.width, mesaRet.height, model.area)
                        onDoubleClicked: {
                            if (pdvController.abrirMesa(model.mesaId))
                                applicationWindow().irPara("VendaPage.qml")
                        }
                    }
                    }
                }
            }

        // Placeholder quando sem mesas
        Kirigami.PlaceholderMessage {
            visible: mesasModel.count === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "view-list-icons"
            text: qsTr("Nenhuma mesa cadastrada")
            explanation: "Cadastre mesas em Configurações"
        }
    }

    // Comandas abertas de uma mesa. Abrir uma comanda retoma o pedido na venda;
    // o cancelamento e a transferência de itens ficam na tela de venda.
    Kirigami.Dialog {
        id: comandasDialog
        property int mesaNumero: 0
        property var comandas: []
        title: qsTr("Comandas da mesa %1").arg(mesaNumero)
        standardButtons: Kirigami.Dialog.Close
        preferredWidth: Kirigami.Units.gridUnit * 22
        modal: true
        ColumnLayout {
            spacing: Kirigami.Units.smallSpacing
            Kirigami.PlaceholderMessage {
                visible: comandasDialog.comandas.length === 0
                Layout.fillWidth: true
                text: qsTr("Nenhuma comanda aberta nesta mesa")
            }
            Repeater {
                model: comandasDialog.comandas
                delegate: RowLayout {
                    Layout.fillWidth: true
                    QQC2.Label {
                        Layout.fillWidth: true
                        text: qsTr("Comanda %1%2 · %3 pessoa(s) · %4")
                            .arg(modelData.id)
                            .arg(modelData.ticket ? " (" + modelData.ticket + ")" : "")
                            .arg(modelData.pessoas)
                            .arg(calculosController.formatarBRL(modelData.totalCentavos))
                        elide: Text.ElideRight
                    }
                    QQC2.Button {
                        text: qsTr("Abrir")
                        onClicked: {
                            if (pdvController.carregarPedido(modelData.id)) {
                                comandasDialog.close()
                                applicationWindow().irPara("VendaPage.qml")
                            }
                        }
                    }
                }
            }
        }
    }

    Kirigami.Dialog {
        id: deliveryDialog
        title: qsTr("Novo delivery")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18
        modal: true
        onAccepted: {
            // Taxa segue como texto: o backend faz o parse e recusa valor inválido
            // Só sai da tela se o pedido abriu; em erro, a mensagem fica aqui
            if (pdvController.abrirDelivery(deliveryEntregadorField.text, deliveryTaxaField.text, deliveryEnderecoField.text))
                applicationWindow().irPara("VendaPage.qml")
        }
        ColumnLayout {
            QQC2.TextField { id: deliveryEntregadorField; placeholderText: qsTr("Entregador"); Layout.fillWidth: true }
            QQC2.TextField {
                id: deliveryTaxaField
                placeholderText: qsTr("Taxa de entrega (R$)")
                inputMethodHints: Qt.ImhFormattedNumbersOnly
                Layout.fillWidth: true
            }
            QQC2.TextField { id: deliveryEnderecoField; placeholderText: qsTr("Endereço de entrega"); Layout.fillWidth: true }
        }
    }

    // ─── Diálogo de layout da mesa (posição/tamanho/setor persistidos) ───
    Kirigami.Dialog {
        id: layoutDialog
        property int mesaId: -1
        property int mesaNumero: 0
        title: "Layout da Mesa " + mesaNumero
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16
        modal: true
        // Texto que não é número vira -1: o backend recusa com mensagem, em vez de
        // gravar 0 (mesa de tamanho zero some do mapa). Aceita vírgula decimal.
        function numeroOuInvalido(texto) {
            var v = parseFloat(texto.replace(",", "."))
            return isNaN(v) ? -1 : v
        }
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled =
            Qt.binding(function() {
                return layoutDialog.numeroOuInvalido(xField.text) >= 0
                    && layoutDialog.numeroOuInvalido(yField.text) >= 0
                    && layoutDialog.numeroOuInvalido(wField.text) > 0
                    && layoutDialog.numeroOuInvalido(hField.text) > 0
            })
        onAccepted: mesasModel.salvarLayout(
            mesaId,
            numeroOuInvalido(xField.text), numeroOuInvalido(yField.text),
            numeroOuInvalido(wField.text), numeroOuInvalido(hField.text),
            areaField.text.trim())
        ColumnLayout {
            QQC2.TextField { id: xField; placeholderText: "X"; Layout.fillWidth: true }
            QQC2.TextField { id: yField; placeholderText: "Y"; Layout.fillWidth: true }
            QQC2.TextField { id: wField; placeholderText: "Largura"; Layout.fillWidth: true }
            QQC2.TextField { id: hField; placeholderText: "Altura"; Layout.fillWidth: true }
            QQC2.TextField { id: areaField; placeholderText: "Setor"; Layout.fillWidth: true }
        }
    }

    // ─── Nova comanda na mesa (pessoas; garçom = operador atual) ───
    Kirigami.Dialog {
        id: comandaDialog
        property int mesaId: -1
        title: qsTr("Nova comanda")
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 14
        modal: true
        onAccepted: {
            if (pdvController.abrirComandaMesa(mesaId, pessoasSpin.value, 0, ""))
                applicationWindow().irPara("VendaPage.qml")
        }
        ColumnLayout {
            QQC2.Label { text: "Número de pessoas" }
            QQC2.SpinBox { id: pessoasSpin; from: 1; to: 50; value: 1 }
        }
    }

    Connections {
        target: pdvController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) {
            page.notificarSucesso(msg)
            mesasModel.refresh()
        }
    }

    Connections {
        target: mesasModel
        function onErroOcorrido(msg) { erroMsg.text = msg; erroMsg.visible = true }
    }
}
