/*
    MARTIN Command Deck (plugin id kept as org.martin.horizon).

      rim      a luminous arc across the whole screen; the planet body below it holds
               everything. It brightens with MARTIN's voice.
      orb      rises from the top of the arc. Click / Meta: the command center
               (Launcher.qml). Middle click: talk.
      apps     ride the arc on both sides of the orb as cool glyphs; hover or focus
               blooms them into colour. Magnify under the pointer. They part to make
               room for MARTIN's live caption when he listens or speaks.
      corners  a big mono clock readout (left) and PWR / NET / VOL / CPU gauges (right).

    Performance: one Shape for the rim, static layers for icons, animation only on
    hover, state changes, or while MARTIN is active.
*/
import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes
import QtQuick.Effects
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.extras as PlasmaExtras
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.kicker as Kicker
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.battery
import org.kde.plasma.networkmanagement as PlasmaNM
import org.kde.ksysguard.sensors as Sensors

PlasmoidItem {
    id: root

    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property string display: "Inter Variable"
    readonly property color ink: "#e6ecff"
    readonly property color dim: "#7f8aa6"
    readonly property color faint: "#4f5870"
    readonly property color cyan: "#22d3ee"
    readonly property color amber: "#fbbf24"
    readonly property color violet: "#c084fc"

    Plasmoid.icon: "start-here-kde"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.constraintHints: Plasmoid.CanFillArea
    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    toolTipMainText: ""
    toolTipSubText: ""

    MartinLink { id: martinLink }
    readonly property bool live: martinLink.online && ["listening", "thinking", "speaking"].indexOf(martinLink.state) >= 0

    // ---- launcher data (the command center) --------------------------------------------
    Kicker.RootModel {
        id: appsRoot
        autoPopulate: false
        appletInterface: root
        flat: true
        sorted: true
        showSeparators: false
        showTopLevelItems: false
        showAllApps: true
        showAllAppsCategorized: true
        showRecentApps: true
        showRecentDocs: false
        showPowerSession: false
        showFavoritesPlaceholder: false
        Component.onCompleted: {
            favoritesModel.initForClient("org.martin.launcher.favorites")
            appsRoot.refresh()
            seedTimer.start()
        }
    }
    // First run with no favourites: pin a sensible set.
    Timer {
        id: seedTimer
        interval: 1500
        onTriggered: {
            const fav = appsRoot.favoritesModel
            if (!fav || fav.count > 0) return
            ["systemsettings.desktop", "org.kde.discover.desktop", "org.kde.dolphin.desktop", "chromium.desktop",
             "org.kde.konsole.desktop", "org.kde.kate.desktop", "org.kde.spectacle.desktop"].forEach(id => fav.addFavorite("applications:" + id, -1))
        }
    }
    Kicker.RunnerModel {
        id: runnerModel
        appletInterface: root
        favoritesModel: appsRoot.favoritesModel
        mergeResults: true
    }
    // ---- sound ----------------------------------------------------------------------------
    // Sfx.qml needs QtMultimedia; loading it through a Loader keeps the deck working (silent)
    // if that ever fails. Window chimes wait until the first task list has settled.
    Loader { id: sfxLoader; source: "Sfx.qml"; asynchronous: true }
    readonly property var sfx: sfxLoader.item
    function sound(name) { if (sfx) sfx.play(name) }
    property bool settled: false
    Timer { interval: 4000; running: true; onTriggered: root.settled = true }
    onExpandedChanged: sound(expanded ? "open" : "close")

    fullRepresentation: Launcher {
        sfx: root.sfx
        link: martinLink
        apps: appsRoot
        favorites: appsRoot.favoritesModel
        runner: runnerModel
        onAskRequested: text => { martinLink.send({ cmd: "ask", text: text, speak: true }); root.expanded = false }
        onTalkRequested: { martinLink.listen(); root.expanded = false }
        onCloseRequested: root.expanded = false
    }

    // ---- tasks --------------------------------------------------------------------------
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

    // ---- system readouts ----------------------------------------------------------------
    BatteryControlModel { id: battery }
    PlasmaNM.NetworkStatus { id: net }
    Sensors.Sensor { id: cpu; sensorId: "cpu/all/usage"; updateRateLimit: 2000 }
    property int volume: -1
    property bool muted: false
    P5Support.DataSource {
        id: sh
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            if (source.indexOf("get-volume") >= 0) {
                const m = /([0-9.]+)/.exec(data.stdout || "")
                if (m) root.volume = Math.round(parseFloat(m[1]) * 100)
                root.muted = (data.stdout || "").indexOf("MUTED") >= 0
            }
            disconnectSource(source)
        }
        function run(cmd) { connectSource(cmd) }
    }
    Timer { interval: 2500; running: true; repeat: true; triggeredOnStart: true; onTriggered: sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@") }
    function nudgeVolume(up) {
        sh.run("wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ " + (up ? "5%+" : "5%-"))
        sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@ #" + Date.now())
    }
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: root.now = new Date() }
    function pad(n) { return n < 10 ? "0" + n : "" + n }

    compactRepresentation: Item {
        id: scene
        // Exactly as wide as the deck, so the panel (fit-to-content, centred) hugs it.
        readonly property real deckWidth: cx + socket / 2 + 10 + rightContent.width + 12 + 10
        Layout.fillWidth: false
        Layout.fillHeight: true
        Layout.preferredWidth: deckWidth
        Layout.minimumWidth: deckWidth
        Layout.maximumWidth: deckWidth

        // The panel theme insets applets top and bottom (so the tray keeps one row); the deck
        // still spans the whole panel: it grows by the inset and is shifted up by it.
        readonly property real over: Math.max(0, ((Window.window ? Window.window.height : height) - height) / 2)
        transform: Translate { y: -scene.over }
        readonly property real h: height + 2 * over
        // The applets after the deck in the panel (agents meter, tray) get docked into
        // the right wing: it extends under them to the panel's end ("the bay").
        property real trailing: 0
        function measureBay() {
            const w = scene.Window.window
            if (!w) return
            const p = scene.mapToItem(null, 0, 0)
            scene.trailing = Math.max(0, Math.round(w.width - (p.x + scene.width)))
        }
        Timer { interval: 1500; running: true; repeat: true; triggeredOnStart: true; onTriggered: scene.measureBay() }
        onWidthChanged: scene.measureBay()
        readonly property real cx: 6 + 12 + leftContent.width + 10 + socket / 2
        readonly property real wingTop: h * 0.20
        readonly property real wingH: h * 0.64
        readonly property real socket: h * 0.98
        readonly property real cell: Math.round(h * 0.64)
        readonly property int leftCount: Math.ceil(tasks.count / 2)
        readonly property color edge: martinLink.state === "thinking" ? root.violet : root.cyan
        // Voice makes the deck's edge lights breathe.
        property real glow: 1.0 + (root.live ? Math.min(1.0, martinLink.level * 2.2) : 0)
        Behavior on glow { NumberAnimation { duration: 90 } }

        // ---------- a wing: chamfered glass panel, light edge brightening toward the orb ----------
        component Wing: Item {
            id: wing
            property bool mirrored: false
            readonly property real ch: height * 0.34          // chamfer size at the outer end
            height: scene.wingH
            y: scene.wingTop
            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                transform: Scale { origin.x: wing.width / 2; xScale: wing.mirrored ? -1 : 1 }
                ShapePath {     // body
                    strokeWidth: 1
                    strokeColor: Qt.rgba(0.55, 0.8, 1, 0.14)
                    fillGradient: LinearGradient {
                        x1: 0; y1: 0; x2: 0; y2: wing.height
                        GradientStop { position: 0; color: Qt.rgba(0.05, 0.08, 0.15, 0.94) }
                        GradientStop { position: 1; color: Qt.rgba(0.02, 0.03, 0.07, 0.96) }
                    }
                    startX: wing.ch; startY: 0
                    PathLine { x: wing.width; y: 0 }
                    PathLine { x: wing.width; y: wing.height }
                    PathLine { x: wing.ch; y: wing.height }
                    PathLine { x: 0; y: wing.height - wing.ch }
                    PathLine { x: 0; y: wing.ch }
                    PathLine { x: wing.ch; y: 0 }
                }
                ShapePath {     // outer chamfer accents
                    strokeWidth: 2
                    strokeColor: Qt.alpha(scene.edge, 0.8)
                    fillColor: "transparent"
                    capStyle: ShapePath.FlatCap
                    startX: 0; startY: wing.ch + 10
                    PathLine { x: 0; y: wing.ch }
                    PathLine { x: wing.ch; y: 0 }
                    PathLine { x: wing.ch + 10; y: 0 }
                }
                ShapePath {
                    strokeWidth: 2
                    strokeColor: Qt.alpha(scene.edge, 0.8)
                    fillColor: "transparent"
                    capStyle: ShapePath.FlatCap
                    startX: 0; startY: wing.height - wing.ch - 10
                    PathLine { x: 0; y: wing.height - wing.ch }
                    PathLine { x: wing.ch; y: wing.height }
                    PathLine { x: wing.ch + 10; y: wing.height }
                }
            }
            // Top light line, brightening toward the orb.
            Rectangle {
                x: wing.ch; width: wing.width - wing.ch; height: 1.5
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: wing.mirrored ? 1 : 0; color: Qt.alpha(scene.edge, 0.15) }
                    GradientStop { position: wing.mirrored ? 0 : 1; color: Qt.alpha(scene.edge, Math.min(1, 0.9 * scene.glow)) }
                }
            }
            // Tick scale along the bottom edge.
            Row {
                x: wing.ch + 6
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 3
                spacing: 7
                Repeater {
                    model: Math.max(0, Math.floor((wing.width - wing.ch - 12) / 9))
                    Rectangle { width: 1; height: index % 5 === 0 ? 5 : 2; anchors.bottom: parent.bottom; color: Qt.rgba(0.55, 0.8, 1, index % 5 === 0 ? 0.22 : 0.12) }
                }
            }
        }

        // ---------- app cell ----------
        component AppCell: Item {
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
            readonly property bool hovered: mouse.containsMouse
            property int cycle: 0
            // chime when this app gains or loses a window (not for startup placeholders)
            readonly property int realWindows: launcher || starting ? 0 : windows
            property int seenWindows: 0
            onRealWindowsChanged: {
                if (root.settled && realWindows !== seenWindows)
                    root.sound(realWindows > seenWindows ? "window-open" : "window-close")
                seenWindows = realWindows
                Qt.callLater(publishGeometry)
            }
            onHoveredChanged: if (hovered) root.sound("hover")
            // Tell KWin where this app's icon is, so Magic Lamp minimizes into it.
            function publishGeometry() {
                if (!app.visible || app.launcher) return
                const p = app.mapToGlobal(0, 0)
                tasks.requestPublishDelegateGeometry(app.idx, Qt.rect(p.x, p.y, app.width, app.height), app)
            }
            onXChanged: Qt.callLater(publishGeometry)
            onVisibleChanged: Qt.callLater(publishGeometry)
            Timer { interval: 5000; running: !app.launcher; repeat: true; triggeredOnStart: true; onTriggered: app.publishGeometry() }
            width: scene.cell
            height: scene.wingH

            // hover / focus plate
            Rectangle {
                anchors.fill: parent
                anchors.margins: 4
                anchors.bottomMargin: 6
                radius: 2
                color: app.active ? Qt.alpha(root.cyan, 0.12) : app.hovered ? Qt.rgba(1, 1, 1, 0.06) : "transparent"
                Behavior on color { ColorAnimation { duration: 140 } }
            }
            Brackets {
                anchors.fill: parent
                anchors.margins: 4
                anchors.bottomMargin: 6
                len: 6; th: 1.5
                color: app.attention ? root.amber : app.active || app.starting ? root.cyan : Qt.rgba(0.75, 0.88, 1, 0.6)
                opacity: app.active || app.hovered || app.starting || app.attention ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 140 } }
                SequentialAnimation on opacity {
                    running: app.starting || app.attention
                    loops: Animation.Infinite
                    NumberAnimation { to: 0.2; duration: 450; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 1; duration: 450; easing.type: Easing.InOutSine }
                }
            }
            Kirigami.Icon {
                id: icon
                source: app.model.decoration
                width: Math.round(scene.cell * 0.64)
                height: width
                anchors.horizontalCenter: parent.horizontalCenter
                y: (parent.height - height) / 2 - 2 - (app.hovered ? 3 : 0)
                scale: mouse.pressed ? 0.88 : app.hovered ? 1.12 : 1
                opacity: app.launcher && !app.hovered ? 0.7 : 1
                Behavior on y { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                Behavior on scale { NumberAnimation { duration: 150; easing.type: Easing.OutCubic } }
                Behavior on opacity { NumberAnimation { duration: 150 } }
            }
            // running marks
            Row {
                visible: !app.launcher
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 9
                spacing: 3
                Repeater {
                    model: app.windows > 1 ? Math.min(app.windows, 4) : 1
                    Rectangle {
                        width: app.windows > 1 ? 5 : (app.active ? 18 : 9)
                        height: 2
                        color: app.attention ? root.amber : app.active ? root.cyan : Qt.rgba(0.85, 0.9, 1, 0.5)
                        Behavior on width { NumberAnimation { duration: 180 } }
                    }
                }
            }
            Rectangle {   // glow under the focused app's bar
                visible: app.active
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: 7
                width: 30; height: 6; radius: 3
                color: Qt.alpha(root.cyan, 0.22)
            }
            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                mainText: app.model.AppName || app.model.display
                subText: app.launcher ? "Pinned" : app.windows > 1 ? app.windows + " windows" : (app.model.display !== app.model.AppName ? app.model.display : "")
                location: Plasmoid.location
            }
            MouseArea {
                id: mouse
                anchors.fill: parent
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
                    } else if (app.active) {
                        tasks.requestToggleMinimized(app.idx)
                    } else {
                        tasks.requestActivate(app.idx)
                    }
                }
            }
            // materialize in
            opacity: 0
            scale: 0.5
            Component.onCompleted: {
                seenWindows = realWindows
                if (root.settled && realWindows > 0) root.sound("window-open")
                cellIn.start()
            }
            ParallelAnimation {
                id: cellIn
                NumberAnimation { target: app; property: "opacity"; to: 1; duration: 220 }
                NumberAnimation { target: app; property: "scale"; to: 1; duration: 340; easing.type: Easing.OutBack }
            }
        }

        // ---------- left wing: clock | apps ----------
        Row {
            id: leftContent
            spacing: 0
            x: scene.cx - scene.socket / 2 - 10 - width
            y: scene.wingTop
            Item {   // clock readout
                width: clockCol.implicitWidth + 44
                height: scene.wingH
                Column {
                    id: clockCol
                    x: 30
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 1
                    Row {
                        spacing: 3
                        Text {
                            text: root.pad(root.now.getHours()) + ":" + root.pad(root.now.getMinutes())
                            font.family: root.mono; font.pixelSize: Math.round(scene.h * 0.30); font.weight: Font.Medium
                            color: root.ink
                        }
                        Text {
                            anchors.baseline: parent.children[0].baseline
                            text: root.pad(root.now.getSeconds())
                            font.family: root.mono; font.pixelSize: 10
                            color: Qt.alpha(root.cyan, 0.85)
                        }
                    }
                    Text {
                        text: Qt.formatDate(root.now, "ddd dd MMM").toUpperCase()
                        font.family: root.mono; font.pixelSize: 9; font.letterSpacing: 2
                        color: root.dim
                    }
                }
                Rectangle { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: 1; height: parent.height * 0.5; color: Qt.rgba(0.55, 0.8, 1, 0.16) }
            }
            Repeater {
                model: tasks
                delegate: AppCell { visible: index < scene.leftCount }
            }
            Item { width: 10; height: 1 }
        }
        Wing {
            z: -1
            x: leftContent.x - 12
            width: leftContent.width + 12 + 4
        }

        // ---------- right wing: apps | gauges ----------
        component Gauge: MouseArea {
            id: g
            property string label
            property string readout
            property real value: 0
            property color tint: root.cyan
            property int segs: 6
            signal wheeled(bool up)
            width: gcol.implicitWidth
            height: gcol.implicitHeight
            hoverEnabled: true
            onContainsMouseChanged: if (containsMouse) root.sound("hover")
            onPressed: root.sound("press")
            onWheel: wheel => { root.sound("select"); g.wheeled(wheel.angleDelta.y > 0) }
            Column {
                id: gcol
                spacing: 4
                Text { text: g.label + "  " + g.readout; font.family: root.mono; font.pixelSize: 9; font.letterSpacing: 1.5; color: g.containsMouse ? root.ink : root.dim }
                Row {
                    spacing: 2
                    Repeater {
                        model: g.segs
                        Rectangle {
                            width: 5; height: 8
                            color: index < Math.round(g.value * g.segs) ? g.tint : Qt.rgba(1, 1, 1, 0.09)
                            Behavior on color { ColorAnimation { duration: 200 } }
                        }
                    }
                }
            }
        }
        Row {
            id: rightContent
            spacing: 0
            x: scene.cx + scene.socket / 2 + 10
            y: scene.wingTop
            Item { width: 10; height: 1 }
            Repeater {
                model: tasks
                delegate: AppCell { visible: index >= scene.leftCount }
            }
            Item {   // gauges
                width: gaugeRow.implicitWidth + 44
                height: scene.wingH
                Rectangle { anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; width: 1; height: parent.height * 0.5; color: Qt.rgba(0.55, 0.8, 1, 0.16) }
                Row {
                    id: gaugeRow
                    x: 14
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 14
                    Gauge {
                        label: "PWR"
                        visible: battery.hasInternalBatteries
                        readout: battery.percent + (battery.pluggedIn ? "⚡" : "%")
                        value: battery.percent / 100
                        tint: battery.percent <= 15 && !battery.pluggedIn ? "#fb7185" : "#34d399"
                        onClicked: sh.run("kcmshell6 kcm_powerdevilprofilesconfig")
                    }
                    Gauge {
                        label: "NET"
                        readout: net.connectivity === 4 ? "ON" : net.connectivity >= 2 ? "LTD" : "OFF"
                        value: net.connectivity === 4 ? 1 : net.connectivity >= 2 ? 0.5 : 0
                        segs: 4
                        tint: net.connectivity === 4 ? root.cyan : root.amber
                        onClicked: sh.run("kcmshell6 kcm_networkmanagement")
                    }
                    Gauge {
                        label: "VOL"
                        readout: root.muted ? "M" : (root.volume >= 0 ? root.volume : "-")
                        value: root.muted ? 0 : Math.max(0, root.volume) / 100
                        onWheeled: up => root.nudgeVolume(up)
                        onClicked: { sh.run("wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle"); sh.run("wpctl get-volume @DEFAULT_AUDIO_SINK@ #m" + Date.now()) }
                    }
                    Gauge {
                        label: "CPU"
                        readout: Math.round(cpu.value || 0)
                        value: (cpu.value || 0) / 100
                        tint: root.violet
                        onClicked: sh.run("plasma-systemmonitor")
                    }
                }
            }
        }
        Wing {
            z: -1
            mirrored: true
            x: rightContent.x - 4
            width: rightContent.width + 12 + 4 + scene.trailing
        }
        // divider between the gauges and the bay
        Rectangle {
            visible: scene.trailing > 0
            x: scene.width - 1
            y: scene.wingTop + scene.wingH * 0.25
            width: 1; height: scene.wingH * 0.5
            color: Qt.rgba(0.55, 0.8, 1, 0.16)
        }

        // ---------- the orb in its socket ----------
        MouseArea {
            id: orbArea
            width: scene.socket
            height: width
            x: scene.cx - width / 2
            y: (scene.h - height) / 2
            hoverEnabled: true
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            property bool wasExpanded: false
            onPressed: wasExpanded = root.expanded
            onContainsMouseChanged: if (containsMouse && !root.expanded) root.sound("hover")
            onClicked: mouse => {
                if (mouse.button === Qt.MiddleButton) { root.sound("ask"); martinLink.listen(); return }
                root.expanded = !wasExpanded
            }
            Rectangle {     // socket
                anchors.centerIn: parent
                width: parent.width * 0.86; height: width; radius: width / 2
                color: Qt.rgba(0.02, 0.03, 0.07, 0.95)
                border.width: 1.5
                border.color: Qt.alpha(scene.edge, root.expanded || orbArea.containsMouse ? 0.8 : 0.45 * scene.glow)
                Behavior on border.color { ColorAnimation { duration: 160 } }
            }
            Orb {
                id: orb
                anchors.centerIn: parent
                width: parent.width * 1.12
                height: width
                mode: martinLink.online ? (root.expanded && martinLink.state === "idle" ? "listening" : martinLink.state) : "idle"
                level: martinLink.level
                showHud: true
                sphereScale: 0.52
                scale: orbArea.pressed ? 0.93 : orbArea.containsMouse || root.expanded ? 1.05 : 1
                Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                opacity: !martinLink.docked && martinLink.morphKind === "panel" ? 0 : 1
            }
            PlasmaCore.ToolTipArea {
                anchors.fill: parent
                mainText: "MARTIN"
                subText: root.live ? (martinLink.state === "listening" ? "Listening…" : martinLink.state === "thinking" ? (martinLink.activity || "Thinking…") : "Speaking")
                                   : "Click: apps, search, ask  ·  Middle click: talk"
                location: Plasmoid.location
            }
            Timer { id: anchorDebounce; interval: 400; onTriggered: orbArea.reportAnchor() }
            Timer { interval: 5000; running: true; repeat: true; onTriggered: orbArea.reportAnchor() }
            Connections { target: martinLink; function onOnlineChanged() { if (martinLink.online) anchorDebounce.restart() } }
            onXChanged: anchorDebounce.restart()
            Component.onCompleted: anchorDebounce.restart()
            function reportAnchor() {
                if (!orb.Window.window) return
                const p = orb.mapToItem(null, 0, 0)
                const win = orb.Window.window
                martinLink.reportAnchor({ kind: "panel", x: p.x, y: p.y, w: orb.width, winW: win.width, winH: win.height,
                                          edge: "bottom", sphere: 0.52, hud: true })
            }
        }
        // Live caption: a tag above the socket while MARTIN listens / thinks / speaks.
        // The Island (a capsule over the deck) replaces it when it's running.
        Rectangle {
            visible: opacity > 0
            opacity: root.live && !martinLink.island ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 200 } }
            anchors.horizontalCenter: orbArea.horizontalCenter
            y: 0
            width: Math.min(420, capText.implicitWidth + 24)
            height: 16
            color: Qt.rgba(0.02, 0.03, 0.07, 0.9)
            border.width: 1
            border.color: Qt.alpha(scene.edge, 0.5)
            Text {
                id: capText
                anchors.centerIn: parent
                width: parent.width - 16
                horizontalAlignment: Text.AlignHCenter
                elide: martinLink.state === "speaking" ? Text.ElideLeft : Text.ElideRight
                text: martinLink.state === "listening" ? "“" + (martinLink.partial || "…") + "”"
                    : martinLink.state === "thinking" ? (martinLink.activity || "thinking…")
                    : (martinLink.spoken >= 0 ? martinLink.reply.slice(0, martinLink.spoken) : martinLink.reply)
                font.family: root.display; font.pixelSize: 10
                color: root.ink
            }
        }
    }

    // Right-click menu for apps (native, not clipped by the panel).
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
            text: menu.pinned ? "Unpin from deck" : "Pin to deck"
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
