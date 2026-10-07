// A quiet material edge: soft contact shadow, a lit rim, and an inset keyline.
// Decorations never receive input. Sharp realms keep sharp geometry.
import QtQuick
import QtQuick.Effects
import Quickshell.Widgets
import ".."

Item {
    id: material
    property real radius: Theme.upper ? 2 : 24
    property bool raised: true
    RectangularShadow {
        anchors.fill: parent; visible: material.raised
        radius: material.radius; blur: 46; spread: -10; offset.y: 16
        color: Theme.a(Theme.shadow,Theme.dark ? 0.42 : 0.14)
    }
    Rectangle {
        anchors.fill: parent; anchors.margins: 1; radius: Math.max(0,material.radius-1)
        color: "transparent"; border.width: 1
        border.color: Theme.a(Theme.ink,Theme.dark ? 0.045 : 0.025)
    }
    Rectangle {
        x: material.radius; y: 1; width: Math.max(0,parent.width-material.radius*2); height: 1
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 0.5; color: Theme.a(Theme.ink,Theme.dark ? 0.16 : 0.10) }
            GradientStop { position: 1; color: "transparent" }
        }
    }
}
