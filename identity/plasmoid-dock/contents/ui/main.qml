/*
    MARTIN Dock: the task manager as a living HUD strip.

    Pinned + running apps (Plasma's TasksModel), with:
      magnification   icons swell under the pointer with a smooth cosine falloff
      state marks     running = short light bar; focused = cyan brackets + glowing bar;
                      several windows = stacked ticks; attention = amber pulse;
                      launching = breathing brackets until the window appears
      materialize     new tasks scale/fade in, closing ones fold away
      clicks          left: activate / cycle windows / minimize if focused;
                      middle: new window; right: HUD menu (pin, new window, close)
    Motion is transform/opacity only; nothing animates while the pointer is away.
*/
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root

    readonly property color cyan: "#22d3ee"
    readonly property color amber: "#fbbf24"
    readonly property color ink: "#e6ecff"
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    readonly property real thick: vertical ? width : height
    readonly property real cell: Math.round(thick * 1.0)
    readonly property real iconSize: Math.round(thick * 0.58)

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.constraintHints: Plasmoid.CanFillArea

    Layout.fillWidth: false
    Layout.fillHeight: false
    Layout.preferredWidth: vertical ? thick : dock.count * cell + 8
    Layout.preferredHeight: vertical ? dock.count * cell + 8 : thick
    Layout.minimumWidth: Layout.preferredWidth
    Layout.maximumWidth: Layout.preferredWidth

    TaskManager.VirtualDesktopInfo { id: desktops }
    TaskManager.ActivityInfo { id: activities }
    TaskManager.TasksModel {
        id: tasks
        sortMode: TaskManager.TasksModel.SortManual
        groupMode: TaskManager.TasksModel.GroupApplications
        launchInPlace: true
        separateLaunchers: false
        filterByVirtualDesktop: true
        filterByActivity: true
        filterByScreen: false
        virtualDesktop: desktops.currentDesktop
        activity: activities.currentActivity
        screenGeometry: Plasmoid.containment.screenGeometry
        launcherList: Plasmoid.configuration.launchers
        onLauncherListChanged: Plasmoid.configuration.launchers = launcherList
    }

    // Pointer position along the dock (-1 = away) drives magnification.
    property real pointer: -1

    ListView {
        id: dock
        anchors.centerIn: parent
        width: root.vertical ? root.thick : count * root.cell
        height: root.vertical ? count * root.cell : root.thick
        orientation: root.vertical ? ListView.Vertical : ListView.Horizontal
        interactive: false
        model: tasks
        spacing: 0

        add: Transition {
            ParallelAnimation {
                NumberAnimation { property: "scale"; from: 0.3; to: 1; duration: 320; easing.type: Easing.OutBack }
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 220 }
            }
        }
        remove: Transition {
            ParallelAnimation {
                NumberAnimation { property: "scale"; to: 0.3; duration: 180; easing.type: Easing.InCubic }
                NumberAnimation { property: "opacity"; to: 0; duration: 160 }
            }
        }
        displaced: Transition { NumberAnimation { properties: "x,y"; duration: 240; easing.type: Easing.OutCubic } }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.NoButton
            onPositionChanged: mouse => root.pointer = root.vertical ? mouse.y : mouse.x
            onExited: root.pointer = -1
        }

        delegate: Item {
            id: task
            width: root.vertical ? root.thick : root.cell
            height: root.vertical ? root.cell : root.thick

            readonly property var idx: tasks.makeModelIndex(index)
            readonly property bool active: model.IsActive === true
            readonly property bool launcher: model.IsLauncher === true
            readonly property bool starting: model.IsStartup === true
            readonly property bool attention: model.IsDemandingAttention === true
            readonly property int windows: model.IsLauncher ? 0 : Math.max(1, model.ChildCount || 0)
            readonly property bool hovered: mouse.containsMouse
            readonly property var launcherUrl: model.LauncherUrlWithoutIcon

            // Magnification: cosine falloff over ~2.5 cells around the pointer.
            readonly property real centre: (root.vertical ? y : x) + root.cell / 2
            readonly property real dist: root.pointer < 0 ? 999 : Math.abs(root.pointer - centre) / root.cell
            readonly property real mag: dist < 2.5 ? 1 + 0.30 * (0.5 + 0.5 * Math.cos(Math.PI * dist / 2.5)) : 1
            property real smoothMag: mag
            Behavior on smoothMag { NumberAnimation { duration: 90; easing.type: Easing.OutQuad } }

            // Frame: brackets for focused (steady), hovered (dim), launching (breathing).
            Rectangle {
                anchors.fill: parent
                anchors.margins: 3
                radius: 2
                color: task.active ? Qt.alpha(root.cyan, 0.09) : task.hovered ? Qt.rgba(1, 1, 1, 0.05) : "transparent"
                Behavior on color { ColorAnimation { duration: 140 } }
            }
            Brackets {
                anchors.fill: parent
                anchors.margins: 3
                len: 6; th: 1.5
                color: task.attention ? root.amber : task.active || task.starting ? root.cyan : Qt.rgba(0.75, 0.85, 1, 0.5)
                opacity: task.active || task.hovered || task.starting || task.attention ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 140 } }
                SequentialAnimation on opacity {
                    running: task.starting || task.attention
                    loops: Animation.Infinite
                    NumberAnimation { to: 0.25; duration: 450; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 1; duration: 450; easing.type: Easing.InOutSine }
                }
            }

            Kirigami.Icon {
                id: icon
                source: model.decoration
                width: root.iconSize
                height: root.iconSize
                anchors.centerIn: parent
                anchors.verticalCenterOffset: root.vertical ? 0 : -1 - (task.smoothMag - 1) * 4
                scale: task.smoothMag * (mouse.pressed ? 0.88 : 1)
                opacity: task.launcher && !task.hovered ? 0.82 : 1
                Behavior on opacity { NumberAnimation { duration: 140 } }
            }

            // Running marks along the bottom edge: one bar, or ticks for several windows.
            Row {
                visible: !task.launcher
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 3
                spacing: 3
                Repeater {
                    model: task.windows > 1 ? Math.min(task.windows, 4) : 1
                    Rectangle {
                        width: task.windows > 1 ? 5 : (task.active ? 16 : task.hovered ? 12 : 8)
                        height: task.active ? 2.5 : 2
                        radius: 1
                        color: task.attention ? root.amber : task.active ? root.cyan : Qt.rgba(0.85, 0.9, 1, 0.45)
                        Behavior on width { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                    }
                }
            }
            // Glow under the focused app's bar.
            Rectangle {
                visible: task.active
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 5
                width: 22; height: 4
                radius: 2
                color: Qt.alpha(root.cyan, 0.25)
            }

            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                mainText: model.AppName || model.display
                subText: task.launcher ? "Pinned  ·  click to open" : task.windows > 1 ? task.windows + " windows" : (model.display !== model.AppName ? model.display : "")
                location: Plasmoid.location
            }

            MouseArea {
                id: mouse
                anchors.fill: parent
                hoverEnabled: true
                acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
                onClicked: event => {
                    if (event.button === Qt.MiddleButton) { tasks.requestNewInstance(task.idx); return }
                    if (event.button === Qt.RightButton) { menu.visualParent = task; menu.task = task; menu.openRelative(); return }
                    if (task.launcher) { tasks.requestActivate(task.idx); return }
                    if (task.windows > 1 && task.active) {
                        // Cycle through the group's windows.
                        const n = task.windows
                        task.cycle = (task.cycle + 1) % n
                        tasks.requestActivate(tasks.makeModelIndex(index, task.cycle))
                    } else if (task.active) {
                        tasks.requestToggleMinimized(task.idx)
                    } else {
                        tasks.requestActivate(task.idx)
                    }
                }
            }
            property int cycle: 0
        }
    }

    // Right-click menu (native, so it isn't clipped by the panel).
    PlasmaExtras.Menu {
        id: menu
        property Item task
        readonly property bool pinned: task && tasks.launcherList.indexOf(String(task.launcherUrl)) >= 0
        PlasmaExtras.MenuItem {
            text: menu.task && menu.task.launcher ? "Open" : "New window"
            icon: "window-new"
            onClicked: tasks.requestNewInstance(menu.task.idx)
        }
        PlasmaExtras.MenuItem {
            text: menu.pinned ? "Unpin from dock" : "Pin to dock"
            icon: menu.pinned ? "window-unpin" : "window-pin"
            onClicked: menu.pinned ? tasks.requestRemoveLauncher(menu.task.launcherUrl) : tasks.requestAddLauncher(menu.task.launcherUrl)
        }
        PlasmaExtras.MenuItem {
            visible: menu.task && !menu.task.launcher
            text: "Minimize"
            icon: "window-minimize"
            onClicked: tasks.requestToggleMinimized(menu.task.idx)
        }
        PlasmaExtras.MenuItem {
            visible: menu.task && !menu.task.launcher
            text: menu.task && menu.task.windows > 1 ? "Close all" : "Close"
            icon: "window-close"
            onClicked: tasks.requestClose(menu.task.idx)
        }
    }
}
