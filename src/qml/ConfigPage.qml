import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.kirigamiaddons.formcard as FormCard
import KPdv

FormCard.FormCardPage {
    id: page
    title: "Configurações"

    Kirigami.InlineMessage {
        id: sucessoMsg
        visible: false
        type: Kirigami.MessageType.Positive
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
    }

    Kirigami.InlineMessage {
        id: erroMsg
        visible: false
        type: Kirigami.MessageType.Error
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.largeSpacing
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
            label: "CRT (regime tributário)"
            model: ["1 - Simples Nacional", "2 - Simples exc. de recolhimento", "3 - Regime normal"]
            currentIndex: configController.config.crt - 1
        }
        FormCard.FormTextFieldDelegate {
            id: municipioField
            label: "Código município IBGE"
            text: configController.config.codigo_municipio_ibge
        }
        FormCard.FormTextFieldDelegate {
            id: enderecoField
            label: "Endereço"
            text: {
                var c = configController.config
                return (c.logradouro || "") + ", " + (c.numero || "") + " - " + (c.bairro || "") + ", " + (c.cep || "")
            }
        }
        FormCard.FormComboBoxDelegate {
            id: ambienteCombo
            label: "Ambiente"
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
                    crtCombo.currentIndex + 1, "PB", municipioField.text,
                    "", "", "", "",
                    ambienteCombo.currentIndex === 1 ? 1 : 2, 1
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
            echoMode: TextInput.Password
        }

        QQC2.Button {
            Layout.fillWidth: true
            text: "Salvar CSC"
            icon.name: "document-save"
            onClicked: configController.salvarCsc(cscIdField.text, cscTokenField.text)
        }
    }

    // Impressoras
    FormCard.FormHeader { title: "Impressoras" }

    FormCard.FormCard {
        FormCard.FormComboBoxDelegate {
            id: caixaTipoCombo
            label: "Impressora do caixa"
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
            label: "Impressora da cozinha"
            model: ["TCP (rede)", "USB", "Serial"]
            currentIndex: configController.config.impressora_cozinha_tipo === "tcp" ? 0 :
                configController.config.impressora_cozinha_tipo === "usb" ? 1 : 2
        }
        FormCard.FormTextFieldDelegate {
            id: cozinhaDestinoField
            label: "Destino"
            text: configController.config.impressora_cozinha_destino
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
                        tipos[cozinhaTipoCombo.currentIndex], cozinhaDestinoField.text
                    )
                }
            }
            QQC2.Button {
                text: "Testar"
                icon.name: "document-print"
                Layout.fillWidth: true
                onClicked: configController.testarImpressora()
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
            wrapMode: Text.WordWrap
        }
    }

    // Backup e Restauração
    FormCard.FormHeader { title: "Backup e Restauração" }

    FormCard.FormCard {
        property var backups: []

        Component.onCompleted: backups = configController.listarBackups()

        FormCard.FormComboBoxDelegate {
            id: backupCombo
            label: "Backup disponível"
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
    QQC2.Dialog {
        id: restoreDialog
        title: "Confirmar restauração"
        property string caminho: ""
        standardButtons: QQC2.Dialog.Ok | QQC2.Dialog.Cancel
        width: Kirigami.Units.gridUnit * 18

        onAccepted: {
            if (confirmField.text === "RESTAURAR") {
                configController.restaurarBackup(caminho, confirmField.text)
                confirmField.text = ""
            } else {
                erroMsg.text = "Digite 'RESTAURAR' para confirmar"
                erroMsg.visible = true
            }
        }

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
