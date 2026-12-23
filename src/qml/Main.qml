import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import KPdv

Kirigami.ApplicationWindow {
    id: root

    title: qsTr("kPDV")
    width: Kirigami.Units.gridUnit * 61
    height: Kirigami.Units.gridUnit * 40

    function irPara(pagina) {
        root.pageStack.clear()
        root.pageStack.push(Qt.resolvedUrl(pagina))
    }

    globalDrawer: Kirigami.GlobalDrawer {
        title: qsTr("kPDV")
        isMenu: false
        actions: [
            Kirigami.Action { text: qsTr("Mesas"); icon.name: "view-list-icons"; onTriggered: root.irPara("MesasPage.qml") },
            Kirigami.Action { text: qsTr("Cozinha (KDS)"); icon.name: "document-print"; onTriggered: root.irPara("KdsPage.qml") },
            Kirigami.Action { text: qsTr("Venda"); icon.name: "shoppingcart"; onTriggered: root.irPara("VendaPage.qml") },
            Kirigami.Action { text: qsTr("Estoque"); icon.name: "view-list-details"; onTriggered: root.irPara("EstoquePage.qml") },
            Kirigami.Action { text: qsTr("Fechamento"); icon.name: "payment-wallet"; onTriggered: root.irPara("FechamentoPage.qml") },
            Kirigami.Action { text: qsTr("Caixa"); icon.name: "office-chart-bar"; onTriggered: root.irPara("CaixaPage.qml") },
            Kirigami.Action { text: qsTr("Notas fiscais"); icon.name: "document-edit-sign"; onTriggered: root.irPara("NotasPage.qml") },
            Kirigami.Action { separator: true },
            Kirigami.Action { text: qsTr("Cadastros"); icon.name: "view-list-textfiles"; onTriggered: root.irPara("CadastrosPage.qml") },
            Kirigami.Action { text: qsTr("Usuários"); icon.name: "contact-new"; onTriggered: root.irPara("UsuariosPage.qml") },
            Kirigami.Action { text: qsTr("Permissões"); icon.name: "system-lock-screen"; onTriggered: root.irPara("PermissoesPage.qml") },
            Kirigami.Action { text: qsTr("Auditoria"); icon.name: "document-page-preview"; onTriggered: root.irPara("AuditoriaPage.qml") },
            Kirigami.Action { text: qsTr("Relatórios"); icon.name: "office-chart-bar"; onTriggered: root.irPara("RelatoriosPage.qml") },
            Kirigami.Action { text: qsTr("Diagnóstico"); icon.name: "help-about"; onTriggered: root.irPara("DiagnosticoPage.qml") },
            Kirigami.Action { separator: true },
            Kirigami.Action { text: qsTr("Configurações"); icon.name: "configure"; onTriggered: root.irPara("ConfigPage.qml") },
            Kirigami.Action { separator: true },
            Kirigami.Action {
                text: qsTr("Bloquear tela")
                icon.name: "system-lock-screen"
                onTriggered: screenLock.bloquearAgora()
            },
            Kirigami.Action {
                text: qsTr("Sair")
                icon.name: "system-log-out"
                onTriggered: {
                    authController.logout()
                    screenLock.bloquearAgora()
                }
            }
        ]
    }

    pageStack.initialPage: Qt.resolvedUrl("MesasPage.qml")

    // Atalhos globais (plano 11)
    // Atalhos globais. Cada tecla tem UM dono: a página ativa responde pelas
    // funções acaoF4/acaoF8/acaoF9/acaoEsc; sem elas, vale o padrão daqui (F2 é sempre global).
    // (Dois Shortcut com a mesma sequência se anulam no Qt e a tecla não faz nada.)
    // F2 = nova venda balcão em qualquer tela. O backend recusa quando o pedido
    // atual já tem itens, então o pedido aberto não é abandonado por atalho.
    function acionarPagina(nome, padrao) {
        var p = root.pageStack.currentItem
        if (p && typeof p[nome] === "function") p[nome]()
        else padrao()
    }
    Shortcut { sequence: "F2"; context: Qt.ApplicationShortcut; onActivated: if (pdvController.novaVendaBalcao()) root.irPara("VendaPage.qml") }
    Shortcut { sequence: "F4"; context: Qt.ApplicationShortcut; onActivated: root.acionarPagina("acaoF4", function() { root.irPara("VendaPage.qml") }) }
    Shortcut { sequence: "F8"; context: Qt.ApplicationShortcut; onActivated: root.acionarPagina("acaoF8", function() { root.irPara("FechamentoPage.qml") }) }
    Shortcut { sequence: "F9"; context: Qt.ApplicationShortcut; onActivated: root.acionarPagina("acaoF9", function() {}) }
    Shortcut { sequence: "Esc"; context: Qt.ApplicationShortcut; onActivated: root.acionarPagina("acaoEsc", function() { if (root.pageStack.depth > 1) root.pageStack.pop() }) }

    // Barra de status no rodapé (plano 11)
    footer: Rectangle {
        color: Kirigami.Theme.backgroundColor
        implicitHeight: Kirigami.Units.gridUnit * 2

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: Kirigami.Units.smallSpacing
            anchors.rightMargin: Kirigami.Units.smallSpacing
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: caixaController.turnoAberto ? "object-unlock" : "object-locked"
                width: Kirigami.Units.iconSizes.small
                height: Kirigami.Units.iconSizes.small
            }

            QQC2.Label {
                text: caixaController.turnoAberto ? "Caixa aberto" : "Caixa fechado"
                color: caixaController.turnoAberto ? Kirigami.Theme.positiveTextColor : Kirigami.Theme.negativeTextColor
            }

            Item { Layout.fillWidth: true }

            // Contador de impressão pendente (fase 2, passo 4)
            Kirigami.Icon {
                source: pdvController.impressaoPendentes > 0 ? "document-print" : "document-print"
                width: Kirigami.Units.iconSizes.small
                height: Kirigami.Units.iconSizes.small
                visible: pdvController.impressaoPendentes > 0
                opacity: pdvController.impressaoPendentes > 0 ? 1.0 : 0.3
            }

            QQC2.Label {
                text: pdvController.impressaoPendentes > 0 
                    ? "Impressão: " + pdvController.impressaoPendentes + " pendente(s)" 
                    : ""
                color: pdvController.impressaoPendentes > 0 
                    ? Kirigami.Theme.warningTextColor 
                    : Kirigami.Theme.disabledTextColor
                visible: pdvController.impressaoPendentes > 0
            }

            QQC2.Label {
                text: qsTr("SEFAZ: verificar")
                color: Kirigami.Theme.disabledTextColor
            }
        }
    }

    // Atividade do mouse/toque/roda adia o bloqueio por inatividade.
    // propagateComposedEvents + accepted = false: os controles continuam
    // recebendo os eventos normalmente.
    MouseArea {
        anchors.fill: parent
        z: 999
        acceptedButtons: Qt.AllButtons
        hoverEnabled: true
        propagateComposedEvents: true
        onPressed: (mouse) => { screenLock.registrarAtividade(); mouse.accepted = false }
        onPositionChanged: (mouse) => { screenLock.registrarAtividade(); mouse.accepted = false }
        onWheel: (wheel) => { screenLock.registrarAtividade(); wheel.accepted = false }
    }

    // Overlay de tela bloqueada por inatividade
    Rectangle {
        anchors.fill: parent
        color: Kirigami.Theme.backgroundColor
        visible: screenLock.bloqueada
        z: 1000

        ColumnLayout {
            anchors.centerIn: parent
            width: Kirigami.Units.gridUnit * 16
            spacing: Kirigami.Units.largeSpacing

            Kirigami.Icon {
                source: "system-lock-screen"
                width: Kirigami.Units.gridUnit * 4
                height: Kirigami.Units.gridUnit * 4
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Label {
                text: qsTr("Tela bloqueada por inatividade")
                font.bold: true
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Label {
                text: qsTr("Entre novamente para desbloquear")
                color: Kirigami.Theme.disabledTextColor
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.TextField {
                id: unlockLogin
                placeholderText: qsTr("Usuário")
                Layout.fillWidth: true
            }

            Kirigami.PasswordField {
                id: unlockSenha
                placeholderText: qsTr("Senha")
                Layout.fillWidth: true
                onAccepted: unlockBtn.clicked()
            }

            QQC2.Label {
                id: unlockErro
                visible: text.length > 0
                color: Kirigami.Theme.negativeTextColor
                Layout.alignment: Qt.AlignHCenter
            }

            QQC2.Button {
                id: unlockBtn
                text: qsTr("Desbloquear")
                icon.name: "system-lock-screen"
                Layout.fillWidth: true
                onClicked: {
                    unlockErro.text = ""
                    authController.login(unlockLogin.text, unlockSenha.text)
                }
            }

            // Desbloqueia somente após autenticação bem-sucedida.
            Connections {
                target: authController
                function onSucesso(msg) { screenLock.desbloquear() }
                function onErro(msg) { unlockErro.text = msg }
            }
        }
    }

    // Diálogo de erro global (S-5): diagnóstico copiável para o suporte.
    Kirigami.Dialog {
        id: erroDialog
        title: qsTr("Erro inesperado")
        modal: true
        standardButtons: Kirigami.Dialog.Ok
        preferredWidth: Kirigami.Units.gridUnit * 36
        preferredHeight: Kirigami.Units.gridUnit * 26

        ColumnLayout {
            anchors.fill: parent
            spacing: Kirigami.Units.smallSpacing

            QQC2.Label {
                text: qsTr("O aplicativo encontrou um erro. Copie o diagnóstico abaixo e envie ao suporte:")
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }

            QQC2.ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                QQC2.TextArea {
                    id: erroTexto
                    readOnly: true
                    font.family: "monospace"
                    wrapMode: TextEdit.NoWrap
                }
            }

            QQC2.Button {
                text: qsTr("Copiar diagnóstico")
                icon.name: "edit-copy"
                Layout.alignment: Qt.AlignRight
                onClicked: erroGlobalController.copiarDiagnostico(erroTexto.text)
            }
        }

        Connections {
            target: erroGlobalController
            function onErroCritico(diagnostico) {
                erroTexto.text = diagnostico
                erroDialog.open()
            }
        }
    }
}
