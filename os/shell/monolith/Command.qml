// Monolith's command column: a mono prompt that opens from the spine. Same powers as every
// realm's intent line (IntentModel); drawn as a terminal of the OS, inverted selection.
import QtQuick
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Item {
    id: cmd
    property var shell
    property int rail: 58
    property bool open: false
    function toggle() { open = !open; shell.sound(open ? "open" : "close"); if (open) { input.text = IntentDraft.text; im.text=input.text; input.forceActiveFocus(); input.cursorPosition=input.text.length; sel = 0 } }
    property int sel: 0
    visible: opacity > 0.01
    opacity: open ? 1 : 0
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    IntentModel { id: im; shell: cmd.shell; presenting:cmd.open }

    Connections { target:im; function onDismissRequested(){cmd.open=false} function onCategoryChanged(){cmd.sel=0} }
    Rectangle { x: cmd.rail; width: parent.width - cmd.rail; height: parent.height; color: Theme.bg }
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
                    if(im.handleCategoryKey(e))return
                    if (e.key === Qt.Key_Escape) { cmd.toggle(); e.accepted = true }
                    else if (e.key === Qt.Key_Down || e.key === Qt.Key_Tab) { cmd.sel = Math.max(0, Math.min(cmd.sel + 1, im.items.length - 1)); cmd.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Up) { cmd.sel = Math.max(0, cmd.sel - 1); cmd.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { const it = im.items[cmd.sel]; if (im.run(it)) cmd.open = false; e.accepted = true }
                }
            }
        }
        Rectangle { width: parent.width; height: 1; color: Qt.rgba(1, 1, 1, 0.2) }
        IntentCategories {windowNamespace:"martin-spine";id:categories;visible:!!im.q;width:parent.width;intentModel:im}
        IntentFeedback { width:parent.width; intentModel:im; selectedItem:im.items[cmd.sel] || null }
        ListView {
            id: suggestions
            width: parent.width
            height: Math.max(0, cmd.height - suggestions.y - 48)
            clip: true
            spacing: 6
            currentIndex: cmd.sel
            onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
            model: im.items
            delegate: MouseArea {
                id: r
                readonly property bool on: cmd.sel === index
                width: suggestions.width; height: 40
                hoverEnabled: true
                onContainsMouseChanged: if (containsMouse) cmd.sel = index
                onClicked: { if (im.run(modelData)) cmd.open = false }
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
