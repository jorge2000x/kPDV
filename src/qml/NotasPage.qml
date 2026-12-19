import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ScrollablePage {
    id: page
    title: "Notas fiscais"

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // Banner de contingência — Fase 3
        Kirigami.InlineMessage {
            id: contingenciaBanner
            visible: notasModel.numerosContingencia > 0
            type: Kirigami.MessageType.Warning
            text: "⚠ " + notasModel.numerosContingencia + " nota(s) em contingência — transmissãopendente"
            Layout.fillWidth: true
            actions: RowLayout {
                QQC2.Button {
                    text: "Transmitir"
                    icon.name: "network-transmit-receive"
                    onClicked: notasModel.transmitirContingencia()
                }
            }
        }

        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por número, chave ou CPF..."
            onTextChanged: notasModel.buscar(text)
        }

        // Filtros de status
        QQC2.ButtonGroup { id: statusGroup; exclusive: true }
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Todas"
                checkable: true
                checked: true
                QQC2.ButtonGroup.group: statusGroup
                onToggled: if (checked) notasModel.filtrarPorStatus("")
            }
            QQC2.Button {
                text: "Autorizadas"
                checkable: true
                QQC2.ButtonGroup.group: statusGroup
                onToggled: if (checked) notasModel.filtrarPorStatus("autorizada")
            }
            QQC2.Button {
                text: "Contingência"
                checkable: true
                QQC2.ButtonGroup.group: statusGroup
                onToggled: if (checked) notasModel.filtrarPorStatus("contingencia")
            }
            QQC2.Button {
                text: "Rejeitadas"
                checkable: true
                QQC2.ButtonGroup.group: statusGroup
                onToggled: if (checked) notasModel.filtrarPorStatus("rejeitada")
            }
            QQC2.Button {
                text: "Canceladas"
                checkable: true
                QQC2.ButtonGroup.group: statusGroup
                onToggled: if (checked) notasModel.filtrarPorStatus("cancelada")
            }
        }

        // Lista de notas
        ListView {
            id: notasList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: notasModel
            clip: true
            reuseItems: true

            delegate: Kirigami.Card {
                width: notasList.width
                contentItem: RowLayout {
                    ColumnLayout {
                        Layout.fillWidth: true
                        RowLayout {
                            QQC2.Label {
                                text: "NFC-e nº " + model.numero + " / série " + model.serie
                                font.bold: true
                            }
                            Rectangle {
                                width: Kirigami.Units.gridUnit * 2
                                height: Kirigami.Units.gridUnit
                                radius: Kirigami.Units.smallSpacing
                                color: {
                                    switch (model.status) {
                                    case "autorizada": return Kirigami.Theme.positiveBackgroundColor
                                    case "contingencia": return Kirigami.Theme.warningBackgroundColor
                                    case "rejeitada": return Kirigami.Theme.negativeBackgroundColor
                                    case "cancelada": return Kirigami.Theme.disabledBackgroundColor
                                    default: return Kirigami.Theme.backgroundColor
                                    }
                                }
                                QQC2.Label {
                                    anchors.centerIn: parent
                                    text: model.status
                                    font.pixelSize: Kirigami.Units.gridUnit * 0.7
                                }
                            }
                        }
                        QQC2.Label {
                            text: "Ped #" + model.pedidoId + "  |  " + model.emitidaEm
                            font.pixelSize: Kirigami.Units.gridUnit * 0.8
                            color: Kirigami.Theme.disabledTextColor
                        }
                        QQC2.Label {
                            visible: model.status === "contingencia"
                            text: "⚠ Pendente de transmissão"
                            color: Kirigami.Theme.warningTextColor
                            font.pixelSize: Kirigami.Units.gridUnit * 0.8
                        }
                    }

                    RowLayout {
                        QQC2.ToolButton {
                            icon.name: "document-print"
                            ToolTip.text: "Reimprimir DANFE"
                            onClicked: notasController.reimprimirDanfe(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "view-refresh"
                            ToolTip.text: "Reenviar contingência"
                            visible: model.status === "contingencia"
                            onClicked: notasController.reenviarNota(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-delete"
                            ToolTip.text: "Cancelar NFC-e"
                            visible: model.status === "autorizada"
                            onClicked: {
                                cancelDialog.notaId = model.id
                                cancelDialog.open()
                            }
                        }
                    }
                }
            }
        }

        // Ações em lote
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            QQC2.Button {
                text: "Exportar XMLs do mês"
                icon.name: "document-save-as"
                Layout.fillWidth: true
                onClicked: exportDialog.open()
            }

            QQC2.Button {
                text: "Inutilizar numeração"
                icon.name: "edit-delete"
                Layout.fillWidth: true
                onClicked: inutilizarDialog.open()
            }
        }
    }

    // Dialog de cancelamento
    QQC2.Dialog {
        id: cancelDialog
        title: "Cancelar NFC-e"
        property int notaId: 0
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            if (cancelDialog.notaId > 0) {
                var just = justificativaField.text.trim()
                if (just.length < 15) {
                    erroMsg.text = "Justificativa deve ter pelo menos 15 caracteres."
                    erroMsg.visible = true
                    return
                }
                notasController.cancelarNota(cancelDialog.notaId, just)
                justificativaField.text = ""
            }
        }

        ColumnLayout {
            QQC2.Label { text: "Justificativa (15–255 caracteres):" }
            QQC2.TextArea {
                id: justificativaField
                placeholderText: "Motivo do cancelamento..."
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 4
            }
        }
    }

    // Dialog de exportação
    QQC2.Dialog {
        id: exportDialog
        title: "Exportar XMLs"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            if (mesField.text.length > 0) {
                notasController.exportarMes(mesField.text)
            }
        }

        ColumnLayout {
            QQC2.TextField {
                id: mesField
                placeholderText: "Mês (AAAA-MM, ex: 2026-12)"
                Layout.fillWidth: true
            }
        }
    }

    // Dialog de inutilização
    QQC2.Dialog {
        id: inutilizarDialog
        title: "Inutilizar numeração"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var serie = parseInt(serieField.text)
            var numIni = parseInt(numIniField.text)
            var numFim = parseInt(numFimField.text)
            var just = inutJustField.text.trim()
            if (isNaN(serie) || isNaN(numIni) || isNaN(numFim) || just.length < 15) {
                erroMsg.text = "Preencha todos os campos. Justificativa mín. 15 caracteres."
                erroMsg.visible = true
                return
            }
            notasController.inutilizarFaixa(serie, numIni, numFim, just)
        }

        ColumnLayout {
            QQC2.TextField { id: serieField; placeholderText: "Série"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly }
            QQC2.TextField { id: numIniField; placeholderText: "Número inicial"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly }
            QQC2.TextField { id: numFimField; placeholderText: "Número final"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly }
            QQC2.TextArea { id: inutJustField; placeholderText: "Justificativa (mín. 15 caracteres)"; Layout.fillWidth: true; Layout.preferredHeight: Kirigami.Units.gridUnit * 3 }
        }
    }

    Connections {
        target: notasController
        function onErro(msg) { erroMsg.text = msg; erroMsg.visible = true }
        function onSucesso(msg) {
            sucessoMsg.text = msg
            sucessoMsg.visible = true
            notasModel.refresh()
        }
    }
}
