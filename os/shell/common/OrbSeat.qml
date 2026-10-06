// MARTIN's seat: the orb (untouched) in a socket. Click = primary, middle click = talk.
import QtQuick
import ".."
import "../services"

MouseArea {
    id: seat
    property int size: 44
    signal activated()
    signal talk()
    width: size; height: size
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    Accessible.role: Accessible.Button
    Accessible.name: "Martin: ask, open apps, or arrange your space"
    Accessible.onPressAction: activated()
    acceptedButtons: Qt.LeftButton | Qt.MiddleButton
    onClicked: m => m.button === Qt.MiddleButton ? seat.talk() : seat.activated()
    readonly property color tint: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
    readonly property real voice: Brain.live ? Math.min(1, Brain.link.level * 2.4) : 0
    Rectangle {
        anchors.centerIn: parent
        width: seat.size + 6 + seat.voice * 12; height: width; radius: width / 2
        color: "transparent"; border.width: 2; border.color: Theme.a(seat.tint, 0.45)
        opacity: Brain.live ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.base } }
        Behavior on width { NumberAnimation { duration: 80 } }
    }
    Rectangle {
        anchors.fill: parent
        radius: Theme.id === "vanguard" ? 3 : width / 2
        color: Theme.view
        border.width: 1
        border.color: Brain.live ? seat.tint : seat.containsMouse ? Theme.a(Theme.accent, 0.7) : Theme.a(Theme.line, 0.14)
        Behavior on border.color { ColorAnimation { duration: Theme.base } }
    }
    Orb {
        themeColors: Theme.c
        anchors.centerIn: parent
        width: seat.size * 1.16; height: width
        mode: Brain.online ? Brain.link.state : "idle"
        level: Brain.link.level
        showHud: Theme.id === "halo" || Theme.id === "vanguard"
        sphereScale: 0.54
        scale: seat.pressed ? 0.92 : seat.containsMouse ? 1.06 : 1
        Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
        opacity: !Brain.link.docked && Brain.link.morphKind === "panel" ? 0 : 1
    }
}
