/*
    The command center: opens from the orb (or `qs ipc call shell commandCenter`).

      ask bar   type to search apps; Enter on a question asks MARTIN out loud; Tab toggles
      index     Pinned (the dock's pins), All apps, categories
      grid      apps; click opens, right click pins/unpins on the dock
      MARTIN    what he is doing, his background jobs (waiting first), attention mode,
                his last answer, quick asks
      footer    you, lock, sleep, power

    A full-screen layer with a soft scrim; the panel rises from the dock in the theme's
    material (the frosted wallpaper, like the dock). Esc or a click outside closes.
*/
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import "martin"

Item {
    id: cc
    property var shell
    property bool open: false
    property bool closingNow: false
    property var targetScreen: null
    function toggle(screen) {
        if (open) { close(); return }
        targetScreen = screen || Quickshell.screens[0]
        open = true
        shell.sound("open")
    }
    function close() { if (!open) return; closingNow = true; open = false; shell.sound("close") }

    LazyLoader {
        active: cc.open || cc.closingNow
        PanelWindow {
            id: win
            screen: cc.targetScreen
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-command-center"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"

            property real t: 0          // 0 closed .. 1 open
            Component.onCompleted: opening.start()
            NumberAnimation { id: opening; target: win; property: "t"; from: 0; to: 1; duration: Theme.slow; easing.type: Easing.OutQuint }
            NumberAnimation { id: closeAnim; target: win; property: "t"; to: 0; duration: Theme.base; easing.type: Easing.InCubic
                              onFinished: cc.closingNow = false }
            Connections { target: cc; function onOpenChanged() { if (!cc.open) { opening.stop(); closeAnim.start() } } }

            Rectangle {             // scrim
                anchors.fill: parent
                color: Qt.rgba(0, 0, 0, Theme.dark ? 0.38 : 0.18)
                opacity: win.t
                MouseArea { anchors.fill: parent; onClicked: cc.close() }
            }
            Panel {
                id: panel
                width: Math.min(1000, win.width - 80)
                height: Math.min(660, win.height - 160)
                anchors.horizontalCenter: parent.horizontalCenter
                y: win.height - height - 100 + (1 - win.t) * 24
                opacity: win.t
                scale: 0.97 + 0.03 * win.t
                transformOrigin: Item.Bottom
                screenW: win.width
                screenH: win.height
                shell: cc.shell
                onCloseRequested: cc.close()
            }
        }
    }

    component Panel: Item {
        id: p
        property var shell
        property real screenW
        property real screenH
        signal closeRequested()
        readonly property var link: shell.link
        readonly property bool online: link && link.online
        readonly property string mName: link ? link.name : "Martin"
        readonly property real rad: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : 26
        focus: true
        Keys.onEscapePressed: p.closeRequested()

        // ---------- material ----------
        RectangularShadow {
            anchors.fill: parent
            radius: p.rad; blur: 60; spread: -10; offset.y: 18
            color: Qt.rgba(0, 0, 0, Theme.dark ? 0.6 : 0.25)
        }
        ClippingRectangle {
            anchors.fill: parent
            radius: p.rad
            color: "transparent"
            Image {
                source: Theme.frost
                width: p.screenW; height: p.screenH
                x: -p.x; y: -p.y
                fillMode: Image.Stretch
            }
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.dark ? Theme.bg : Theme.surface, Theme.dark ? 0.62 : 0.82) }
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; height: 160
                gradient: Gradient {
                    GradientStop { position: 0; color: Theme.a(Theme.accent, Theme.dark ? 0.10 : 0.08) }
                    GradientStop { position: 1; color: "transparent" }
                }
            }
        }
        Rectangle {
            anchors.fill: parent; radius: p.rad; color: "transparent"
            border.width: 1; border.color: Theme.dark ? Qt.rgba(1, 1, 1, 0.11) : Theme.a(Theme.ink, 0.10)
        }
        Rectangle {
            x: p.rad; width: parent.width - 2 * p.rad; height: 1; y: 0.5
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, Theme.dark ? 0.38 : 0.9) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0) }
            }
        }
        MouseArea { anchors.fill: parent }      // clicks inside don't close

        // ---------- state ----------
        property string query: field.text.trim()
        readonly property bool searching: query.length > 0
        readonly property bool looksLikeQuestion: /\?$/.test(query) || query.split(/\s+/).length >= 4
            || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e|play|open the|turn)\b/i.test(query)
        property int rail: -1        // -1 pinned, 0 all, 1.. categories
        property int sel: 0
        readonly property var cats: [["All apps", ""], ["Development", "Development"], ["Internet", "Network"], ["Media", "AudioVideo"],
                                     ["Graphics", "Graphics"], ["Office", "Office"], ["Games", "Game"], ["System", "System"], ["Utilities", "Utility"]]
        readonly property var allApps: DesktopEntries.applications.values.filter(e => !e.noDisplay).sort((a, b) => a.name.localeCompare(b.name))
        function entryFor(launcher) {
            const byId = id => allApps.find(e => e.id === id || e.id === id.replace(/\.desktop$/, ""))
            const m = /^applications:(.+?)(\.desktop)?$/.exec(launcher)
            if (m) return byId(m[1])
            if (launcher === "preferred://browser") return byId("chromium") || allApps.find(e => (e.categories || []).indexOf("WebBrowser") >= 0)
            if (launcher === "preferred://filemanager") return byId("org.kde.dolphin")
            return null
        }
        readonly property var pinned: { allApps; return p.shell.launchers.map(l => p.entryFor(l)).filter((e, i, a) => e && a.indexOf(e) === i) }
        readonly property var content: {
            if (searching) {
                const q = query.toLowerCase()
                const score = e => {
                    const n = e.name.toLowerCase()
                    if (n.startsWith(q)) return 3
                    if (n.indexOf(q) >= 0) return 2
                    const k = ((e.genericName || "") + " " + (e.keywords || []).join(" ") + " " + (e.comment || "")).toLowerCase()
                    return k.indexOf(q) >= 0 ? 1 : 0
                }
                return allApps.map(e => [score(e), e]).filter(x => x[0] > 0).sort((a, b) => b[0] - a[0]).slice(0, 8).map(x => x[1])
            }
            if (rail < 0) return pinned
            const c = cats[rail][1]
            return c ? allApps.filter(e => (e.categories || []).indexOf(c) >= 0) : allApps
        }
        onQueryChanged: { sel = searching && !looksLikeQuestion && content.length ? 1 : 0; p.shell.sound("type") }
        function launch(e) {
            if (!e) return
            p.shell.sound("launch")
            e.execute()
            p.closeRequested()
        }
        function ask(text) {
            if (!text || !p.link) return
            p.shell.sound("ask")
            p.link.send({ cmd: "ask", text: text, speak: true })
            p.closeRequested()
        }
        function activate() {
            if (sel === 0 || !content.length) ask(query)
            else launch(content[sel - 1])
        }
        function togglePin(e) {
            const id = "applications:" + e.id + ".desktop"
            const l = p.shell.launchers.slice()
            const i = l.indexOf(id)
            if (i >= 0) l.splice(i, 1); else l.push(id)
            p.shell.sound("toggle")
            p.shell.saveLaunchers(l)
        }
        function lab(s) { return Theme.label(s) }

        // ---------- layout ----------
        Column {
            anchors.fill: parent
            anchors.margins: 26
            anchors.topMargin: 22
            spacing: 16

            // header
            Item {
                width: parent.width; height: 62
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 4
                    Text {
                        text: p.lab(p.online ? p.mName + " is here" : p.mName + " is resting")
                        font.family: Theme.upper ? Theme.mono : Theme.ui; font.pixelSize: Theme.upper ? 10 : 12
                        font.letterSpacing: Theme.upper ? 2 : 0.2
                        color: Theme.dim
                    }
                    Text {
                        text: {
                            const h = clock.now.getHours()
                            const s = (h < 5 ? "Good night" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening") + ", " + (p.link && p.link.userName ? p.link.userName : Quickshell.env("USER")) + "."
                            return Theme.upper ? s.toUpperCase() : s
                        }
                        font.family: Theme.display
                        font.pixelSize: Theme.id === "solace" ? 34 : 30
                        font.weight: Theme.id === "halo" ? Font.DemiBold : Theme.id === "solace" ? Font.Light : Font.Medium
                        font.letterSpacing: Theme.id === "halo" ? -0.8 : Theme.upper ? 1.5 : -0.3
                        color: Theme.ink
                    }
                }
                Column {
                    id: clock
                    property date now: new Date()
                    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text {
                        anchors.right: parent.right
                        text: Qt.formatTime(clock.now, "hh:mm")
                        font.family: Theme.display; font.pixelSize: 32; font.weight: Font.Light
                        font.features: { "tnum": 1 }
                        color: Theme.ink
                    }
                    Text {
                        anchors.right: parent.right
                        text: p.lab(Qt.formatDate(clock.now, "dddd, d MMMM"))
                        font.family: Theme.ui; font.pixelSize: 12
                        color: Theme.dim
                    }
                }
            }

            // ask bar
            Item {
                id: askBar
                width: parent.width; height: 60
                Rectangle {
                    anchors.fill: parent
                    radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : height / 2
                    color: Theme.dark ? Theme.a(Theme.view, 0.7) : Qt.rgba(1, 1, 1, 0.85)
                    border.width: field.activeFocus ? 1.5 : 1
                    border.color: field.activeFocus ? Theme.a(Theme.accent, 0.75) : Qt.rgba(1, 1, 1, Theme.dark ? 0.10 : 0)
                    Behavior on border.color { ColorAnimation { duration: Theme.base } }
                }
                Orb {
                    width: 84; height: 84; x: -8
                    anchors.verticalCenter: parent.verticalCenter
                    mode: !p.online ? "offline" : p.link.state !== "idle" ? p.link.state : p.searching && p.sel === 0 ? "thinking" : "listening"
                    level: p.link ? p.link.level : 0
                    showHud: false
                    sphereScale: 0.40
                }
                TextInput {
                    id: field
                    anchors.left: parent.left; anchors.leftMargin: 78
                    anchors.right: hint.left; anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    font.family: Theme.id === "solace" ? Theme.display : Theme.ui
                    font.pixelSize: 19
                    color: Theme.ink
                    selectionColor: Theme.a(Theme.select, 0.5)
                    focus: true
                    Component.onCompleted: forceActiveFocus()
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: !field.text
                        text: "Ask " + p.mName + " anything, or find an app…"
                        font: field.font
                        color: Theme.faint
                    }
                    Keys.onPressed: e => {
                        if (e.key === Qt.Key_Escape) { if (field.text) field.text = ""; else p.closeRequested(); e.accepted = true }
                        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { if (p.searching) p.activate(); else if (p.content.length) p.launch(p.content[0]); e.accepted = true }
                        else if (e.key === Qt.Key_Down) { p.sel = Math.min(p.sel + 1, p.content.length); p.shell.sound("select"); e.accepted = true }
                        else if (e.key === Qt.Key_Up) { p.sel = Math.max(0, p.sel - 1); p.shell.sound("select"); e.accepted = true }
                        else if (e.key === Qt.Key_Tab) { p.sel = p.sel === 0 ? Math.min(1, p.content.length) : 0; p.shell.sound("select"); e.accepted = true }
                    }
                }
                Text {
                    id: hint
                    anchors.right: mic.left; anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    visible: p.searching
                    text: p.sel === 0 ? "↵  Ask" : "↵  Open"
                    font.family: Theme.ui; font.pixelSize: 12; font.weight: Font.Medium
                    color: p.sel === 0 ? Theme.accent2 : Theme.accent
                }
                MouseArea {
                    id: mic
                    width: 42; height: 42
                    anchors.right: parent.right; anchors.rightMargin: 9
                    anchors.verticalCenter: parent.verticalCenter
                    hoverEnabled: true
                    onClicked: { p.shell.sound("ask"); if (p.link) p.link.listen(); p.closeRequested() }
                    Rectangle {
                        anchors.fill: parent; radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : width / 2
                        color: mic.containsMouse ? Theme.accent : Theme.a(Theme.ink, 0.07)
                        Behavior on color { ColorAnimation { duration: Theme.fast } }
                    }
                    Text {
                        anchors.centerIn: parent
                        text: "\u{F036C}"; font.family: Theme.glyphs; font.pixelSize: 18
                        color: mic.containsMouse ? Theme.accentInk : Theme.accent
                    }
                }
            }

            // middle
            Row {
                width: parent.width
                height: parent.height - 62 - 60 - 40 - 3 * 16
                spacing: 14

                // index (hidden while searching)
                Column {
                    width: 180
                    spacing: 2
                    opacity: p.searching ? 0.35 : 1
                    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                    Repeater {
                        model: [["Pinned", -1, "\u{F0403}"]].concat(p.cats.map((c, i) => [c[0], i, ["\u{F003B}", "\u{F0169}", "\u{F059F}", "\u{F075A}", "\u{F03D8}", "\u{F0219}", "\u{F0297}", "\u{F0493}", "\u{F1064}"][i]]))
                        delegate: MouseArea {
                            id: ri
                            required property var modelData
                            readonly property bool on: p.rail === modelData[1] && !p.searching
                            width: 180; height: 34
                            hoverEnabled: true
                            onClicked: { field.text = ""; if (p.rail !== modelData[1]) p.shell.sound("select"); p.rail = modelData[1] }
                            Rectangle {
                                anchors.fill: parent
                                radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : 10
                                color: ri.on ? Theme.a(Theme.accent, Theme.dark ? 0.18 : 0.16) : ri.containsMouse ? Theme.a(Theme.ink, 0.06) : "transparent"
                                Behavior on color { ColorAnimation { duration: Theme.fast } }
                            }
                            Text {
                                id: rg
                                x: 12; anchors.verticalCenter: parent.verticalCenter
                                text: ri.modelData[2]; font.family: Theme.glyphs; font.pixelSize: 14
                                color: ri.on ? Theme.accent : Theme.dim
                            }
                            Text {
                                anchors.left: rg.right; anchors.leftMargin: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: p.lab(ri.modelData[0])
                                font.family: Theme.upper ? Theme.mono : Theme.ui; font.pixelSize: Theme.upper ? 10 : 13
                                font.letterSpacing: Theme.upper ? 1.2 : 0
                                color: ri.on ? Theme.ink : Theme.soft
                            }
                        }
                    }
                }

                // grid / results
                Item {
                    width: parent.width - 180 - 270 - 28
                    height: parent.height
                    // Ask row while searching
                    MouseArea {
                        id: askRow
                        visible: p.searching
                        width: parent.width; height: 56
                        hoverEnabled: true
                        onClicked: p.ask(p.query)
                        Rectangle {
                            anchors.fill: parent
                            radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : 14
                            color: p.sel === 0 ? Theme.a(Theme.accent2, 0.18) : askRow.containsMouse ? Theme.a(Theme.ink, 0.06) : Theme.a(Theme.ink, 0.03)
                            border.width: p.sel === 0 ? 1 : 0
                            border.color: Theme.a(Theme.accent2, 0.5)
                        }
                        Text {
                            x: 18; anchors.verticalCenter: parent.verticalCenter
                            width: parent.width - 36; elide: Text.ElideRight
                            text: "Ask " + p.mName + ":  “" + p.query + "”"
                            font.family: Theme.id === "solace" ? Theme.display : Theme.ui; font.pixelSize: 15
                            color: Theme.ink
                        }
                    }
                    GridView {
                        id: grid
                        anchors.fill: parent
                        anchors.topMargin: p.searching ? 66 : 0
                        clip: true
                        model: p.content
                        cellWidth: Math.floor(width / (p.searching ? 1 : 5))
                        cellHeight: p.searching ? 50 : 104
                        boundsBehavior: Flickable.StopAtBounds
                        delegate: MouseArea {
                            id: tile
                            required property var modelData
                            required property int index
                            readonly property bool picked: p.searching && p.sel === index + 1
                            width: grid.cellWidth; height: grid.cellHeight
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            onContainsMouseChanged: if (containsMouse) p.shell.sound("hover")
                            onClicked: m => m.button === Qt.RightButton ? p.togglePin(modelData) : p.launch(modelData)
                            Rectangle {
                                anchors.fill: parent; anchors.margins: 3
                                radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : 16
                                color: tile.picked ? Theme.a(Theme.accent, 0.18) : tile.containsMouse ? Theme.a(Theme.ink, Theme.dark ? 0.07 : 0.05) : "transparent"
                                Behavior on color { ColorAnimation { duration: Theme.fast } }
                            }
                            IconImage {
                                id: ic
                                implicitSize: p.searching ? 30 : 46
                                source: Quickshell.iconPath(tile.modelData.icon, "application-x-executable")
                                x: p.searching ? 16 : (parent.width - width) / 2
                                y: p.searching ? (parent.height - height) / 2 : 16 - (tile.containsMouse ? 3 : 0)
                                scale: tile.pressed ? 0.92 : tile.containsMouse && !p.searching ? 1.08 : 1
                                Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
                                Behavior on y { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                            }
                            Text {
                                x: p.searching ? 62 : 8
                                width: p.searching ? parent.width - 80 : parent.width - 16
                                y: p.searching ? (parent.height - height) / 2 : 72
                                horizontalAlignment: p.searching ? Text.AlignLeft : Text.AlignHCenter
                                elide: Text.ElideRight
                                text: tile.modelData.name + (p.searching && tile.modelData.genericName ? "  ·  " + tile.modelData.genericName : "")
                                font.family: Theme.ui; font.pixelSize: p.searching ? 14 : 12
                                color: tile.containsMouse || tile.picked ? Theme.ink : Theme.soft
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: grid.count === 0
                            text: p.searching ? p.lab("No app matches. Enter asks " + p.mName + ".") : p.lab("Right-click any app to pin it to the dock")
                            font.family: Theme.ui; font.pixelSize: 13
                            color: Theme.faint
                        }
                    }
                }

                // MARTIN
                Rectangle {
                    id: mbox
                    width: 270; height: parent.height
                    radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : 18
                    color: Theme.dark ? Theme.a(Theme.view, 0.45) : Qt.rgba(1, 1, 1, 0.55)
                    border.width: 1; border.color: Qt.rgba(1, 1, 1, Theme.dark ? 0.07 : 0)
                    readonly property var jobs: p.link ? (p.link.jobs || []).filter(j => j.status === "running" || j.status === "queued" || (j.pending || []).length) : []
                    Flickable {
                        anchors.fill: parent; anchors.margins: 16
                        contentHeight: mc.implicitHeight; clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        Column {
                            id: mc
                            width: parent.width
                            spacing: 12
                            Row {
                                spacing: 8
                                Rectangle {
                                    width: 8; height: 8; radius: 4
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: !p.online ? Theme.faint : p.link.state === "thinking" ? Theme.accent2 : p.link.state === "idle" ? Theme.pos : Theme.accent
                                }
                                Text {
                                    text: !p.online ? "Offline" : p.link.state === "idle" ? "Standing by" : p.link.state === "thinking" && p.link.activity ? p.link.activity.slice(0, 28) : p.link.state.charAt(0).toUpperCase() + p.link.state.slice(1)
                                    font.family: Theme.ui; font.pixelSize: 13; font.weight: Font.Medium
                                    color: Theme.ink
                                }
                            }
                            // attention: the autonomy dial in three words
                            Row {
                                spacing: 4
                                visible: p.online
                                Repeater {
                                    model: [["auto", "Auto"], ["engaged", "Listening"], ["quiet", "Quiet"]]
                                    delegate: MouseArea {
                                        id: mb
                                        required property var modelData
                                        readonly property bool on: p.link && p.link.attention && (p.link.attention.mode || "auto") === modelData[0]
                                        width: mt.implicitWidth + 20; height: 26
                                        hoverEnabled: true
                                        onClicked: { p.shell.sound("toggle"); p.link.send({ cmd: "attention", mode: modelData[0] }) }
                                        Rectangle {
                                            anchors.fill: parent; radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : height / 2
                                            color: mb.on ? Theme.a(Theme.accent, 0.22) : mb.containsMouse ? Theme.a(Theme.ink, 0.07) : "transparent"
                                            border.width: 1; border.color: mb.on ? Theme.a(Theme.accent, 0.6) : Theme.a(Theme.ink, 0.12)
                                        }
                                        Text { id: mt; anchors.centerIn: parent; text: mb.modelData[1]; font.family: Theme.ui; font.pixelSize: 11; color: mb.on ? Theme.ink : Theme.dim }
                                    }
                                }
                            }
                            Column {
                                width: parent.width; spacing: 8
                                visible: mbox.jobs.length > 0
                                Text { text: "Working on"; font.family: Theme.ui; font.pixelSize: 11; color: Theme.faint }
                                Repeater {
                                    model: mbox.jobs.slice().sort((a, b) => ((b.pending || []).length > 0) - ((a.pending || []).length > 0)).slice(0, 4)
                                    delegate: Row {
                                        required property var modelData
                                        readonly property bool waits: (modelData.pending || []).length > 0
                                        width: mc.width; spacing: 8
                                        Rectangle { width: 3; height: 32; radius: 1.5; color: parent.waits ? Theme.neu : Theme.accent }
                                        Column {
                                            width: parent.width - 11
                                            Text { width: parent.width; elide: Text.ElideRight; text: modelData.title || "Job"; font.family: Theme.ui; font.pixelSize: 12; color: Theme.ink }
                                            Text {
                                                width: parent.width; elide: Text.ElideRight
                                                text: parent.parent.waits ? (modelData.pending[0].text || "Needs you") : (modelData.activity || (modelData.status === "queued" ? "Queued" : "Working"))
                                                font.family: Theme.ui; font.pixelSize: 10
                                                color: parent.parent.waits ? Theme.neu : Theme.dim
                                            }
                                        }
                                    }
                                }
                            }
                            Column {
                                width: parent.width; spacing: 6
                                visible: p.link && p.link.reply.length > 0
                                Text { text: "Last answer"; font.family: Theme.ui; font.pixelSize: 11; color: Theme.faint }
                                Text {
                                    width: parent.width
                                    text: p.link ? p.link.reply : ""
                                    wrapMode: Text.WordWrap; maximumLineCount: 5; elide: Text.ElideRight
                                    font.family: Theme.id === "solace" ? Theme.display : Theme.ui; font.pixelSize: 12
                                    lineHeight: 1.25
                                    color: Theme.soft
                                }
                            }
                            Rectangle { width: parent.width; height: 1; color: Theme.a(Theme.ink, 0.08) }
                            Repeater {
                                model: ["What's on my plate today?", "Play something I'd like", "Tidy up my Downloads", "Weather tomorrow?", "25-minute focus timer"]
                                delegate: MouseArea {
                                    id: qa
                                    required property string modelData
                                    width: mc.width; height: 32
                                    hoverEnabled: true
                                    onClicked: p.ask(modelData)
                                    Rectangle {
                                        anchors.fill: parent; radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : 10
                                        color: qa.containsMouse ? Theme.a(Theme.accent2, 0.14) : "transparent"
                                    }
                                    Text {
                                        x: 10; anchors.verticalCenter: parent.verticalCenter
                                        width: parent.width - 20; elide: Text.ElideRight
                                        text: modelData
                                        font.family: Theme.ui; font.pixelSize: 12
                                        color: qa.containsMouse ? Theme.ink : Theme.soft
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // footer
            Item {
                width: parent.width; height: 40
                Rectangle { width: parent.width; height: 1; color: Theme.a(Theme.ink, 0.08) }
                Text {
                    anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 4
                    text: "MARTIN OS · " + Theme.name
                    font.family: Theme.ui; font.pixelSize: 11; color: Theme.faint
                }
                Row {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 4
                    spacing: 6
                    Repeater {
                        model: [["\u{F0E09}", "Themes", ["qs", "-p", Quickshell.env("HOME") + "/src/martin/shell", "ipc", "call", "shell", "picker"]],
                                ["\u{F033E}", "Lock", ["loginctl", "lock-session"]],
                                ["\u{F0904}", "Sleep", ["systemctl", "suspend"]],
                                ["\u{F0425}", "Power", ["qdbus6", "org.kde.LogoutPrompt", "/LogoutPrompt", "promptAll"]]]
                        delegate: MouseArea {
                            id: fb
                            required property var modelData
                            width: fr.implicitWidth + 22; height: 32
                            hoverEnabled: true
                            onClicked: { p.shell.sound("press"); p.closeRequested(); Quickshell.execDetached(modelData[2]) }
                            Rectangle {
                                anchors.fill: parent; radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : height / 2
                                color: fb.containsMouse ? Theme.a(fb.modelData[1] === "Power" ? Theme.neg : Theme.ink, 0.12) : "transparent"
                            }
                            Row {
                                id: fr; anchors.centerIn: parent; spacing: 7
                                Text { anchors.verticalCenter: parent.verticalCenter; text: fb.modelData[0]; font.family: Theme.glyphs; font.pixelSize: 14; color: fb.modelData[1] === "Power" ? Theme.neg : Theme.dim }
                                Text { anchors.verticalCenter: parent.verticalCenter; text: fb.modelData[1]; font.family: Theme.ui; font.pixelSize: 12; color: fb.containsMouse ? Theme.ink : Theme.dim }
                            }
                        }
                    }
                }
            }
        }
    }
}
