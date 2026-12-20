import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv
import "components"

Kirigami.Page {
    id: page
    title: "Notas fiscais"

    property string periodoSelecionado: "todos"
    property string modeloSelecionado: "todos"

    TextEdit { id: clipboardHelper; visible: false }

    function formatarBRL(centavos) {
        var v = (Number(centavos || 0) / 100).toFixed(2).replace(".", ",")
        return "R$ " + v.replace(/\B(?=(\d{3})+(?!\d))/g, ".")
    }

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    // ─── Actions no header ───
    actions: [
        Kirigami.Action {
            text: "Exportar XMLs"
            icon.name: "document-save-as"
            onTriggered: exportDialog.open()
        },
        Kirigami.Action {
            text: "Inutilizar"
            icon.name: "edit-delete"
            onTriggered: inutilizarDialog.open()
        },
        Kirigami.Action {
            text: "Fechamento contador"
            icon.name: "document-zip"
            onTriggered: contadorDialog.open()
        }
    ]

    // ─── Header: alertas persistentes ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            visible: notasModel.numerosContingencia > 0
            type: Kirigami.MessageType.Warning
            text: notasModel.numerosContingencia + " nota(s) em contingência — transmissão pendente"
            Layout.fillWidth: true
            icon.name: "data-warning"
            actions: [
                Kirigami.Action {
                    text: "Transmitir todas"
                    icon.name: "network-transmit-receive"
                    onTriggered: notasModel.transmitirContingencia()
                }
            ]
        }
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.largeSpacing
        spacing: Kirigami.Units.largeSpacing

        // ─── Busca ───
        Kirigami.SearchField {
            Layout.fillWidth: true
            placeholderText: "Buscar por número, chave, CPF ou pedido..."
            onTextChanged: notasModel.buscar(text)
        }

        // ─── Filtros: status ───
        QQC2.ScrollView {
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
            QQC2.Label { text: "Período:"; font: Kirigami.Theme.smallFont }
            QQC2.ComboBox {
                id: periodoCombo
                model: ["Todos", "Hoje", "7 dias", "Mês atual", "Mês anterior"]
                Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                onCurrentIndexChanged: {
                    page.periodoSelecionado = ["todos", "hoje", "7d", "mes_atual", "mes_anterior"][currentIndex]
                    notasModel.filtrarPorPeriodo(page.periodoSelecionado)
                }
            }
            Item { Layout.fillWidth: true }
            QQC2.Label { text: "Modelo:"; font: Kirigami.Theme.smallFont }
            QQC2.ComboBox {
                id: modeloCombo
                model: ["Todos", "NFC-e (65)", "NF-e (55)"]
                Layout.preferredWidth: Kirigami.Units.gridUnit * 10
                onCurrentIndexChanged: {
                    page.modeloSelecionado = ["todos", "65", "55"][currentIndex]
                    notasModel.filtrarPorModelo(page.modeloSelecionado)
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
            QQC2.ScrollBar.vertical: QQC2.ScrollBar {}

            delegate: Kirigami.Card {
                width: notasList.width
                contentItem: ColumnLayout {
                    Layout.fillWidth: true

                    // Linha 1: título + badge
                    RowLayout {
                        Layout.fillWidth: true
                        QQC2.Label {
                            text: "NFC-e nº " + model.numero + " / série " + model.serie
                            font.bold: true
                            Layout.fillWidth: true
                            elide: Text.ElideRight
                        }
                        StatusBadge {
                            text: model.status
                            tone: model.status === "autorizada" ? "positive"
                                : model.status === "contingencia" ? "warning"
                                : model.status === "rejeitada" ? "negative" : "neutral"
                        }
                    }

                    // Linha 2: pedido, data, modelo
                    QQC2.Label {
                        text: "Ped #" + model.pedidoId + "  |  " + model.emitidaEm + "  |  Modelo " + (model.modelo || "65")
                        font: Kirigami.Theme.smallFont
                        color: Kirigami.Theme.disabledTextColor
                        Layout.fillWidth: true
                    }

                    // Linha 3: motivo SEFAZ ou contingência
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
                            QQC2.ToolTip.text: "Detalhes"
                            Accessible.name: "Ver detalhes da nota"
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
                            QQC2.ToolTip.text: "Reimprimir DANFE"
                            Accessible.name: "Reimprimir DANFE"
                            onClicked: notasController.reimprimirDanfe(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "view-refresh"
                            QQC2.ToolTip.text: "Reenviar"
                            Accessible.name: "Reenviar nota"
                            visible: model.status === "contingencia" || model.status === "rejeitada"
                            onClicked: notasController.reenviarNota(model.id)
                        }
                        QQC2.ToolButton {
                            icon.name: "edit-delete"
                            QQC2.ToolTip.text: "Cancelar"
                            Accessible.name: "Cancelar nota"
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

        // ─── Placeholder quando filtro vazio ───
        Kirigami.PlaceholderMessage {
            visible: notasModel.count === 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            icon.name: "document-edit-sign"
            text: "Nenhuma nota fiscal neste filtro"
            explanation: "Ajuste os filtros ou realize uma venda"
        }
    }

    // ─── Diálogo de detalhes ───
    Kirigami.Dialog {
        id: detalhesDialog
        title: "Detalhes da nota"
        property int notaId: 0
        property int numero: 0
        property int serie: 0
        property string status: ""
        property string chaveAcesso: ""
        property string motivoSefaz: ""
        standardButtons: Kirigami.Dialog.Close
        preferredWidth: Kirigami.Units.gridUnit * 20

        ColumnLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Heading { level: 4; text: "NFC-e nº " + detalhesDialog.numero + " / série " + detalhesDialog.serie }
            QQC2.Label { text: "Status: " + detalhesDialog.status }

            QQC2.Label { text: "Chave de acesso:"; font.bold: true; visible: detalhesDialog.chaveAcesso.length > 0 }
            RowLayout {
                visible: detalhesDialog.chaveAcesso.length > 0
                QQC2.Label {
                    text: detalhesDialog.chaveAcesso
                    Layout.fillWidth: true
                    wrapMode: Text.WordWrap
                    font: Kirigami.Theme.fixedWidthFont
                }
                QQC2.Button {
                    text: "Copiar"
                    icon.name: "edit-copy"
                    onClicked: {
                        // Copia pelo TextEdit oculto (QML não tem acesso direto à área de transferência)
                        clipboardHelper.text = detalhesDialog.chaveAcesso
                        clipboardHelper.selectAll()
                        clipboardHelper.copy()
                        applicationWindow().showPassiveNotification("Chave copiada", "short")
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

    // ─── Diálogo de cancelamento ───
    Kirigami.Dialog {
        id: cancelDialog
        title: "Cancelar NFC-e"
        property int notaId: 0
        preferredWidth: Kirigami.Units.gridUnit * 16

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
                font: Kirigami.Theme.smallFont
            }
            QQC2.TextArea {
                id: justificativaField
                placeholderText: "Motivo do cancelamento..."
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 4
                onTextChanged: {
                    if (text.length > 255) text = text.substring(0, 255)
                }
            }
        }
    }

    // ─── Diálogo de exportação ───
    Kirigami.Dialog {
        id: exportDialog
        title: "Exportar XMLs"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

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
    Kirigami.Dialog {
        id: inutilizarDialog
        title: "Inutilizar numeração"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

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
            QQC2.TextArea { id: inutJustField; placeholderText: "Justificativa (mín. 15 caracteres)"; Layout.fillWidth: true; Layout.preferredHeight: Kirigami.Units.gridUnit * 3; onTextChanged: { if (text.length > 255) text = text.substring(0, 255) } }
        }
    }

    // ─── Diálogo de fechamento do contador ───
    Kirigami.Dialog {
        id: contadorDialog
        title: "Fechamento do contador"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 16

        onAccepted: {
            var mes = mesContadorField.text.trim()
            if (/^\d{4}-(0[1-9]|1[0-2])$/.test(mes)) {
                var path = configController.fechamentoContador(mes)
                if (path) {
                    page.notificarSucesso("ZIP gerado: " + path)
                }
            } else {
                erroMsg.text = "Mês inválido. Use AAAA-MM"
                erroMsg.visible = true
            }
        }

        ColumnLayout {
            QQC2.Label {
                text: "Gera ZIP com XMLs de venda, cancelamento e resumo CSV:"
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
                font: Kirigami.Theme.smallFont
            }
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
            page.notificarSucesso(msg)
            notasModel.refresh()
        }
    }
}
