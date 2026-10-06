// A small floating label in the theme's material (dock tooltips, hints).
import QtQuick
import QtQuick.Effects
import ".."

Item {
    id: lab
    property string text
    property bool shown: false
    width: t.implicitWidth + 22
    height: 26
    opacity: shown ? 1 : 0
    scale: shown ? 1 : 0.94
    visible: opacity > 0.01
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
    RectangularShadow {
        anchors.fill: parent
        radius: bgRect.radius
        blur: 14; offset.y: 4; spread: -2
        color: Qt.rgba(0, 0, 0, Theme.dark ? 0.45 : 0.18)
    }
    Rectangle {
        id: bgRect
        anchors.fill: parent
        radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : height / 2
        color: Theme.dark ? Theme.a(Theme.surface, 0.94) : Theme.a("#fffaf3", 0.97)
        border.width: 1
        border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.12) : Theme.a(Theme.ink, 0.10)
    }
    Text {
        id: t
        anchors.centerIn: parent
        text: Theme.label(lab.text)
        font.family: Theme.upper ? Theme.mono : Theme.ui
        font.pixelSize: Theme.upper ? 10 : 12
        font.weight: Font.Medium
        font.letterSpacing: Theme.upper ? 1.4 : 0
        color: Theme.ink
    }
}
