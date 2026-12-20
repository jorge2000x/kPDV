import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Dialogs
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

FormCard.FormCardPage {
    id: page
    title: "Configurações"

    function notificarSucesso(msg) {
        applicationWindow().showPassiveNotification(msg, "short")
    }

    // Depois de salvar, os campos mostram o que ficou gravado (os bindings se desfazem ao digitar)
    Connections {
        target: configController
        function onConfigAlterada() {
            var c = configController.config
            razaoField.text = c.razao_social || ""
            fantasiaField.text = c.nome_fantasia || ""
            cnpjField.text = c.cnpj || ""
            ieField.text = c.inscricao_estadual || ""
            municipioField.text = c.codigo_municipio_ibge || ""
            ufField.text = c.uf || ""
            cepField.text = c.cep || ""
            logradouroField.text = c.logradouro || ""
            numeroField.text = c.numero || ""
            bairroField.text = c.bairro || ""
            cscIdField.text = c.csc_id || ""
        }
    }

    // ─── Header: erros + banner de expiração do certificado (F-2) ───
    header: ColumnLayout {
        Kirigami.InlineMessage {
            id: erroMsg
            visible: false
            type: Kirigami.MessageType.Error
            Layout.fillWidth: true
            showCloseButton: true
        }
        Kirigami.InlineMessage {
            visible: configController.certificadoVenceEmDias >= 0
                     && configController.certificadoVenceEmDias <= 30
            type: Kirigami.MessageType.Warning
            text: "Certificado A1 vence em " + configController.certificadoVenceEmDias + " dia(s) — renove antes de perder a emissão!"
            Layout.fillWidth: true
        }
    }

    // Emitente
    FormCard.FormHeader { title: "Emitente" }

    FormCard.FormCard {
        FormCard.FormTextFieldDelegate {
            id: razaoField
            label: "Razão social"
            text: configController.config.razao_social
        }
        FormCard.FormTextFieldDelegate {
            id: fantasiaField
            label: "Nome fantasia"
            text: configController.config.nome_fantasia
        }
        FormCard.FormTextFieldDelegate {
            id: cnpjField
            label: "CNPJ"
            text: configController.config.cnpj
        }
        FormCard.FormTextFieldDelegate {
            id: ieField
            label: "Inscrição estadual"
            text: configController.config.inscricao_estadual
        }
        FormCard.FormComboBoxDelegate {
            id: crtCombo
            text: "CRT (regime tributário)"
            model: ["1 - Simples Nacional", "2 - Simples exc. de recolhimento", "3 - Regime normal"]
            currentIndex: configController.config.crt - 1
        }
        FormCard.FormTextFieldDelegate {
            id: municipioField
            label: "Código município IBGE"
            text: configController.config.codigo_municipio_ibge
        }
        FormCard.FormTextFieldDelegate {
            id: ufField
            label: "UF"
            text: configController.config.uf || ""
        }
        FormCard.FormTextFieldDelegate {
            id: cepField
            label: "CEP (8 dígitos)"
            text: configController.config.cep || ""
            inputMethodHints: Qt.ImhDigitsOnly
        }
        FormCard.FormTextFieldDelegate {
            id: logradouroField
            label: "Logradouro"
            text: configController.config.logradouro || ""
        }
        FormCard.FormTextFieldDelegate {
            id: numeroField
            label: "Número"
            text: configController.config.numero || ""
        }
        FormCard.FormTextFieldDelegate {
            id: bairroField
            label: "Bairro"
            text: configController.config.bairro || ""
        }
        FormCard.FormComboBoxDelegate {
            id: ambienteCombo
            text: "Ambiente"
            model: ["Homologação", "Produção"]
            currentIndex: configController.ambiente === 1 ? 1 : 0
        }

        QQC2.Button {
            Layout.fillWidth: true
            text: "Salvar emitente"
            icon.name: "document-save"
            onClicked: {
                configController.salvarEmitente(
                    razaoField.text, fantasiaField.text, cnpjField.text, ieField.text,
                    crtCombo.currentIndex + 1, ufField.text, municipioField.text,
                    logradouroField.text, numeroField.text, bairroField.text, cepField.text,
                    ambienteCombo.currentIndex === 1 ? 1 : 2, parseInt(serieField.text) || 1
                )
            }
        }
    }

    // NFC-e
    FormCard.FormHeader { title: "NFC-e" }

    FormCard.FormCard {
        FormCard.FormTextFieldDelegate {
            id: serieField
            label: "Série"
            text: configController.serieNfce
            inputMethodHints: Qt.ImhDigitsOnly
        }
        FormCard.FormTextDelegate {
            text: "Próximo número"
            description: configController.proximoNumeroNfce
        }
        FormCard.FormTextFieldDelegate {
            id: cscIdField
            label: "CSC ID"
            text: configController.config.csc_id
        }
        FormCard.FormTextFieldDelegate {
            id: cscTokenField
            label: "CSC Token"
            text: ""
            placeholderText: "Vazio mantém o token atual"
            echoMode: TextInput.Password
        }

        QQC2.Button {
            Layout.fillWidth: true
            text: "Salvar CSC"
            icon.name: "document-save"
            onClicked: configController.salvarCsc(cscIdField.text, cscTokenField.text)
        }

        // CSC por ambiente (F-059): pares próprios de homologação/produção
        FormCard.FormTextFieldDelegate {
            id: cscHomolIdField
            label: "CSC ID (homologação)"
        }
        FormCard.FormTextFieldDelegate {
            id: cscHomolTokenField
            label: "CSC Token (homologação)"
            echoMode: TextInput.Password
        }
        QQC2.Button {
            Layout.fillWidth: true
            text: "Salvar CSC homologação"
            icon.name: "document-save"
            onClicked: configController.salvarCscAmbiente(2, cscHomolIdField.text, cscHomolTokenField.text)
        }
        FormCard.FormTextFieldDelegate {
            id: cscProdIdField
            label: "CSC ID (produção)"
        }
        FormCard.FormTextFieldDelegate {
            id: cscProdTokenField
            label: "CSC Token (produção)"
            echoMode: TextInput.Password
        }
        QQC2.Button {
            Layout.fillWidth: true
            text: "Salvar CSC produção"
            icon.name: "document-save"
            onClicked: configController.salvarCscAmbiente(1, cscProdIdField.text, cscProdTokenField.text)
        }
    }

    // Certificado digital A1 (F-2)
    FormCard.FormHeader { title: "Certificado A1" }

    FormCard.FormCard {
        FormCard.FormTextFieldDelegate {
            id: certPathField
            label: "Arquivo .pfx"
            placeholderText: "Selecione o certificado"
        }
        FormCard.FormTextFieldDelegate {
            id: certSenhaField
            label: "Senha do certificado"
            echoMode: TextInput.Password
        }
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Selecionar…"
                icon.name: "document-open"
                onClicked: certDialog.open()
            }
            QQC2.Button {
                text: "Importar certificado"
                icon.name: "document-save"
                Layout.fillWidth: true
                enabled: certPathField.text.length > 0
                onClicked: configController.importarCertificado(certPathField.text, certSenhaField.text)
            }
        }
    }

    FileDialog {
        id: certDialog
        title: "Selecionar certificado A1"
        fileMode: FileDialog.OpenFile
        nameFilters: ["Certificado (*.pfx)"]
        onAccepted: certPathField.text = String(selectedFile).replace(/^file:\/\//, "")
    }

    // Impressoras
    FormCard.FormHeader { title: "Impressoras" }

    FormCard.FormCard {
        FormCard.FormComboBoxDelegate {
            id: caixaTipoCombo
            text: "Impressora do caixa"
            model: ["TCP (rede)", "USB", "Serial"]
            currentIndex: configController.config.impressora_caixa_tipo === "tcp" ? 0 :
                configController.config.impressora_caixa_tipo === "usb" ? 1 : 2
        }
        FormCard.FormTextFieldDelegate {
            id: caixaDestinoField
            label: "Destino (ex: 192.168.1.50:9100 ou /dev/usb/lp0)"
            text: configController.config.impressora_caixa_destino
        }
        FormCard.FormComboBoxDelegate {
            id: cozinhaTipoCombo
            text: "Impressora da cozinha"
            model: ["TCP (rede)", "USB", "Serial"]
            currentIndex: configController.config.impressora_cozinha_tipo === "tcp" ? 0 :
                configController.config.impressora_cozinha_tipo === "usb" ? 1 : 2
        }
        FormCard.FormTextFieldDelegate {
            id: cozinhaDestinoField
            label: "Destino"
            text: configController.config.impressora_cozinha_destino
        }
        FormCard.FormComboBoxDelegate {
            id: barTipoCombo
            text: "Impressora do bar (fallback: cozinha)"
            model: ["TCP (rede)", "USB", "Serial"]
            currentIndex: configController.config.impressora_bar_tipo === "usb" ? 1 :
                configController.config.impressora_bar_tipo === "serial" ? 2 : 0
        }
        FormCard.FormTextFieldDelegate {
            id: barDestinoField
            label: "Destino do bar"
            text: configController.config.impressora_bar_destino
        }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Salvar"
                icon.name: "document-save"
                Layout.fillWidth: true
                onClicked: {
                    var tipos = ["tcp", "usb", "serial"]
                    configController.salvarImpressoras(
                        tipos[caixaTipoCombo.currentIndex], caixaDestinoField.text,
                        tipos[cozinhaTipoCombo.currentIndex], cozinhaDestinoField.text,
                        tipos[barTipoCombo.currentIndex], barDestinoField.text
                    )
                }
            }
            QQC2.Button {
                text: "Testar caixa"
                icon.name: "document-print"
                Layout.fillWidth: true
                onClicked: configController.testarImpressoraSetor("caixa")
            }
            QQC2.Button {
                text: "Testar cozinha"
                icon.name: "document-print"
                Layout.fillWidth: true
                onClicked: configController.testarImpressoraSetor("cozinha")
            }
            QQC2.Button {
                text: "Testar bar"
                icon.name: "document-print"
                Layout.fillWidth: true
                onClicked: configController.testarImpressoraSetor("bar")
            }
        }
    }

    // Terminal (flags por terminal, persistidas no banco — M1/C-3)
    FormCard.FormHeader { title: "Terminal" }

    FormCard.FormCard {
        FormCard.FormSwitchDelegate {
            id: taxaPadraoSwitch
            text: "Mostrar taxa de serviço padrão (10%) na venda"
            checked: configController.obterParametro("terminal_mostrar_taxa_padrao", "1") === "1"
            onToggled: configController.salvarParametro(
                "terminal_mostrar_taxa_padrao", checked ? "1" : "0")
        }
        FormCard.FormTextFieldDelegate {
            id: fusoField
            label: "Fuso horário (IANA)"
            text: configController.obterParametro("terminal_fuso_horario", "America/Sao_Paulo")
        }
        FormCard.FormComboBoxDelegate {
            id: trocoRedondoCombo
            text: "Troco redondo (arredondar para cima)"
            model: ["Desligado", "R$ 0,05", "R$ 0,10"]
            currentIndex: {
                var v = configController.obterParametro("troco_redondo_centavos", "0")
                return v === "5" ? 1 : (v === "10" ? 2 : 0)
            }
            onCurrentIndexChanged: configController.salvarParametro(
                "troco_redondo_centavos", ["0", "5", "10"][currentIndex])
        }
        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Salvar fuso"
                icon.name: "document-save"
                Layout.fillWidth: true
                onClicked: configController.salvarParametro("terminal_fuso_horario", fusoField.text)
            }
        }
    }

    // Teste de conectividade
    FormCard.FormHeader { title: "Conectividade" }

    FormCard.FormCard {
        QQC2.Button {
            Layout.fillWidth: true
            text: "Testar SEFAZ"
            icon.name: "network-connect"
            onClicked: configController.testarSefaz()
        }
    }

    // Reforma Tributária
    FormCard.FormHeader { title: "Reforma Tributária" }

    FormCard.FormCard {
        FormCard.FormSwitchDelegate {
            id: ibsCbsSwitch
            text: "IBS/CBS obrigatório"
            checked: configController.obterParametro("ibs_cbs_obrigatorio", "0") === "1"
            onToggled: {
                configController.salvarParametro("ibs_cbs_obrigatorio", checked ? "1" : "0")
            }
        }
        FormCard.FormTextDelegate {
            text: "Ative apenas quando o contador confirmar a vigência para o seu regime."
        }
    }

    // Backup e Restauração
    FormCard.FormHeader { title: "Backup e Restauração" }

    FormCard.FormCard {
        property var backups: []

        Component.onCompleted: backups = configController.listarBackups()

        FormCard.FormComboBoxDelegate {
            id: backupCombo
            text: "Backup disponível"
            model: parent.backups
            textRole: "nome"
        }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Button {
                text: "Restaurar backup"
                icon.name: "document-revert"
                Layout.fillWidth: true
                onClicked: {
                    if (backupCombo.currentIndex >= 0 && backupCombo.model[backupCombo.currentIndex]) {
                        restoreDialog.caminho = backupCombo.model[backupCombo.currentIndex].caminho
                        restoreDialog.open()
                    }
                }
            }
            QQC2.Button {
                text: "Atualizar lista"
                icon.name: "view-refresh"
                Layout.fillWidth: true
                onClicked: parent.backups = configController.listarBackups()
            }
        }
    }

    // Diálogo de confirmação de restauration
    Kirigami.Dialog {
        id: restoreDialog
        title: "Confirmar restauração"
        property string caminho: ""
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        preferredWidth: Kirigami.Units.gridUnit * 18

        // OK só habilita com a palavra exata; antes, a palavra errada fechava o
        // diálogo e a mensagem de erro ficava escondida atrás dele.
        onOpened: confirmField.text = ""
        Component.onCompleted: standardButton(Kirigami.Dialog.Ok).enabled = Qt.binding(function() { return confirmField.text === "RESTAURAR" })

        onAccepted: configController.restaurarBackup(caminho, confirmField.text)

        ColumnLayout {
            QQC2.Label {
                text: "Atenção: isso substituirá o banco de dados atual!"
                color: Kirigami.Theme.negativeTextColor
                font.bold: true
                wrapMode: Text.WordWrap
            }
            QQC2.Label { text: "Digite 'RESTAURAR' para confirmar:" }
            QQC2.TextField {
                id: confirmField
                placeholderText: "RESTAURAR"
                Layout.fillWidth: true
            }
        }
    }
}
