import QtQuick
import org.kde.kirigami as Kirigami

Kirigami.ScrollablePage {
    title: "Notas fiscais"

    Kirigami.PlaceholderMessage {
        anchors.centerIn: parent
        width: parent.width - Kirigami.Units.gridUnit * 4
        text: "Histórico de NFC-e — em construção"
        explanation: "Ver docs/plans/11-telas-qml.md"
    }
}
