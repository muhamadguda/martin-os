// Monolith's command column: a mono prompt that opens from the spine. Same powers as every
// realm's intent line (IntentModel); drawn as a terminal of the OS, inverted selection.
import QtQuick
import Quickshell.Widgets
import ".."
import "../common"

Item {
    id: cmd
    property var shell
    property int rail: 58
    property bool open: false
    function toggle() { open = !open; shell.sound(open ? "open" : "close"); if (open) { input.text = ""; input.forceActiveFocus(); sel = 0 } }
    property int sel: 0
    visible: opacity > 0.01
    opacity: open ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    IntentModel { id: im; shell: cmd.shell }

    Rectangle { x: cmd.rail; width: parent.width - cmd.rail; height: parent.height; color: "#000" }
    Column {
        x: cmd.rail + 18; y: 24
        width: parent.width - cmd.rail - 36
        spacing: 14
        Text { text: "COMMAND"; font.family: Theme.mono; font.pixelSize: 10; font.letterSpacing: 3; color: Theme.dim }
        Row {
            spacing: 8
            Text { text: ">"; font.family: Theme.mono; font.pixelSize: 18; color: Theme.accent }
            TextInput {
                id: input
                width: cmd.width - cmd.rail - 70
                font.family: Theme.mono; font.pixelSize: 16
                color: Theme.ink
                clip: true
                onTextChanged: { im.text = text; cmd.sel = 0; cmd.shell.sound("type") }
                cursorDelegate: Rectangle { width: 9; height: 18; color: Theme.accent; visible: input.cursorVisible }
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) { cmd.toggle(); e.accepted = true }
                    else if (e.key === Qt.Key_Down || e.key === Qt.Key_Tab) { cmd.sel = Math.max(0, Math.min(cmd.sel + 1, im.items.length - 1)); cmd.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Up) { cmd.sel = Math.max(0, cmd.sel - 1); cmd.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { const it = im.items[cmd.sel]; cmd.open = false; im.run(it); e.accepted = true }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Qt.rgba(1, 1, 1, 0.2) }
        ListView {
            id: suggestions
            width: parent.width
            height: Math.max(0, cmd.height - 120)
            clip: true
            spacing: 6
            currentIndex: cmd.sel
            onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
            model: im.q ? im.items : [
                { kind: "hint", title: "TYPE A QUESTION", sub: "MARTIN ANSWERS OUT LOUD" },
                { kind: "hint", title: "TYPE AN APP", sub: "IT OPENS IN THIS MISSION" },
                { kind: "hint", title: "TYPE A GOAL", sub: "IT BECOMES A MISSION" }]
            delegate: MouseArea {
                id: r
                readonly property bool on: im.q && cmd.sel === index
                width: suggestions.width; height: 40
                hoverEnabled: true
                onContainsMouseChanged: if (containsMouse && im.q) cmd.sel = index
                onClicked: if (im.q) { cmd.open = false; im.run(modelData) }
                Rectangle { anchors.fill: parent; color: r.on ? Theme.ink : "transparent" }
                IconImage { visible: !!modelData.icon; x: 8; anchors.verticalCenter: parent.verticalCenter; implicitSize: 20; source: modelData.icon || "" }
                Column {
                    x: modelData.icon ? 38 : 8; anchors.verticalCenter: parent.verticalCenter
                    Text { text: String(modelData.title).toUpperCase(); width: r.width - 50; elide: Text.ElideRight; font.family: Theme.mono; font.pixelSize: 12; font.letterSpacing: 1; color: r.on ? "#000" : Theme.ink }
                    Text { text: String(modelData.sub || "").toUpperCase(); width: r.width - 50; elide: Text.ElideRight; font.family: Theme.mono; font.pixelSize: 9; font.letterSpacing: 1.2; color: r.on ? "#333" : Theme.dim }
                }
            }
        }
    }
}
