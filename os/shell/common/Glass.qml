// The theme's material for any surface: the (pre-blurred) wallpaper seen through it, a
// tint, light from above, a two-tone rim and a soft deep shadow. sx/sy = this item's
// position on the screen (so the frost lines up with the real wallpaper behind it).
import QtQuick
import QtQuick.Effects
import Quickshell.Widgets
import ".."

Item {
    id: g
    property real radius: 24
    property real sx: 0
    property real sy: 0
    property real screenW: 1536
    property real screenH: 864
    property real tint: Theme.dark ? 0.46 : 0.72
    property color tintColor: Theme.dark ? Theme.bg : Theme.surface
    property color glow: "transparent"       // a wash of colour from below (MARTIN live)
    property real glowAmount: 0
    property bool shadow: true
    property real shadowStrength: 1

    RectangularShadow {
        visible: g.shadow
        anchors.fill: parent
        anchors.topMargin: 4
        radius: g.radius
        blur: 40; spread: -8; offset.y: 14
        color: Qt.rgba(0, 0, 0, (Theme.dark ? 0.55 : 0.18) * g.shadowStrength)
    }
    ClippingRectangle {
        anchors.fill: parent
        radius: g.radius
        color: "transparent"
        Image {
            source: Theme.frost
            width: g.screenW + 80; height: g.screenH + 20      // same geometry as Wallpaper.qml
            x: -g.sx; y: -g.sy - 10
            fillMode: Image.PreserveAspectCrop
            cache: true
        }
        Rectangle { anchors.fill: parent; color: Theme.a(g.tintColor, g.tint) }
        Rectangle {
            anchors.left: parent.left; anchors.right: parent.right
            height: Math.min(parent.height * 0.6, 160)
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, Theme.dark ? 0.09 : 0.35) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
        Rectangle {
            anchors.fill: parent
            opacity: g.glowAmount
            gradient: Gradient {
                GradientStop { position: 0.35; color: "transparent" }
                GradientStop { position: 1; color: Theme.a(g.glow, 0.32) }
            }
        }
    }
    Rectangle {
        anchors.fill: parent
        radius: g.radius
        color: "transparent"
        border.width: 1
        border.color: g.glowAmount > 0.05 ? Theme.a(g.glow, 0.25 + 0.4 * g.glowAmount)
                    : Theme.dark ? Qt.rgba(1, 1, 1, 0.10) : Theme.a(Theme.ink, 0.08)
    }
    Rectangle {      // specular top edge
        x: g.radius * 0.8; width: parent.width - g.radius * 1.6; height: 1; y: 0.5
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
            GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, Theme.dark ? 0.40 : 0.95) }
            GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
        }
    }
}
