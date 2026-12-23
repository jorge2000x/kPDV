import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Teclado numérico de PIN reutilizável (login rápido e modo override de
// supervisor — reaproveitado pelo M2 e pelo app do garçom). Emite
// pinEntered(pin) ao confirmar (mínimo de 4 dígitos).
Item {
    id: root

    property string pin: ""
    property int maxDigitos: 6
    readonly property int minDigitos: 4

    signal pinEntered(string pin)

    function limpar() { pin = "" }
    function pressionar(digito) {
        if (pin.length < maxDigitos) pin += digito
    }
    function apagar() { pin = pin.slice(0, -1) }

    implicitWidth: Kirigami.Units.gridUnit * 12
    implicitHeight: Kirigami.Units.gridUnit * 14

    ColumnLayout {
        anchors.fill: parent
        spacing: Kirigami.Units.smallSpacing

        // Pontinhos do PIN digitado
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Kirigami.Units.smallSpacing
            Repeater {
                model: root.maxDigitos
                QQC2.Label {
                    text: root.pin.length > index ? "●" : "○"
                    font.pixelSize: Kirigami.Theme.defaultFont.pixelSize * 1.4
                    color: root.pin.length > index
                        ? Kirigami.Theme.highlightColor
                        : Kirigami.Theme.disabledTextColor
                }
            }
        }

        Repeater {
            model: [["1", "2", "3"], ["4", "5", "6"], ["7", "8", "9"]]
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing
                Repeater {
                    model: modelData
                    QQC2.Button {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Kirigami.Units.gridUnit * 2.2
                        text: modelData
                        font.pixelSize: Kirigami.Theme.defaultFont.pixelSize * 1.4
                        onClicked: root.pressionar(modelData)
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: Kirigami.Units.smallSpacing
            QQC2.Button {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 2.2
                text: qsTr("C")
                onClicked: root.limpar()
            }
            QQC2.Button {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 2.2
                text: qsTr("0")
                font.pixelSize: Kirigami.Theme.defaultFont.pixelSize * 1.4
                onClicked: root.pressionar("0")
            }
            QQC2.Button {
                Layout.fillWidth: true
                Layout.preferredHeight: Kirigami.Units.gridUnit * 2.2
                icon.name: "edit-clear-history"
                Accessible.name: qsTr("Apagar dígito")
                onClicked: root.apagar()
            }
        }

        QQC2.Button {
            objectName: "btnConfirmarPin"
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 2.4
            highlighted: true
            enabled: root.pin.length >= root.minDigitos
            text: qsTr("Confirmar PIN")
            icon.name: "object-ok"
            onClicked: {
                var pinDigitado = root.pin
                root.limpar()
                root.pinEntered(pinDigitado)
            }
        }
    }
}
