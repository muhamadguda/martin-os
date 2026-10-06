// MARTIN's seat: the orb (untouched) in the theme's socket. Click = command center,
// middle click = talk. While he is live a ring breathes with his voice.
import QtQuick
import ".."
import "../martin"

MouseArea {
    id: seat
    property int size: 46
    property var link
    property color tint: Theme.accent
    property bool live: false
    signal activated()
    signal talk()
    width: size; height: size
    hoverEnabled: true
    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    onClicked: m => m.button === Qt.MiddleButton ? seat.talk() : seat.activated()
    readonly property real voice: live && link ? Math.min(1, link.level * 2.4) : 0

    Rectangle {      // voice ring
        anchors.centerIn: parent
        width: seat.size + 6 + seat.voice * 10; height: width; radius: width / 2
        color: "transparent"
        border.width: 2
        border.color: Theme.a(seat.tint, 0.5)
        opacity: seat.live ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.base } }
        Behavior on width { NumberAnimation { duration: 80 } }
    }
    Rectangle {      // socket
        anchors.fill: parent
        radius: Theme.id === "monolith" ? width / 2 : Theme.id === "vanguard" ? 3 : width / 2
        color: Theme.id === "solace" ? "#1f1915" : Qt.rgba(0.02, 0.03, 0.07, 0.9)
        border.width: 1
        border.color: seat.live ? seat.tint : seat.containsMouse ? Theme.a(Theme.accent, 0.7) : Qt.rgba(1, 1, 1, 0.16)
        Behavior on border.color { ColorAnimation { duration: Theme.base } }
        Rectangle {  // glass highlight
            visible: Theme.id === "halo"
            anchors.fill: parent; anchors.margins: 2; radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.14) }
                GradientStop { position: 0.4; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
    }
    Orb {
        id: orb
        anchors.centerIn: parent
        width: seat.size * 1.16; height: width
        mode: seat.link && seat.link.online ? seat.link.state : "idle"
        level: seat.link ? seat.link.level : 0
        showHud: Theme.id === "halo" || Theme.id === "vanguard"
        sphereScale: 0.54
        scale: seat.pressed ? 0.92 : seat.containsMouse ? 1.06 : 1
        Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
        opacity: seat.link && !seat.link.docked && seat.link.morphKind === "panel" ? 0 : 1
    }
}
