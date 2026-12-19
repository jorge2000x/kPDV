import QtQuick
import QtQuick.Controls as QQC2
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Rectangle {
    id: badge

    property string text: ""
    property string iconName: ""
    property string tone: "neutral"  // "positive" | "warning" | "negative" | "info" | "neutral"

    readonly property color fgColor: {
        switch (tone) {
        case "positive": return Kirigami.Theme.positiveTextColor
        case "warning":  return Kirigami.Theme.neutralTextColor
        case "negative": return Kirigami.Theme.negativeTextColor
        case "info":     return Kirigami.Theme.highlightColor
        default:         return Kirigami.Theme.disabledTextColor
        }
    }

    implicitWidth: row.implicitWidth + Kirigami.Units.largeSpacing * 1.5
    implicitHeight: row.implicitHeight + Kirigami.Units.smallSpacing
    radius: height / 2
    color: Kirigami.ColorUtils.tintWithAlpha(Kirigami.Theme.backgroundColor, fgColor, 0.16)
    border.width: 1
    border.color: Kirigami.ColorUtils.tintWithAlpha(fgColor, "transparent", 0.5)

    RowLayout {
        id: row
        anchors.centerIn: parent
        spacing: Kirigami.Units.smallSpacing

        Kirigami.Icon {
            visible: badge.iconName.length > 0
            source: badge.iconName
            color: badge.fgColor
            Layout.preferredWidth: Kirigami.Units.iconSizes.small
            Layout.preferredHeight: Kirigami.Units.iconSizes.small
        }

        QQC2.Label {
            text: badge.text
            font: Kirigami.Theme.smallFont
            color: badge.fgColor
        }
    }
}
