/*
    The Halo: the one persistent thing on a Halo screen. A capsule of liquid glass at the
    bottom that is MARTIN's presence and your single point of intent.

      rest     orb · his sentence (greeting, what's next, what needs you) · time
      live     springs open while he listens / thinks / speaks: his words stream in large
               type over a voice waveform; the wallpaper light rises with him
      intent   Super+Space or a click: one line for everything. Ask him, open an app,
               go to or start a mission, or run a command (lock, quiet, theme…). Empty, it
               offers your frequent apps, the last exchange and quick asks.

    Shape changes are springs (lightly underdamped), so it moves like one living object.
*/
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

PanelWindow {
    id: win
    required property var modelData
    required property var shell
    screen: modelData
    anchors.bottom: true
    implicitWidth: 1000
    implicitHeight: 640
    exclusiveZone: gap + restH + 8
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.namespace: "martin-halo"
    WlrLayershell.keyboardFocus: intent ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    mask: Region { item: cap }

    readonly property int gap: 16
    readonly property int restH: 54
    property bool intent: false
    function openIntent() { if (!intent) { intent = true; win.shell.sound("open"); field.text = ""; field.forceActiveFocus() } }
    function closeIntent() { if (intent) { intent = false; win.shell.sound("close") } }
    readonly property bool live: Brain.live && !intent
    readonly property string mode: intent ? "intent" : live ? "live" : "rest"

    // ---------------- size per mode ----------------
    readonly property real targetW: mode === "intent" ? 760 : mode === "live" ? Math.min(760, Math.max(560, liveText.implicitWidth + 140)) : Math.max(420, restRow.implicitWidth + 40)
    readonly property real targetH: mode === "intent" ? (q ? Math.min(560, restH + 22 + results.contentHeight + (results.count ? 14 : 0)) : restH + brief.implicitHeight + 34)
                                  : mode === "live" ? Math.min(300, restH + 26 + liveText.paintedHeight + 18) : restH
    Item {
        id: cap
        width: wSpring.value
        height: hSpring.value
        x: (win.width - width) / 2
        y: win.height - win.gap - height
        QtObject { id: wSpring; property real value: win.targetW; Behavior on value { SpringAnimation { spring: 3.2; damping: 0.36; epsilon: 0.25 } } }
        QtObject { id: hSpring; property real value: win.targetH; Behavior on value { SpringAnimation { spring: 3.2; damping: 0.40; epsilon: 0.25 } } }
        readonly property real r: Math.min(height / 2, 28)

        Glass {
            anchors.fill: parent
            radius: cap.r
            sx: (win.screen.width - win.width) / 2 + cap.x
            sy: win.screen.height - win.height + cap.y
            screenW: win.screen.width; screenH: win.screen.height
            glow: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
            glowAmount: win.live ? 0.6 + Math.min(0.4, Brain.link.level * 2) : win.intent ? 0.25 : 0
            Behavior on glowAmount { NumberAnimation { duration: 220 } }
            tint: win.intent ? 0.62 : 0.48
        }
        MouseArea {
            anchors.fill: parent
            enabled: !win.intent
            acceptedButtons: Qt.LeftButton | Qt.MiddleButton
            onClicked: m => m.button === Qt.MiddleButton ? Brain.listen() : win.openIntent()
            hoverEnabled: true
            onContainsMouseChanged: if (containsMouse) win.shell.sound("hover")
        }

        // ---------------- the bottom row: always the orb + a line ----------------
        Item {
            id: bottomRow
            anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
            height: win.restH
            OrbSeat {
                id: seat
                x: 7; anchors.verticalCenter: parent.verticalCenter
                size: 40
                onActivated: win.intent ? win.closeIntent() : win.openIntent()
                onTalk: Brain.listen()
            }
            // rest: his sentence
            Row {
                id: restRow
                visible: opacity > 0
                opacity: win.mode === "rest" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                anchors.left: seat.right; anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 14
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: win.restLine
                    font.family: Theme.ui; font.pixelSize: 14
                    color: Brain.waiting.length ? Theme.neu : Theme.ink
                    elide: Text.ElideRight
                    width: Math.min(implicitWidth, 420)
                }
                Rectangle {
                    visible: Brain.jobs.length > 0
                    anchors.verticalCenter: parent.verticalCenter
                    width: jobT.implicitWidth + 22; height: 24; radius: 12
                    color: Theme.a(Brain.waiting.length ? Theme.neu : Theme.accent, 0.16)
                    Row {
                        anchors.centerIn: parent; spacing: 6
                        Rectangle {
                            width: 6; height: 6; radius: 3; anchors.verticalCenter: parent.verticalCenter
                            color: Brain.waiting.length ? Theme.neu : Theme.accent
                            SequentialAnimation on opacity { running: Brain.jobs.length > 0; loops: Animation.Infinite
                                NumberAnimation { to: 0.25; duration: 800; easing.type: Easing.InOutSine }
                                NumberAnimation { to: 1; duration: 800; easing.type: Easing.InOutSine } }
                        }
                        Text { id: jobT; text: Brain.jobs.length + (Brain.jobs.length > 1 ? " working" : " working"); font.family: Theme.ui; font.pixelSize: 11; color: Theme.soft }
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Now.hhmm
                    font.family: Theme.display; font.pixelSize: 14; font.weight: Font.DemiBold
                    font.features: { "tnum": 1 }
                    color: Theme.dim
                }
            }
            // live: header (what state) + waveform
            Row {
                visible: opacity > 0
                opacity: win.mode === "live" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.fast } }
                anchors.left: seat.right; anchors.leftMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 12
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Brain.state === "listening" ? "Listening" : Brain.state === "thinking" ? "Working" : "Speaking"
                    font.family: Theme.ui; font.pixelSize: 12; font.weight: Font.DemiBold; font.letterSpacing: 0.4
                    color: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
                }
                Wave { anchors.verticalCenter: parent.verticalCenter; bars: 34; height: 22; color: Brain.state === "thinking" ? Theme.accent2 : Theme.accent }
            }
            MouseArea {     // stop him
                visible: win.mode === "live"
                anchors.right: parent.right; anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                width: 30; height: 30
                hoverEnabled: true
                onClicked: Brain.cancel()
                Rectangle { anchors.fill: parent; radius: 15; color: parent.containsMouse ? Theme.a(Theme.neg, 0.25) : Theme.a(Theme.ink, 0.08) }
                Rectangle { anchors.centerIn: parent; width: 10; height: 10; radius: 2; color: Theme.ink }
            }
            // intent: the line
            TextInput {
                id: field
                visible: win.intent
                anchors.left: seat.right; anchors.leftMargin: 14
                anchors.right: micBtn.left; anchors.rightMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                font.family: Theme.ui; font.pixelSize: 17
                color: Theme.ink
                selectionColor: Theme.a(Theme.select, 0.5)
                clip: true
                onTextChanged: { results.currentIndex = 0; win.shell.sound("type") }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !field.text
                    text: "Ask, open, or start a mission…"
                    font: field.font; color: Theme.faint
                }
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) { if (field.text) field.text = ""; else win.closeIntent(); e.accepted = true }
                    else if (e.key === Qt.Key_Down || (e.key === Qt.Key_Tab && !(e.modifiers & Qt.ShiftModifier))) { results.decrementCurrentIndex(); win.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Up || e.key === Qt.Key_Backtab) { results.incrementCurrentIndex(); win.shell.sound("select"); e.accepted = true }
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { win.run(results.currentIndex); e.accepted = true }
                }
            }
            MouseArea {
                id: micBtn
                visible: win.intent
                anchors.right: parent.right; anchors.rightMargin: 9
                anchors.verticalCenter: parent.verticalCenter
                width: 36; height: 36
                hoverEnabled: true
                onClicked: { win.closeIntent(); Brain.listen() }
                Rectangle { anchors.fill: parent; radius: 18; color: parent.containsMouse ? Theme.accent : Theme.a(Theme.ink, 0.08); Behavior on color { ColorAnimation { duration: Theme.fast } } }
                Text { anchors.centerIn: parent; text: "\u{F036C}"; font.family: Theme.glyphs; font.pixelSize: 16; color: parent.containsMouse ? Theme.accentInk : Theme.accent }
            }
        }

        // ---------------- live: his words ----------------
        Text {
            id: liveText
            visible: opacity > 0
            opacity: win.mode === "live" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: Theme.base } }
            anchors.left: parent.left; anchors.leftMargin: 24
            anchors.right: parent.right; anchors.rightMargin: 24
            anchors.bottom: bottomRow.top; anchors.bottomMargin: 2
            text: Brain.line
            wrapMode: Text.WordWrap
            maximumLineCount: 6
            elide: Text.ElideLeft
            font.family: Theme.display; font.pixelSize: 19; font.weight: Font.Medium
            lineHeight: 1.18
            color: Theme.ink
        }

        // ---------------- intent: results above the line ----------------
        Brief {
            id: brief
            visible: win.intent && !win.q
            opacity: visible ? 1 : 0
            anchors.left: parent.left; anchors.right: parent.right
            anchors.bottom: bottomRow.top; anchors.bottomMargin: 6
            anchors.leftMargin: 24; anchors.rightMargin: 24
            shell: win.shell
            onDone: win.closeIntent()
            onAsk: t => { win.closeIntent(); win.shell.sound("ask"); Brain.ask(t) }
        }
        ListView {
            id: results
            visible: win.intent && win.q
            anchors.left: parent.left; anchors.right: parent.right
            anchors.bottom: bottomRow.top
            anchors.leftMargin: 10; anchors.rightMargin: 10
            height: Math.min(contentHeight, cap.height - win.restH - 16)
            verticalLayoutDirection: ListView.BottomToTop
            interactive: contentHeight > height
            clip: true
            spacing: 2
            model: win.items
            currentIndex: 0
            highlightMoveDuration: 120
            highlight: Rectangle {
                radius: 14
                color: Theme.a(Theme.accent, 0.16)
                border.width: 1; border.color: Theme.a(Theme.accent, 0.35)
            }
            delegate: IntentRow {
                width: results.width
                item: modelData
                current: ListView.isCurrentItem
                onPicked: win.run(index)
                onHovered: results.currentIndex = index
            }
        }
    }

    // ---------------- what the line says at rest ----------------
    readonly property string restLine: {
        if (Brain.waiting.length) return Brain.waiting[0].title + " needs your OK"
        if (Now.ambient) return Now.ambient
        const nx = Now.next.length ? Now.next[0] : null
        if (nx && nx.mins <= 30) return nx.title + (nx.mins <= 1 ? " now" : " in " + nx.mins + " min")
        if (!Brain.online) return "Martin is resting"
        return "Good " + Now.part + "."
    }

    // ---------------- intent: everything one line can do ----------------
    readonly property string q: field.text.trim()
    readonly property bool question: /\?$/.test(q) || q.split(/\s+/).length >= 4
        || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e|play|write|draft|research|plan|book)\b/i.test(q)
    readonly property var commands: [
        { kind: "cmd", title: "Lock", sub: "Lock the screen", glyph: "\u{F033E}", run: () => win.shell.lock() },
        { kind: "cmd", title: "Quiet mode", sub: "Martin won't speak up for an hour", glyph: "\u{F075F}", run: () => Brain.setMode("quiet") },
        { kind: "cmd", title: "Listening mode", sub: "Keep listening after each reply", glyph: "\u{F036C}", run: () => Brain.setMode("engaged") },
        { kind: "cmd", title: "Change experience", sub: "Halo · Monolith · Solace · Vanguard", glyph: "\u{F0E09}", run: () => win.shell.openPicker() },
        { kind: "cmd", title: "Missions", sub: "See every mission", glyph: "\u{F0570}", run: () => win.shell.openMissions() },
        { kind: "cmd", title: "Sleep", sub: "Suspend", glyph: "\u{F0904}", run: () => Quickshell.execDetached(["systemctl", "suspend"]) },
        { kind: "cmd", title: "Log out", sub: "End the session", glyph: "\u{F0425}", run: () => Quickshell.execDetached(["hyprctl", "dispatch", "exit"]) }]
    readonly property var items: {
        const out = []
        if (!q) {
            Apps.frequent.slice(0, 4).forEach(e => out.push({ kind: "app", title: e.name, sub: e.genericName || "Open", icon: Quickshell.iconPath(e.icon, "application-x-executable"), entry: e }))
            ;["What's on my plate today?", "Summarise my inbox", "Play something I'd like"].forEach(s => out.push({ kind: "ask", title: s, sub: "Ask " + Brain.name, glyph: "\u{F0B79}" }))
            return out
        }
        const ql = q.toLowerCase()
        const apps = Apps.search(q)
        const ms = Missions.list.filter(w => Missions.label(w).toLowerCase().indexOf(ql) >= 0)
        const cmds = commands.filter(c => c.title.toLowerCase().indexOf(ql) >= 0)
        const ask = { kind: "ask", title: q, sub: "Ask " + Brain.name + (Brain.online ? "" : " (resting)"), glyph: "\u{F0B79}" }
        if (question || (!apps.length && !ms.length && !cmds.length)) out.push(ask)
        apps.forEach(e => out.push({ kind: "app", title: e.name, sub: e.genericName || e.comment || "Open", icon: Quickshell.iconPath(e.icon, "application-x-executable"), entry: e }))
        ms.forEach(w => out.push({ kind: "mission", title: Missions.label(w), sub: "Go to mission · " + Missions.windowsOf(w).length + " windows", glyph: "\u{F0570}", ws: w }))
        cmds.forEach(c => out.push(c))
        out.push({ kind: "begin", title: "Start mission “" + q + "”", sub: "A fresh space; " + Brain.name + " can set it up", glyph: "\u{F0415}" })
        if (!(question || (!apps.length && !ms.length && !cmds.length))) out.push(ask)
        return out
    }
    function run(i) {
        const it = items[i]
        if (!it) return
        win.closeIntent()
        if (it.kind === "app") { win.shell.sound("launch"); Apps.launch(it.entry) }
        else if (it.kind === "ask") { win.shell.sound("ask"); Brain.ask(it.title) }
        else if (it.kind === "mission") { win.shell.sound("focus"); Missions.go(it.ws) }
        else if (it.kind === "begin") { win.shell.sound("launch"); Missions.begin(q, q) }
        else if (it.kind === "cmd") { win.shell.sound("press"); it.run() }
    }

    // ---- tell MARTIN where his orb is, so the immersive stage grows out of it ----
    Timer {
        interval: 3000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: {
            const p = seat.mapToItem(null, 0, 0)
            Brain.link.reportAnchor({ kind: "panel", x: (win.screen.width - win.width) / 2 + p.x, y: win.screen.height - win.height + p.y,
                                      w: seat.width, winW: win.screen.width, winH: win.screen.height, edge: "bottom", sphere: 0.54, hud: true })
        }
    }
}
