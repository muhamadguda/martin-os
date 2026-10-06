// A system tray item (StatusNotifierItem). Left click activates, right click its menu.
import QtQuick
import Quickshell
import Quickshell.Widgets
import ".."

MouseArea {
    id: ti
    required property var modelData
    readonly property var item: modelData
    property var window
    property int size: 18
    width: size + 12; height: size + 12
    hoverEnabled: true
    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
    onClicked: m => {
        if (m.button === Qt.RightButton || ti.item.onlyMenu) {
            const p = ti.mapToItem(null, m.x, m.y)
            if (ti.item.hasMenu) ti.item.display(ti.window, p.x, p.y)
        } else if (m.button === Qt.MiddleButton) ti.item.secondaryActivate()
        else ti.item.activate()
    }
    onWheel: w => ti.item.scroll(w.angleDelta.y, false)
    Rectangle {
        anchors.fill: parent
        radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : height / 2
        color: ti.containsMouse ? Theme.a(Theme.ink, 0.10) : "transparent"
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }
    IconImage {
        anchors.centerIn: parent
        implicitSize: ti.size
        source: ti.item.icon || ""
        opacity: ti.containsMouse ? 1 : 0.82
    }
}
