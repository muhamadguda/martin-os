// Pinned + running apps, in each theme's spatial model:
//   dock     Halo: glass icons that magnify under the pointer (a parabola over distance,
//            driven by a spring), a dot for running, an accent pill for focus
//   rail     Monolith: a vertical column, icons drained of colour until hovered or focused,
//            a white edge bar for focus, a red dot when an app needs you
//   pill     Solace: small calm icons that bloom on hover, a coral dot for running
//   cockpit  Vanguard: named channels (icon + UPPERCASE name) with a lit top bar
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager

Item {
    id: part
    readonly property string lay: tk.layout
    readonly property real thick: root.vertical ? width : height
    // Icon size comes from the theme; cells are icon + breathing room. The panel's own
    // margins keep the tray to one row, so icons may use the full content height.
    readonly property real iconSize: tk.iconSize
    readonly property real cell: lay === "dock" ? iconSize + 12 : lay === "rail" ? iconSize + 18
                                : lay === "pill" ? iconSize + 10 : thick
    implicitWidth: root.vertical ? thick : (lay === "cockpit" ? channelRow.implicitWidth : flow.implicitWidth)
    implicitHeight: root.vertical ? flow.implicitHeight : thick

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
        virtualDesktop: desktops.currentDesktop
        activity: activities.currentActivity
        screenGeometry: Plasmoid.containment.screenGeometry
        launcherList: Plasmoid.configuration.launchers
        onLauncherListChanged: Plasmoid.configuration.launchers = launcherList
    }
    property bool settled: false
    Timer { interval: 4000; running: true; onTriggered: part.settled = true }

    // pointer position along the dock, for magnification
    // (a passive handler: the cells below still get their own hover and clicks)
    HoverHandler { id: track }
    readonly property real pointer: track.hovered ? (root.vertical ? track.point.position.y : track.point.position.x) : -1

    component Cell: MouseArea {
        id: app
        required property var model
        required property int index
        readonly property var idx: tasks.makeModelIndex(index)
        readonly property bool active: model.IsActive === true
        readonly property bool launcher: model.IsLauncher === true
        readonly property bool starting: model.IsStartup === true
        readonly property bool attention: model.IsDemandingAttention === true
        readonly property int windows: model.IsLauncher ? 0 : Math.max(1, model.ChildCount || 0)
        readonly property var launcherUrl: model.LauncherUrlWithoutIcon
        readonly property bool hovered: containsMouse
        property int cycle: 0
        readonly property int realWindows: launcher || starting ? 0 : windows
        property int seenWindows: 0
        onRealWindowsChanged: {
            if (part.settled && realWindows !== seenWindows) root.sound(realWindows > seenWindows ? "window-open" : "window-close")
            seenWindows = realWindows
            Qt.callLater(publishGeometry)
        }
        onHoveredChanged: if (hovered) root.sound("hover")
        function publishGeometry() {
            if (!app.visible || app.launcher) return
            const p = app.mapToGlobal(0, 0)
            tasks.requestPublishDelegateGeometry(app.idx, Qt.rect(p.x, p.y, app.width, app.height), app)
        }
        onXChanged: Qt.callLater(publishGeometry)
        onYChanged: Qt.callLater(publishGeometry)
        Timer { interval: 5000; running: !app.launcher; repeat: true; triggeredOnStart: true; onTriggered: app.publishGeometry() }
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton | Qt.RightButton
        onClicked: event => {
            if (event.button === Qt.MiddleButton) { root.sound("launch"); tasks.requestNewInstance(app.idx); return }
            if (event.button === Qt.RightButton) { root.sound("press"); menu.visualParent = app; menu.app = app; menu.openRelative(); return }
            if (app.launcher) { root.sound("launch"); tasks.requestActivate(app.idx); return }
            root.sound(app.active && app.windows <= 1 ? "press" : "focus")
            if (app.windows > 1 && app.active) {
                app.cycle = (app.cycle + 1) % app.windows
                tasks.requestActivate(tasks.makeModelIndex(app.index, app.cycle))
            } else if (app.active) tasks.requestToggleMinimized(app.idx)
            else tasks.requestActivate(app.idx)
        }
        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            active: part.lay !== "cockpit"
            mainText: app.model.AppName || app.model.display
            subText: app.launcher ? "Pinned" : app.windows > 1 ? app.windows + " windows" : (app.model.display !== app.model.AppName ? app.model.display : "")
            location: Plasmoid.location
        }
        opacity: 0
        Component.onCompleted: { seenWindows = realWindows; appear.start() }
        NumberAnimation { id: appear; target: app; property: "opacity"; to: 1; duration: tk.base }
    }

    // ---------------- dock / rail / pill: icon cells ----------------
    Grid {
        id: flow
        visible: part.lay !== "cockpit"
        anchors.centerIn: parent
        columns: root.vertical ? 1 : -1
        rows: root.vertical ? -1 : 1
        spacing: part.lay === "dock" ? 4 : part.lay === "rail" ? 2 : 2
        Repeater {
            model: part.lay !== "cockpit" ? tasks : 0
            delegate: Cell {
                id: c
                width: root.vertical ? part.thick : part.cell
                height: root.vertical ? part.cell : part.thick
                readonly property real center: root.vertical ? y + height / 2 : x + width / 2
                // Magnification: a cosine bump over ~2.5 cells around the pointer (dock only).
                readonly property real mag: {
                    if (part.lay !== "dock" || part.pointer < 0) return 0
                    const dd = Math.abs(part.pointer - flow.x - center) / (part.cell * 1.8)
                    return dd >= 1 ? 0 : (Math.cos(dd * Math.PI) + 1) / 2
                }
                // focus plate
                Rectangle {
                    visible: part.lay === "rail"
                    anchors.fill: parent
                    anchors.margins: 3
                    color: c.active ? tk.a(tk.ink, 0.10) : c.hovered ? tk.a(tk.ink, 0.05) : "transparent"
                    Behavior on color { ColorAnimation { duration: tk.fast } }
                }
                Rectangle {        // Monolith focus: a white bar on the outer edge
                    visible: part.lay === "rail"
                    x: 0; width: 2
                    y: (parent.height - height) / 2
                    height: c.active ? parent.height * 0.6 : c.hovered ? parent.height * 0.3 : 0
                    color: tk.ink
                    Behavior on height { NumberAnimation { duration: tk.fast } }
                }
                Item {
                    id: iconBox
                    width: part.iconSize; height: width
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.verticalCenterOffset: lift
                    property real lift: part.lay === "dock" ? -c.mag * 5 : part.lay === "pill" && c.hovered ? -2 : 0
                    Behavior on lift { NumberAnimation { duration: tk.base; easing.type: Easing.OutCubic } }
                    scale: (c.pressed ? 0.92 : 1) * (1 + c.mag * 0.14) * (part.lay === "pill" && c.hovered ? 1.08 : 1)
                    Behavior on scale { NumberAnimation { duration: tk.base; easing.type: Easing.OutCubic } }
                    Kirigami.Icon {
                        id: icon
                        anchors.fill: parent
                        source: c.model.decoration
                        visible: part.lay !== "rail"
                        opacity: c.launcher && !c.hovered && part.lay === "pill" ? 0.78 : 1
                    }
                    // Monolith drains colour from icons until you reach for one.
                    MultiEffect {
                        visible: part.lay === "rail"
                        anchors.fill: parent
                        source: icon
                        saturation: c.hovered || c.active ? 0 : -1
                        brightness: c.hovered || c.active ? 0 : 0.08
                        opacity: c.launcher && !c.hovered ? 0.55 : 1
                        Behavior on saturation { NumberAnimation { duration: tk.base } }
                    }
                }
                // running marks
                Row {
                    visible: !c.launcher && part.lay !== "rail"
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.bottom
                    anchors.topMargin: part.lay === "dock" ? 3 : 2
                    spacing: 3
                    Repeater {
                        model: c.windows > 1 ? Math.min(c.windows, 3) : 1
                        Rectangle {
                            width: c.active && c.windows <= 1 ? 12 : 4
                            height: 4; radius: 2
                            color: c.attention ? tk.neu : c.active ? tk.ink : tk.a(tk.ink, tk.dark ? 0.45 : 0.4)
                            Behavior on width { NumberAnimation { duration: tk.base; easing.type: Easing.OutCubic } }
                        }
                    }
                }
                Rectangle {   // rail: running dot on the inner edge; red when it needs you
                    visible: part.lay === "rail" && !c.launcher
                    width: 4; height: 4
                    x: parent.width - 6
                    anchors.verticalCenter: parent.verticalCenter
                    color: c.attention ? tk.accent : tk.a(tk.ink, c.active ? 1 : 0.5)
                }
            }
        }
    }

    // ---------------- cockpit: named channels ----------------
    Row {
        id: channelRow
        visible: part.lay === "cockpit"
        height: parent.height
        spacing: 2
        Repeater {
            model: part.lay === "cockpit" ? tasks : 0
            delegate: Cell {
                id: ch
                height: channelRow.height
                width: Math.min(190, Math.max(96, nameText.implicitWidth + 50))
                Canvas {
                    anchors.fill: parent
                    anchors.topMargin: 4
                    anchors.bottomMargin: 4
                    property bool on: ch.active
                    property bool hot: ch.hovered
                    property bool alert: ch.attention
                    onOnChanged: requestPaint()
                    onHotChanged: requestPaint()
                    onAlertChanged: requestPaint()
                    onWidthChanged: requestPaint()
                    onPaint: {
                        const g = getContext("2d"), w = width, h = height, k = 6
                        g.reset()
                        const a = on ? 0.16 : hot ? 0.08 : 0.03
                        const col = alert ? tk.accent2 : tk.accent
                        g.fillStyle = Qt.rgba(col.r, col.g, col.b, a)
                        g.beginPath(); g.moveTo(k, 0); g.lineTo(w, 0); g.lineTo(w, h - k); g.lineTo(w - k, h); g.lineTo(0, h); g.lineTo(0, k); g.closePath(); g.fill()
                        g.fillStyle = Qt.rgba(col.r, col.g, col.b, on ? 1 : hot ? 0.6 : 0.22)
                        g.fillRect(k, 0, w - k, on ? 2 : 1)
                    }
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    x: 12
                    spacing: 9
                    Kirigami.Icon {
                        anchors.verticalCenter: parent.verticalCenter
                        width: 18; height: 18
                        source: ch.model.decoration
                        opacity: ch.launcher && !ch.hovered ? 0.6 : 1
                    }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 1
                        Text {
                            id: nameText
                            width: Math.min(implicitWidth, 130)
                            elide: Text.ElideRight
                            text: String(ch.model.AppName || ch.model.display || "").toUpperCase()
                            font.family: tk.display; font.pixelSize: 12; font.letterSpacing: 1.4
                            color: ch.active ? tk.ink : ch.hovered ? tk.soft : tk.dim
                        }
                        Text {
                            text: ch.launcher ? "STBY" : ch.attention ? "ALERT" : ch.windows > 1 ? ch.windows + " WIN" : ch.active ? "LIVE" : "OPEN"
                            font.family: tk.mono; font.pixelSize: 8; font.letterSpacing: 1.6
                            color: ch.attention ? tk.accent2 : ch.active ? tk.accent : tk.faint
                        }
                    }
                }
            }
        }
    }

    PlasmaExtras.Menu {
        id: menu
        property Item app
        readonly property bool pinned: app && tasks.launcherList.indexOf(String(app.launcherUrl)) >= 0
        PlasmaExtras.MenuItem {
            text: menu.app && menu.app.launcher ? "Open" : "New window"
            icon: "window-new"
            onClicked: tasks.requestNewInstance(menu.app.idx)
        }
        PlasmaExtras.MenuItem {
            text: menu.pinned ? "Unpin" : "Pin"
            icon: menu.pinned ? "window-unpin" : "window-pin"
            onClicked: menu.pinned ? tasks.requestRemoveLauncher(menu.app.launcherUrl) : tasks.requestAddLauncher(menu.app.launcherUrl)
        }
        PlasmaExtras.MenuItem {
            visible: menu.app && !menu.app.launcher
            text: menu.app && menu.app.windows > 1 ? "Close all" : "Close"
            icon: "window-close"
            onClicked: tasks.requestClose(menu.app.idx)
        }
    }
}
