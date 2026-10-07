// Monolith, live: MARTIN's words as a black subtitle bar, uppercase mono, one red dot.
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"

PanelWindow {
    id: sub
    required property var modelData
    screen: modelData
    anchors.bottom: true
    margins.bottom: 28
    implicitWidth: Math.min(screen.width - 200, 980)
    implicitHeight: 64
    exclusiveZone: 0
    color: "transparent"
    visible: Brain.live && Brain.line.length > 0
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "martin-subtitle"
    mask: Region {}
    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(parent.width, t.implicitWidth + 70)
        height: t.implicitHeight + 24
        anchors.bottom: parent.bottom
        color: "#000"
        border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.25)
        Rectangle { x: 16; anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 4; color: Theme.accent }
        Text {
            id: t
            x: 36; anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, sub.width - 70)
            text: Brain.line.toUpperCase()
            elide: Text.ElideLeft
            maximumLineCount: 2; wrapMode: Text.WordWrap
            font.family: Theme.mono; font.pixelSize: Theme.font(13); font.letterSpacing: 1.2
            color: Theme.ink
        }
    }
}
