import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    title: "Fechamento"

    Kirigami.PlaceholderMessage {
        anchors.centerIn: parent
        width: parent.width - Kirigami.Units.gridUnit * 4
        text: "Fechamento e emissão da NFC-e — em construção"
        explanation: "Ver docs/plans/11-telas-qml.md"
    }
}
