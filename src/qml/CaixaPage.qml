import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    title: "Caixa"

    Kirigami.PlaceholderMessage {
        anchors.centerIn: parent
        width: parent.width - Kirigami.Units.gridUnit * 4
        text: "Turno de caixa — em construção"
        explanation: "Ver docs/plans/11-telas-qml.md"
    }
}
