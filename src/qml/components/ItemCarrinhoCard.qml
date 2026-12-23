import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    property int itemId: -1
    property int row: -1
    property string nome: ""
    property real qtd: 1.0
    property string unidade: "UN"
    property string precoUnitTexto: ""
    property string subtotalTexto: ""
    property string observacao: ""
    property var adicionais: []
    property bool enviadoCozinha: false
    property int descontoCentavos: 0
    property string descontoTexto: ""
    property bool envioSelecionado: false

    signal envioSelecaoMudou(bool selecionado)
    signal moverSolicitado(int row)
    signal removerSolicitado(int row)
    signal quantidadeSolicitada(int row, real novaQtd)
    signal editarSolicitado(int row)
    signal quantidadePersonalizadaSolicitada(int row)

    radius: Kirigami.Units.smallRadius
    color: Kirigami.Theme.backgroundColor
    border.width: 1
    border.color: Kirigami.Theme.disabledTextColor

    // Rectangle não tem tamanho implícito a partir dos filhos: sem esta
    // amarração, o delegate da ListView nasce colapsado e as linhas se
    // sobrepõem (armadilha de binding layout↔card da skill de QML).
    implicitWidth: cardLayout.implicitWidth + Kirigami.Units.smallSpacing * 2
    implicitHeight: cardLayout.implicitHeight + Kirigami.Units.smallSpacing * 2

    ColumnLayout {
        id: cardLayout
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing
        spacing: Kirigami.Units.smallSpacing

        // Linha principal: nome + preço
        RowLayout {
            Layout.fillWidth: true
            QQC2.Label {
                text: root.nome
                font.bold: true
                Layout.fillWidth: true
                elide: Text.ElideRight
            }
            QQC2.Label {
                text: root.subtotalTexto
                font.bold: true
                color: Kirigami.Theme.highlightColor
            }
        }

        // Linha de controles
        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing

            // Seleção para envio parcial (K-3): marcado = vai neste envio
            QQC2.CheckBox {
                visible: !root.enviadoCozinha
                checked: root.envioSelecionado
                Accessible.name: qsTr("Enviar este item")
                // onClicked: toggled dispararia na mudanca programatica do
                // binding (ex.: selecao limpa ao trocar de comanda).
                onClicked: root.envioSelecaoMudou(checked)
            }

            // Status na cozinha (texto curto, sem banner)
            RowLayout {
                visible: root.enviadoCozinha
                spacing: Kirigami.Units.smallSpacing
                Kirigami.Icon {
                    source: "checkmark"
                    color: Kirigami.Theme.positiveTextColor
                    Layout.preferredWidth: Kirigami.Units.iconSizes.small
                    Layout.preferredHeight: Kirigami.Units.iconSizes.small
                }
                QQC2.Label {
                    text: qsTr("Cozinha")
                    color: Kirigami.Theme.positiveTextColor
                    font: Kirigami.Theme.smallFont
                }
            }
            QQC2.Label {
                visible: !root.enviadoCozinha
                text: qsTr("Pendente")
                color: Kirigami.Theme.neutralTextColor
                font: Kirigami.Theme.smallFont
            }

            Item { Layout.fillWidth: true }

            // Controles de quantidade (icon-only: ícone + text p/ acessibilidade)
            QQC2.ToolButton {
                text: qsTr("Diminuir quantidade")
                display: QQC2.AbstractButton.IconOnly
                icon.name: "list-remove"
                QQC2.ToolTip.text: qsTr("Diminuir quantidade")
                Accessible.name: qsTr("Diminuir quantidade")
                // Por peso (KG) o passo de 1 não faz sentido: abre o diálogo de quantidade.
                // Em UN não desce abaixo de 1; remover a linha é pela lixeira.
                onClicked: {
                    if (root.unidade === "UN") root.quantidadeSolicitada(root.row, root.qtd - 1)
                    else root.quantidadePersonalizadaSolicitada(root.row)
                }
                enabled: !root.enviadoCozinha && (root.unidade !== "UN" || root.qtd > 1)
            }
            QQC2.Label {
                text: root.qtd + (root.unidade !== "UN" ? " " + root.unidade : "")
                font.bold: true
                Layout.preferredWidth: Kirigami.Units.gridUnit * 2
                horizontalAlignment: Text.AlignHCenter
                MouseArea {
                    anchors.fill: parent
                    // Item já enviado à cozinha não muda de quantidade: a cozinha teria a antiga.
                    enabled: !root.enviadoCozinha
                    onClicked: root.quantidadePersonalizadaSolicitada(root.row)
                }
            }
            QQC2.ToolButton {
                text: qsTr("Aumentar quantidade")
                display: QQC2.AbstractButton.IconOnly
                icon.name: "list-add"
                QQC2.ToolTip.text: qsTr("Aumentar quantidade")
                Accessible.name: qsTr("Aumentar quantidade")
                onClicked: {
                    if (root.unidade === "UN") root.quantidadeSolicitada(root.row, root.qtd + 1)
                    else root.quantidadePersonalizadaSolicitada(root.row)
                }
                enabled: !root.enviadoCozinha
            }

            // Botões de ação
            QQC2.ToolButton {
                visible: root.itemId > 0
                icon.name: "go-jump"
                text: qsTr("Mover item");
                display: QQC2.AbstractButton.IconOnly
                onClicked: root.moverSolicitado(root.row)
                QQC2.ToolTip.text: qsTr("Mover para outra mesa/comanda")
                Accessible.name: qsTr("Mover item para outra mesa ou comanda")
            }
            QQC2.ToolButton {
                icon.name: "edit"
                text: qsTr("Editar item");
                display: QQC2.AbstractButton.IconOnly
                onClicked: root.editarSolicitado(root.row)
                QQC2.ToolTip.text: "Editar item"
                Accessible.name: qsTr("Editar item do carrinho")
            }
            QQC2.ToolButton {
                icon.name: "edit-delete"
                text: qsTr("Cancelar item");
                display: QQC2.AbstractButton.IconOnly
                onClicked: root.removerSolicitado(root.row)
                QQC2.ToolTip.text: "Cancelar item"
                Accessible.name: qsTr("Cancelar item do carrinho")
            }
        }

        // Observação e adicionais
        QQC2.Label {
            visible: root.observacao.length > 0
            text: "Obs: " + root.observacao
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.disabledTextColor
            Layout.fillWidth: true
            wrapMode: Text.WordWrap
        }

        RowLayout {
            visible: root.adicionais.length > 0
            Layout.fillWidth: true
            Repeater {
                model: root.adicionais
                delegate: QQC2.Label {
                    text: "+ " + modelData.nome
                    font: Kirigami.Theme.smallFont
                    color: Kirigami.Theme.disabledTextColor
                }
            }
        }

        // Desconto do item
        QQC2.Label {
            visible: root.descontoCentavos > 0
            text: "Desc: " + root.descontoTexto
            font: Kirigami.Theme.smallFont
            color: Kirigami.Theme.negativeTextColor
            Layout.fillWidth: true
        }
    }
}
