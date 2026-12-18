import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    title: "Mesas"

    Kirigami.PlaceholderMessage {
        anchors.centerIn: parent
        width: parent.width - Kirigami.Units.gridUnit * 4
        text: "Mapa de mesas — em construção"
        explanation: "Ver docs/plans/11-telas-qml.md"
    }
}
