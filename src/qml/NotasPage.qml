import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.ScrollablePage {
    id: page
    title: "Notas fiscais"

    property string periodoSelecionado: "todos"  // todos, hoje, 7d, mes_atual, mes_anterior
    property string modeloSelecionado: "todos"   // todos, 65, 55

    function formatarBRL(centavos) {
        var v = (Number(centavos || 0) / 100).toFixed(2).replace(".", ",")
        return "R$ " + v.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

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

        // ─── Banner de contingência ───
        Kirigami.InlineMessage {
            id: contingenciaBanner
            visible: notasModel.numerosContingencia > 0
            type: Kirigami.MessageType.Warning
            text: notasModel.numerosContingencia + " nota(s) em contingência — transmissão pendente"
            Layout.fillWidth: true
            icon: Kirigami.Icon { source: "data-warning" }
            actions: RowLayout {
                QQC2.Button {
                    text: "Transmitir todas"
                    icon.name: "network-transmit-receive"
                    onClicked: notasModel.transmitirContingencia()
                }
            }
        }

        // ─── Busca ───
        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por número, chave, CPF ou pedido..."
            onTextChanged: notasModel.buscar(text)
        }

        // ─── Filtros: status ───
        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 3
            clip: true
            contentWidth: statusRow.width

            RowLayout {
                id: statusRow
                spacing: Kirigami.Units.smallSpacing
                QQC2.ButtonGroup { id: statusGroup; exclusive: true }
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
        }

        // ─── Filtros: período e modelo ───
        RowLayout {
            Layout.fillWidth: true
            QQC2.Label { text: "Período:" }
            QQC2.ComboBox {
                id: periodoCombo
                model: ["Todos", "Hoje", "7 dias", "Mês atual", "Mês anterior"]
                Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                onCurrentIndexChanged: {
                    page.periodoSelecionado = ["todos", "hoje", "7d", "mes_atual", "mes_anterior"][currentIndex]
                    notasModel.refresh()
                }
            }
            Item { Layout.fillWidth: true }
            QQC2.Label { text: "Modelo:" }
            QQC2.ComboBox {
                id: modeloCombo
                model: ["Todos", "NFC-e (65)", "NF-e (55)"]
                Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                onCurrentIndexChanged: {
                    page.modeloSelecionado = ["todos", "65", "55"][currentIndex]
                    notasModel.refresh()
                }
            }
        }

        // ─── Lista de notas ───
        ListView {
            id: notasList
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: notasModel
            clip: true
            reuseItems: true
            ScrollBar.vertical: QQC2.ScrollBar {}

            delegate: Kirigami.Card {
                width: notasList.width
                contentItem: ColumnLayout {
                    Layout.fillWidth: true

                    // Linha 1: título + badge + valor
                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label {
                            text: "NFC-e nº " + model.numero + " / série " + model.serie
                            font.bold: true
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        // Badge de status com implicitWidth
                        Rectangle {
                            implicitWidth: statusLabel.implicitWidth + Kirigami.Units.largeSpacing
                            implicitHeight: Kirigami.Units.gridUnit * 1.4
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
                                id: statusLabel
                                anchors.centerIn: parent
                                text: model.status
                                font.pixelSize: Kirigami.Units.gridUnit * 0.75
                            }
                        }
                    }

                    // Linha 2: pedido, data, modelo
                    QQC2.Label {
                        text: "Ped #" + model.pedidoId + "  |  " + model.emitidaEm + "  |  Modelo " + (model.modelo || "65")
                        font.pixelSize: Kirigami.Units.gridUnit * 0.8
                        color: Kirigami.Theme.disabledTextColor
                        Layout.fillWidth: true
                    }

                    // Linha 3: motivo SEFAZ (se rejeitada) ou tempo de contingência
                    RowLayout {
                        visible: model.status === "rejeitada" && model.motivoSefaz.length > 0
                        Kirigami.Icon {
                            source: "data-warning"
                            color: Kirigami.Theme.negativeTextColor
                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                        }
                        QQC2.Label {
                            text: model.motivoSefaz
                            color: Kirigami.Theme.negativeTextColor
                            font: Kirigami.Theme.smallFont
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                    RowLayout {
                        visible: model.status === "contingencia"
                        Kirigami.Icon {
                            source: "data-warning"
                            color: Kirigami.Theme.warningTextColor
                            Layout.preferredWidth: Kirigami.Units.iconSizes.small
                            Layout.preferredHeight: Kirigami.Units.iconSizes.small
                        }
                        QQC2.Label {
                            text: "Pendente de transmissão"
                            color: Kirigami.Theme.warningTextColor
                            font: Kirigami.Theme.smallFont
                            Layout.fillWidth: true
                        }
                    }

                    // Ações
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        QQC2.ToolButton {
                            icon.name: "view-formatted-text"
                            ToolTip.text: "Detalhes"
                            onClicked: {
                                detalhesDialog.notaId = model.id
                                detalhesDialog.numero = model.numero
                                detalhesDialog.serie = model.serie
                                detalhesDialog.status = model.status
                                detalhesDialog.chaveAcesso = model.chaveAcesso
                                detalhesDialog.motivoSefaz = model.motivoSefaz
                                detalhesDialog.open()
                            }
                        }
                        QQC2.ToolButton {
                            icon.name: "document-print"
                            ToolTip.text: "Reimprimir DANFE"
                            onClicked: notasController.reimprimirDanfe(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "view-refresh"
                            ToolTip.text: "Reenviar"
                            visible: model.status === "contingencia" || model.status === "rejeitada"
                            onClicked: notasController.reenviarNota(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-delete"
                            ToolTip.text: "Cancelar"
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

        // ─── Ações em lote ───
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            QQC2.Button {
                text: "Exportar XMLs"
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

            QQC2.Button {
                text: "Fechamento contador"
                icon.name: "document-zip"
                Layout.fillWidth: true
                onClicked: contadorDialog.open()
            }
        }
    }

    // ─── Diálogo de detalhes ───
    QQC2.Dialog {
        id: detalhesDialog
        title: "Detalhes da nota"
        property int notaId: 0
        property int numero: 0
        property int serie: 0
        property string status: ""
        property string chaveAcesso: ""
        property string motivoSefaz: ""
        standardButtons: QQC2.Dialog.Close
        width: Kirigami.Units.gridUnit * 20

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            QQC2.Label { text: "NFC-e nº " + detalhesDialog.numero + " / série " + detalhesDialog.serie; font.bold: true }
            QQC2.Label { text: "Status: " + detalhesDialog.status }

            QQC2.Label { text: "Chave de acesso:"; font.bold: true; visible: detalhesDialog.chaveAcesso.length > 0 }
            RowLayout {
                visible: detalhesDialog.chaveAcesso.length > 0
                QQC2.Label {
                    text: detalhesDialog.chaveAcesso
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font.family: "monospace"
                    font.pixelSize: Kirigami.Units.gridUnit * 0.8
                }
                QQC2.Button {
                    text: "Copiar"
                    icon.name: "edit-copy"
                    onClicked: {
                        // Copy to clipboard
                        console.log("Chave copiada:", detalhesDialog.chaveAcesso)
                    }
                }
            }

            QQC2.Label {
                text: "Motivo SEFAZ: " + detalhesDialog.motivoSefaz
                visible: detalhesDialog.motivoSefaz.length > 0
                color: Kirigami.Theme.negativeTextColor
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }
        }
    }

    // ─── Diálogo de cancelamento (corrigido: não fecha com texto inválido) ───
    QQC2.Dialog {
        id: cancelDialog
        title: "Cancelar NFC-e"
        property int notaId: 0
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        // Desabilita OK enquanto justificativa < 15 chars
        footer: QQC2.DialogButtonBox {
            QQC2.Button {
                text: "Cancelar nota"
                enabled: justificativaField.text.trim().length >= 15
                onClicked: {
                    if (cancelDialog.notaId > 0) {
                        notasController.cancelarNota(cancelDialog.notaId, justificativaField.text.trim())
                        justificativaField.text = ""
                        cancelDialog.close()
                    }
                }
            }
            QQC2.Button {
                text: "Voltar"
                onClicked: {
                    justificativaField.text = ""
                    cancelDialog.close()
                }
            }
        }

        ColumnLayout {
            QQC2.Label {
                text: "Justificativa (15–255 caracteres): "
                + justificativaField.text.trim().length + "/15 — máx. 255"
            }
            QQC2.TextArea {
                id: justificativaField
                placeholderText: "Motivo do cancelamento..."
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 4
                maximumLength: 255
            }
        }
    }

    // ─── Diálogo de exportação ───
    QQC2.Dialog {
        id: exportDialog
        title: "Exportar XMLs"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var mes = mesField.text.trim()
            if (/^\d{4}-(0[1-9]|1[0-2])$/.test(mes)) {
                notasController.exportarMes(mes)
            } else {
                erroMsg.text = "Mês inválido. Use AAAA-MM (ex: 2026-12)"
                erroMsg.visible = true
            }
        }

        ColumnLayout {
            QQC2.TextField {
                id: mesField
                placeholderText: "Mês (AAAA-MM, ex: 2026-12)"
                Layout.fillWidth: true
                text: new Date().getFullYear() + "-" + String(new Date().getMonth() + 1).padStart(2, "0")
            }
        }
    }

    // ─── Diálogo de inutilização ───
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
            if (isNaN(serie) || isNaN(numIni) || isNaN(numFim) || numIni > numFim || just.length < 15) {
                erroMsg.text = "Preencha corretamente. numIni ≤ numFim. Justificativa mín. 15 caracteres."
                erroMsg.visible = true
                return
            }
            notasController.inutilizarFaixa(serie, numIni, numFim, just)
        }

        ColumnLayout {
            QQC2.TextField { id: serieField; placeholderText: "Série"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly; text: "1" }
            QQC2.TextField { id: numIniField; placeholderText: "Número inicial"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly }
            QQC2.TextField { id: numFimField; placeholderText: "Número final"; Layout.fillWidth: true; inputMethodHints: Qt.ImhDigitsOnly }
            QQC2.TextArea { id: inutJustField; placeholderText: "Justificativa (mín. 15 caracteres)"; Layout.fillWidth: true; Layout.preferredHeight: Kirigami.Units.gridUnit * 3; maximumLength: 255 }
        }
    }

    // ─── Diálogo de fechamento do contador ───
    QQC2.Dialog {
        id: contadorDialog
        title: "Fechamento do contador"
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var mes = mesContadorField.text.trim()
            if (/^\d{4}-(0[1-9]|1[0-2])$/.test(mes)) {
                var path = configController.fechamentoContador(mes)
                if (path) {
                    sucessoMsg.text = "ZIP gerado: " + path
                    sucessoMsg.visible = true
                }
            } else {
                erroMsg.text = "Mês inválido. Use AAAA-MM"
                erroMsg.visible = true
            }
        }

        ColumnLayout {
            QQC2.Label { text: "Gera ZIP com XMLs de venda, cancelamento e resumo CSV:"; wrapMode: Text.WordWrap; Layout.fillWidth: true }
            QQC2.TextField {
                id: mesContadorField
                placeholderText: "Mês (AAAA-MM)"
                Layout.fillWidth: true
                text: new Date().getFullYear() + "-" + String(new Date().getMonth() + 1).padStart(2, "0")
            }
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
