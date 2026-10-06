// One app in the Halo dock.
import QtQuick
import Quickshell
import org.kde.kirigami as Kirigami
import ".."
import "../common"

Item {
    id: cell
    required property var model
    required property int index
    property var tasksModel
    property var shell
    property int iconSize: 44
    property int baseWidth: 56
    property int slabHeight: 64
    property real pointer: -1
    property real hoverAmount: 0
    property real screenX: 0
    property real screenY: 0

    readonly property var idx: tasksModel.makeModelIndex(index)
    readonly property bool active: model.IsActive === true
    readonly property bool launcher: model.IsLauncher === true
    readonly property bool starting: model.IsStartup === true
    readonly property bool attention: model.IsDemandingAttention === true
    readonly property int windows: model.IsLauncher ? 0 : Math.max(1, model.ChildCount || 0)
    property int cycle: 0

    // Hover is quiet and stable: a lit glass plate behind the icon, a 2 px lift, a label.
    // Nothing else moves (no magnification, no neighbours shifting).
    readonly property bool hot: mouse.containsMouse
    property real lift: hot ? 2 : 0
    Behavior on lift { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
    width: baseWidth
    height: slabHeight

    Rectangle {        // the plate
        anchors.centerIn: icon
        width: cell.iconSize + 12; height: width
        radius: 14
        color: Qt.rgba(1, 1, 1, cell.hot ? (mouse.pressed ? 0.14 : 0.09) : 0)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, cell.hot ? 0.10 : 0)
        Behavior on color { ColorAnimation { duration: 160 } }
        Behavior on border.color { ColorAnimation { duration: 160 } }
    }

    property real hop: 0
    SequentialAnimation {
        id: hopAnim
        NumberAnimation { target: cell; property: "hop"; to: 8; duration: 160; easing.type: Easing.OutCubic }
        NumberAnimation { target: cell; property: "hop"; to: 0; duration: 260; easing.type: Easing.InOutCubic }
    }
    SequentialAnimation on opacity {
        running: cell.starting
        loops: Animation.Infinite
        NumberAnimation { to: 0.45; duration: 520; easing.type: Easing.InOutSine }
        NumberAnimation { to: 1; duration: 520; easing.type: Easing.InOutSine }
    }

    Kirigami.Icon {
        id: icon
        source: cell.model.decoration
        width: cell.iconSize
        height: cell.iconSize
        anchors.horizontalCenter: parent.horizontalCenter
        y: (cell.slabHeight - cell.iconSize) / 2 - 2 - cell.lift - cell.hop
        scale: mouse.pressed ? 0.94 : 1
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
    }
    // focused: a soft accent glow under the icon
    Rectangle {
        visible: cell.active
        anchors.horizontalCenter: parent.horizontalCenter
        y: cell.slabHeight - 9
        width: 18; height: 6; radius: 3
        color: Theme.a(Theme.accent, 0.35)
    }
    Row {
        visible: !cell.launcher
        anchors.horizontalCenter: parent.horizontalCenter
        y: cell.slabHeight - 7
        spacing: 3
        Repeater {
            model: cell.windows > 1 ? Math.min(cell.windows, 3) : 1
            Rectangle {
                width: 4; height: 4; radius: 2
                color: cell.attention ? Theme.neu : cell.active ? Theme.accent : Qt.rgba(1, 1, 1, 0.55)
            }
        }
    }

    // the label, in glass, above the magnified icon
    GlassLabel {
        text: cell.model.AppName || cell.model.display || ""
        anchors.horizontalCenter: parent.horizontalCenter
        y: icon.y - height - 14
        shown: mouse.containsMouse && labelDelay.done
    }
    Timer { id: labelDelay; property bool done: false; interval: 280; running: mouse.containsMouse; onTriggered: done = true }
    Connections { target: mouse; function onContainsMouseChanged() { if (!mouse.containsMouse) labelDelay.done = false } }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        onContainsMouseChanged: if (containsMouse) cell.shell.sound("hover")
        onClicked: event => {
            if (event.button === Qt.MiddleButton) { cell.shell.sound("launch"); hopAnim.restart(); cell.tasksModel.requestNewInstance(cell.idx); return }
            if (event.button === Qt.RightButton) { cell.shell.sound("press"); cell.shell.openTaskMenu(cell, cell.tasksModel, cell.idx, cell.launcher, cell.windows, cell.model.LauncherUrlWithoutIcon); return }
            if (cell.launcher) { cell.shell.sound("launch"); hopAnim.restart(); cell.tasksModel.requestActivate(cell.idx); return }
            cell.shell.sound(cell.active && cell.windows <= 1 ? "press" : "focus")
            if (cell.windows > 1 && cell.active) {
                cell.cycle = (cell.cycle + 1) % cell.windows
                cell.tasksModel.requestActivate(cell.tasksModel.makeModelIndex(cell.index, cell.cycle))
            } else if (cell.active) cell.tasksModel.requestToggleMinimized(cell.idx)
            else cell.tasksModel.requestActivate(cell.idx)
        }
    }

    // where minimize should fly (Magic Lamp)
    function publish() {
        if (launcher) return
        tasksModel.requestPublishDelegateGeometry(idx, Qt.rect(screenX + x, screenY, width, height), cell)
    }
    Timer { interval: 3000; running: !cell.launcher; repeat: true; triggeredOnStart: true; onTriggered: cell.publish() }
}
