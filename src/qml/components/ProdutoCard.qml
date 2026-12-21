import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Rectangle {
    id: root

    property int produtoId: 0
    property string nome: ""
    property string precoTexto: ""
    property string codigoInterno: ""
    property string unidade: "UN"
    property real quantidadeNoCarrinho: 0  // real: itens por peso (KG) são fracionários
    property bool selecionado: false
    property string fotoPath: ""

    signal clicado(int produtoId)

    radius: Kirigami.Units.smallRadius
    color: selecionado ? Kirigami.Theme.highlightColor : Kirigami.Theme.backgroundColor
    border.width: 1
    border.color: Kirigami.Theme.disabledTextColor

    // Badge de quantidade no carrinho
    Rectangle {
        id: badge
        visible: root.quantidadeNoCarrinho > 0
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: Kirigami.Units.smallSpacing
        width: Kirigami.Units.gridUnit * 1.5
        height: Kirigami.Units.gridUnit * 1.5
        radius: width / 2
        color: Kirigami.Theme.positiveTextColor

        QQC2.Label {
            anchors.centerIn: parent
            text: root.quantidadeNoCarrinho
            color: Kirigami.Theme.positiveTextColor === Kirigami.Theme.backgroundColor
                ? Kirigami.Theme.textColor : Kirigami.Theme.backgroundColor
            font.bold: true
            font.pixelSize: Kirigami.Theme.smallFont.pixelSize
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Kirigami.Units.smallSpacing
        spacing: Kirigami.Units.smallSpacing

        Image {
            visible: root.fotoPath.length > 0
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 1.8
            source: root.fotoPath.length > 0 ? "file://" + root.fotoPath : ""
            fillMode: Image.PreserveAspectCrop
            smooth: true
        }

        QQC2.Label {
            text: root.nome
            font.bold: true
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            Layout.fillWidth: true
            elide: Text.ElideRight
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            QQC2.Label {
                text: root.precoTexto
                font.bold: true
                color: Kirigami.Theme.highlightColor
                Layout.fillWidth: true
            }
            QQC2.Label {
                text: root.unidade !== "UN" ? root.unidade : ""
                font: Kirigami.Theme.smallFont
                color: Kirigami.Theme.disabledTextColor
                visible: root.unidade !== "UN"
            }
        }
    }

    MouseArea {
        anchors.fill: parent
        // Só feedback de toque (opacidade). Mexer em color aqui quebraria o
        // binding "selecionado ? destaque : fundo" e o destaque sumiria.
        onPressed: root.opacity = 0.7
        onReleased: root.opacity = 1.0
        onClicked: root.clicado(root.produtoId)
    }

    Behavior on color {
        ColorAnimation { duration: 100 }
    }
    Behavior on opacity {
        NumberAnimation { duration: 100 }
    }
}
