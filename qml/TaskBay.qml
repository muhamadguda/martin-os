// The task bay: one Island for every task MARTIN has going, in a row above the deck's orb.
//
//   a background job        running (cyan, elapsed, ✕ to cancel), waiting on you (amber, with
//                           Approve / Deny / Answer), then DONE (green, Show) or FAILED (rose)
//   a silent check          the heartbeat's errands; only drawn if one runs longer than a few seconds
//   an alert                what the heartbeat found: a line, buttons that run a request, ✕
//   a mode                  "Quiet until 01:24" / "Listening": tap to end it
//
// Each island keeps to itself: its own state, colour, buttons and lifetime, growing in and
// folding away on its own. The conversation capsule (Island.qml) stays the one place MARTIN
// talks; the bay sits above it while it is open and drops to the orb when it isn't.
//
// The shell is click-through like the rest of the Island. One input window, exactly the size
// of the row, takes hover and taps; each island answers hitAt() for what was under the pointer.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import org.kde.layershell as LS

Item {
    id: bay
    required property var link
    required property var host                 // the Island window: size for margins, fonts
    property real orbX: 0
    property real bottomY: 0                   // where the row's bottom edge sits, in host coordinates
    property real maxW: 1100
    property double nowS: Date.now() / 1000
    property bool allowed: true                // false while the stage holds the screen
    property int hover: -1                     // delegate index under the pointer
    property var hoverPart: null
    property string cancelRef: ""
    property string cancellingRef: ""
    property var dismissed: ({})
    readonly property int count: bayModel.count
    readonly property bool live: allowed && link.online && (count > 0 || tail.running)
    readonly property int rowH: anyChips ? 88 : 60
    property bool anyChips: false
    readonly property int gap: 8
    readonly property int minCardW: 190
    readonly property int maxCards: Math.max(1, Math.min(5, Math.floor((maxW + gap) / (minCardW + gap))))
    readonly property int cardW: Math.max(minCardW, Math.min(340, (maxW - (Math.max(1, count) - 1) * gap) / Math.max(1, count)))

    readonly property var tones: ({ run: "#22d3ee", wait: "#fbbf24", done: "#34d399", fail: "#fb7185",
                                    info: "#60a5fa", warn: "#fbbf24", urgent: "#fb7185", mode: "#a78bfa" })
    readonly property var glyphs: ({ job: "", wait: "\u{F02D7}", done: "\u{F012C}", fail: "\u{F0026}", alert: "\u{F009A}",
                                     check: "\u{F0349}", quiet: "\u{F0F65}", engaged: "\u{F036C}" })

    Timer { id: tail; interval: 450 }
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true; running: bay.live || bay.link.jobs.length > 0 || (bay.link.tasks || []).length > 0
        onTriggered: { bay.nowS = Date.now() / 1000; bay.sync() }
    }
    Connections { target: bay.link; function onJobsChanged() { bay.sync() }
                                    function onTasksChanged() { bay.sync() }
                                    function onAttentionChanged() { bay.sync() } }
    onCountChanged: if (count === 0) tail.restart()
    Connections {       // a daemon that went away takes its tasks with it; nothing stale flashes on reconnect
        target: bay.link
        function onOnlineChanged() { if (!bay.link.online) { bayModel.clear(); bay.anyChips = false } }
    }

    // ---- what the tasks are, from the daemon's jobs / alerts / mode ------------------------
    function mmss(t) { t = Math.max(0, Math.round(t)); var m = Math.floor(t / 60), s = t % 60; return (m < 10 ? "0" : "") + m + ":" + (s < 10 ? "0" : "") + s }
    function ago(t) { var m = Math.max(0, Math.round(t / 60)); return m < 1 ? "now" : m < 60 ? m + " min" : Math.round(m / 60) + " h" }
    function hhmm(ts) { var d = new Date(ts * 1000); return (d.getHours() < 10 ? "0" : "") + d.getHours() + ":" + (d.getMinutes() < 10 ? "0" : "") + d.getMinutes() }

    function build() {
        if (!link.online) return []                 // a daemon that's gone takes its tasks with it
        var out = [], now = nowS, jobs = (link.jobs || []).slice().sort(function (a, b) { return a.created - b.created })
        for (var i = 0; i < jobs.length; i++) {
            var j = jobs[i], kind = j.kind || "job", live = j.status === "queued" || j.status === "running", pend = j.pending || []
            if (kind === "check") {                 // the heartbeat's errands: only if they take a while
                if (j.status === "running" && now - (j.started || j.created) > 6)
                    out.push({ uid: "job:" + j.id, kind: "check", ref: j.id, title: (j.title || "").replace(/^Check: /, ""),
                               line: j.activity || "Checking", tone: "info", glyph: "check", since: j.started || j.created,
                               label: "", chips: "[]", cancellable: false })
                continue
            }
            if (live) {
                var waiting = pend.length > 0, chips = []
                if (waiting) {
                    var p = pend[0]
                    if (p.kind === "approval") chips = [{ id: "approve", label: "Approve", item: p.id }, { id: "deny", label: "Deny", item: p.id }]
                    else chips = [{ id: "answer", label: "Answer", item: p.id }]
                }
                out.push({ uid: "job:" + j.id, kind: "job", ref: j.id, title: j.title, tone: waiting ? "wait" : "run",
                           line: waiting ? p.text : (j.activity || (j.status === "queued" ? "Queued" : "Working")),
                           glyph: waiting ? "wait" : "job", since: j.status === "queued" ? 0 : (j.started || j.created),
                           label: j.status === "queued" ? "QUEUED" : "", chips: JSON.stringify(chips), cancellable: true })
            } else if ((j.status === "done" || j.status === "failed") && j.finished && !dismissed[j.id]
                       && now - j.finished < (j.status === "done" ? 50 : 80)) {
                var ok = j.status === "done", cs = []
                if (ok && j.artifact) cs.push({ id: "result", label: "Show" })
                else cs.push({ id: "details", label: "Details" })
                cs.push({ id: "dismiss", label: "✕" })
                out.push({ uid: "job:" + j.id, kind: "job", ref: j.id, title: j.title, tone: ok ? "done" : "fail",
                           line: ok ? (j.summary || "Finished") : (j.error || "Stopped"), glyph: ok ? "done" : "fail",
                           since: j.finished, label: ok ? "DONE" : "FAILED", chips: JSON.stringify(cs), cancellable: false })
            }
        }
        var al = link.tasks || []
        for (var k = 0; k < al.length; k++) {
            var t = al[k], ac = (t.actions || []).map(function (a) { return { id: a.id || a.label, label: a.label } })
            ac.push({ id: "dismiss", label: "✕" })
            out.push({ uid: "alert:" + t.id, kind: "alert", ref: t.id, title: t.title, line: t.body || "", tone: t.tone || "info",
                       glyph: "alert", since: t.created, label: "", agoLabel: true, chips: JSON.stringify(ac), cancellable: false })
        }
        var mode = link.attention ? link.attention.mode : "auto"
        if (mode === "quiet" || mode === "engaged")
            out.push({ uid: "mode", kind: "mode", ref: mode, tone: "mode", glyph: mode,
                       title: mode === "quiet" ? "Quiet" : "Listening",
                       line: link.attention.until ? (mode === "quiet" ? "Until " : "Staying with you until ") + hhmm(link.attention.until) : "Until you say so",
                       since: 0, label: "", chips: "[]", cancellable: false })
        if (out.length <= maxCards) return out
        // Too many for the width: what needs you stays, then the freshest; the order on screen is kept.
        var rank = { wait: 0, urgent: 0, fail: 1, done: 2, warn: 2, run: 3, info: 3, mode: 4 }
        var keep = out.map(function (e, i) { return { e: e, i: i } })
            .sort(function (a, b) { return (rank[a.e.tone] - rank[b.e.tone]) || (b.i - a.i) })
            .slice(0, maxCards).sort(function (a, b) { return a.i - b.i })
        return keep.map(function (k) { return k.e })
    }

    // Keep the ListModel in step without rebuilding it, so islands animate instead of flickering.
    readonly property var roles: ["kind", "ref", "title", "line", "tone", "glyph", "since", "label", "chips", "cancellable", "agoLabel"]
    function sync() {
        var want = build(), have = {}
        for (var i = bayModel.count - 1; i >= 0; i--) {
            var id = bayModel.get(i).uid, still = false
            for (var q = 0; q < want.length; q++) if (want[q].uid === id) { still = true; break }
            if (!still) bayModel.remove(i)
        }
        for (var n = 0; n < bayModel.count; n++) have[bayModel.get(n).uid] = n
        var chips = false
        for (var w = 0; w < want.length; w++) {
            var e = want[w]
            e.agoLabel = !!e.agoLabel
            if (JSON.parse(e.chips).length) chips = true
            if (have[e.uid] === undefined) bayModel.insert(Math.min(w, bayModel.count), e)
            else {
                var cur = bayModel.get(have[e.uid])
                for (var r = 0; r < roles.length; r++) if (cur[roles[r]] !== e[roles[r]]) bayModel.setProperty(have[e.uid], roles[r], e[roles[r]])
            }
        }
        anyChips = chips
        if (cancelRef && !want.some(function (x) { return x.ref === cancelRef })) cancelRef = ""
        if (cancellingRef && !want.some(function (x) { return x.ref === cancellingRef })) cancellingRef = ""
    }
    ListModel { id: bayModel }

    // ---- the row ----------------------------------------------------------------------
    ListView {
        id: row
        objectName: "bayRow"
        orientation: ListView.Horizontal
        interactive: false
        spacing: bay.gap
        model: bayModel
        visible: bay.live
        height: bay.rowH
        width: Math.min(bay.maxW, Math.max(1, contentWidth))
        x: Math.max(12, Math.min(bay.host.width - width - 12, bay.orbX - width / 2))
        y: bay.bottomY - height
        Behavior on y { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
        Behavior on x { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
        Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
        add: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; from: 0; to: 1; duration: 280 }
                NumberAnimation { property: "scale"; from: 0.82; to: 1; duration: 380; easing.type: Easing.OutBack; easing.overshoot: 1.1 }
            }
        }
        remove: Transition {
            ParallelAnimation {
                NumberAnimation { property: "opacity"; to: 0; duration: 240 }
                NumberAnimation { property: "scale"; to: 0.86; duration: 240; easing.type: Easing.InCubic }
            }
        }
        displaced: Transition { NumberAnimation { properties: "x,y"; duration: 300; easing.type: Easing.OutCubic } }

        delegate: Item {
            id: card
            required property int index
            required property string uid
            required property string kind
            required property string ref
            required property string title
            required property string line
            required property string tone
            required property string glyph
            required property real since
            required property string label
            required property string chips
            required property bool cancellable
            required property bool agoLabel
            readonly property var chipList: JSON.parse(chips)
            readonly property color tint: bay.tones[tone] || "#22d3ee"
            readonly property bool hot: bay.hover === index
            readonly property bool running: kind === "job" && (tone === "run")
            readonly property bool cancelling: bay.cancellingRef === ref && kind === "job"
            readonly property bool confirmCancel: bay.cancelRef === ref && kind === "job"
            width: bay.cardW; height: bay.rowH
            readonly property real ch: 10
            readonly property real pad: chipList.length ? 13 : (height - 34) / 2     // centred when there's no button row
            transformOrigin: Item.Bottom

            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                ShapePath {
                    strokeWidth: 1
                    strokeColor: Qt.alpha(card.tint, card.hot ? 0.55 : 0.2)
                    fillGradient: LinearGradient {
                        x1: 0; y1: 0; x2: 0; y2: card.height
                        GradientStop { position: 0; color: Qt.rgba(0.05, 0.08, 0.15, 0.95) }
                        GradientStop { position: 1; color: Qt.rgba(0.02, 0.03, 0.07, 0.97) }
                    }
                    startX: card.ch; startY: 0
                    PathLine { x: card.width - card.ch; y: 0 }
                    PathLine { x: card.width; y: card.ch }
                    PathLine { x: card.width; y: card.height - card.ch }
                    PathLine { x: card.width - card.ch; y: card.height }
                    PathLine { x: card.ch; y: card.height }
                    PathLine { x: 0; y: card.height - card.ch }
                    PathLine { x: 0; y: card.ch }
                    PathLine { x: card.ch; y: 0 }
                }
                ShapePath {         // corner accents in the task's colour
                    strokeWidth: 2; strokeColor: Qt.alpha(card.tint, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
                    startX: 0; startY: card.ch + 8
                    PathLine { x: 0; y: card.ch }
                    PathLine { x: card.ch; y: 0 }
                    PathLine { x: card.ch + 8; y: 0 }
                }
                ShapePath {
                    strokeWidth: 2; strokeColor: Qt.alpha(card.tint, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
                    startX: card.width; startY: card.height - card.ch - 8
                    PathLine { x: card.width; y: card.height - card.ch }
                    PathLine { x: card.width - card.ch; y: card.height }
                    PathLine { x: card.width - card.ch - 8; y: card.height }
                }
            }
            Rectangle {             // top light line
                x: card.ch; width: card.width - 2 * card.ch; height: 1.5
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: Qt.alpha(card.tint, 0) }
                    GradientStop { position: 0.5; color: Qt.alpha(card.tint, card.hot ? 0.9 : 0.55) }
                    GradientStop { position: 1; color: Qt.alpha(card.tint, 0) }
                }
            }
            Rectangle {             // a running task's light, pacing along the bottom edge
                visible: card.running || card.kind === "check"
                y: card.height - 1; height: 1; width: 44
                color: Qt.alpha(card.tint, 0.5)
                SequentialAnimation on x {
                    running: card.visible && (card.running || card.kind === "check"); loops: Animation.Infinite
                    NumberAnimation { from: card.ch; to: card.width - card.ch - 44; duration: 1500; easing.type: Easing.InOutSine }
                    NumberAnimation { from: card.width - card.ch - 44; to: card.ch; duration: 1500; easing.type: Easing.InOutSine }
                }
            }

            // badge
            Item {
                id: badge
                x: 12; y: card.pad; width: 34; height: 34
                Rectangle { anchors.fill: parent; color: Qt.alpha(card.tint, 0.08); border.width: 1; border.color: Qt.alpha(card.tint, 0.35) }
                Row {               // three dots passing the light along: a job at work
                    anchors.centerIn: parent; spacing: 4
                    visible: card.glyph === "job"
                    Repeater {
                        model: 3
                        Rectangle {
                            id: dot
                            required property int index
                            width: 5; height: 5; radius: 2.5; color: card.tint
                            SequentialAnimation on opacity {
                                running: card.visible && card.glyph === "job"; loops: Animation.Infinite
                                PauseAnimation { duration: dot.index * 160 }
                                NumberAnimation { from: 0.25; to: 1; duration: 320 }
                                NumberAnimation { from: 1; to: 0.25; duration: 320 }
                                PauseAnimation { duration: (2 - dot.index) * 160 }
                            }
                        }
                    }
                }
                Text {
                    anchors.centerIn: parent
                    visible: card.glyph !== "job"
                    text: bay.glyphs[card.glyph] || ""
                    font.family: bay.host.mono; font.pixelSize: 17
                    color: card.tint
                }
            }

            Column {
                id: textCol
                x: 56; y: card.pad - 1
                width: card.width - 56 - rightCol.width - 18
                spacing: 2
                Text {
                    width: parent.width; elide: Text.ElideRight
                    font.family: bay.host.display; font.pixelSize: 13; font.weight: Font.Medium
                    color: "#ffffff"; text: card.title
                }
                Text {
                    width: parent.width; elide: Text.ElideRight
                    font.family: bay.host.display; font.pixelSize: 11
                    color: card.tone === "wait" ? "#fde68a" : "#8b95ad"
                    text: card.line
                }
            }
            Item {
                id: rightCol
                x: card.width - width - 12; y: card.pad - 1
                width: card.cancellable ? 62 : (rightText.implicitWidth > 0 ? rightText.implicitWidth : 0)
                height: 18
                Text {
                    id: rightText
                    anchors.right: parent.right; anchors.rightMargin: card.cancellable ? 24 : 0
                    anchors.verticalCenter: parent.verticalCenter
                    font.family: bay.host.mono; font.pixelSize: 10; font.letterSpacing: 1
                    color: Qt.alpha(card.tint, 0.95)
                    text: card.label !== "" ? card.label
                        : card.agoLabel ? bay.ago(bay.nowS - card.since)
                        : card.since > 0 && card.kind !== "mode" ? bay.mmss(bay.nowS - card.since) : ""
                }
                Text {              // ✕ on a running job: tap twice to cancel
                    visible: card.cancellable
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    font.family: bay.host.mono; font.pixelSize: card.confirmCancel ? 9 : 12; font.letterSpacing: 0.5
                    color: card.confirmCancel || (card.hot && bay.hoverPart && bay.hoverPart.t === "cancel") ? "#fb7185" : "#5b6478"
                    text: card.cancelling ? "…" : card.confirmCancel ? "CANCEL?" : "✕"
                }
            }

            Row {
                id: chipRow
                x: 12; y: 58
                spacing: 6
                visible: card.chipList.length > 0
                Repeater {
                    id: chipRep
                    model: card.chipList
                    Item {
                        id: chip
                        required property var modelData
                        required property int index
                        readonly property bool on: card.hot && bay.hoverPart && bay.hoverPart.t === "chip" && bay.hoverPart.i === index
                        readonly property bool danger: modelData.id === "deny"
                        width: Math.max(26, chipText.implicitWidth + 20); height: 22
                        Shape {
                            anchors.fill: parent
                            preferredRendererType: Shape.CurveRenderer
                            ShapePath {
                                strokeWidth: 1
                                strokeColor: Qt.alpha(chip.danger ? "#fb7185" : card.tint, chip.on ? 0.95 : 0.4)
                                fillColor: Qt.alpha(chip.danger ? "#fb7185" : card.tint, chip.on ? 0.22 : 0.06)
                                startX: 5; startY: 0
                                PathLine { x: chip.width; y: 0 }
                                PathLine { x: chip.width; y: chip.height - 5 }
                                PathLine { x: chip.width - 5; y: chip.height }
                                PathLine { x: 0; y: chip.height }
                                PathLine { x: 0; y: 5 }
                                PathLine { x: 5; y: 0 }
                            }
                        }
                        Text {
                            id: chipText
                            anchors.centerIn: parent
                            font.family: bay.host.mono; font.pixelSize: 9; font.letterSpacing: 1.4
                            color: chip.on ? "#ffffff" : Qt.alpha(chip.danger ? "#fb7185" : card.tint, 0.95)
                            text: chip.modelData.label.toUpperCase()
                        }
                    }
                }
            }

            function chipCenter(i) {
                var c = chipRep.itemAt(i)
                if (!c) return null
                var p = c.mapToItem(card, 0, 0)
                return { x: p.x + c.width / 2, y: p.y + c.height / 2 }
            }
            // What is under (px, py), in this island's own coordinates.
            function hitAt(px, py) {
                if (cancellable && px >= width - 36 && px < width - 6 && py >= 8 && py < 34) return { t: "cancel" }
                if (chipRow.visible) {
                    for (var i = 0; i < chipRep.count; i++) {
                        var c = chipRep.itemAt(i)
                        if (!c) continue
                        var p = c.mapToItem(card, 0, 0)
                        if (px >= p.x - 3 && px < p.x + c.width + 3 && py >= p.y - 4 && py < p.y + c.height + 4) return { t: "chip", i: i, chip: card.chipList[i] }
                    }
                }
                return { t: "body" }
            }
        }
    }

    // ---- what a tap does -----------------------------------------------------------------
    function entry(i) { return i >= 0 && i < bayModel.count ? bayModel.get(i) : null }
    function activate(i, part) {
        var e = entry(i), d = row.itemAtIndex(i)
        if (!e || !part || !d) return
        var chips = JSON.parse(e.chips)
        if (e.kind === "job") {
            if (part.t === "cancel") {
                if (cancelRef === e.ref && cancelClock.running) {
                    link.send({ cmd: "job", action: "cancel", ref: e.ref })
                    cancellingRef = e.ref; cancelRef = ""; cancelClock.stop()
                } else { cancelRef = e.ref; cancelClock.restart() }
                return
            }
            if (part.t === "chip") {
                var c = part.chip
                if (c.id === "dismiss") { var m = Object.assign({}, dismissed); m[e.ref] = true; dismissed = m; sync() }
                else if (c.id === "result") link.send({ cmd: "chip", kind: "job", action: "show:" + e.ref })
                else if (c.id === "details") link.send({ cmd: "job", action: "show", ref: e.ref })
                else link.send({ cmd: "job", action: c.id, ref: e.ref, item: c.item || "" })
                return
            }
            if (e.tone === "done" && chips.some(function (x) { return x.id === "result" })) link.send({ cmd: "chip", kind: "job", action: "show:" + e.ref })
            else link.send({ cmd: "job", action: "show", ref: e.ref })
        } else if (e.kind === "alert") {
            if (part.t === "chip") link.send({ cmd: "task", id: e.ref, action: part.chip.id })
        } else if (e.kind === "mode") {
            link.send({ cmd: "attention", mode: "auto" })
        } else if (e.kind === "check") {
            link.send({ cmd: "job", action: "show", ref: e.ref })
        }
    }
    Timer { id: cancelClock; interval: 3000; onTriggered: bay.cancelRef = "" }

    // Where to tap (in the input window) to hit a part of island i: for the offscreen tests.
    function probe(i, part, chip) {
        var d = row.itemAtIndex(i)
        if (!d) return { ok: false }
        var lx = d.width / 2, ly = 14
        if (part === "cancel") { lx = d.width - 20; ly = 20 }
        else if (part === "chip") { var c = d.chipCenter(chip); if (!c) return { ok: false }; lx = c.x; ly = c.y }
        return { ok: true, x: Math.round(d.x - row.contentX + lx), y: Math.round(d.y + ly) }
    }
    function pick(x, y) {          // pointer in the input window -> { i, part }
        var cx = x + row.contentX, d = row.itemAt(cx, y + row.contentY)
        if (!d) return { i: -1, part: null }
        return { i: d.index, part: d.hitAt(cx - d.x, y - d.y) }
    }

    // One input surface for the whole row; everything around it stays click-through.
    Window {
        id: hit
        objectName: "bayHit"
        transientParent: null
        color: "transparent"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        visible: bay.live && row.width > 1 && bay.count > 0
        width: Math.max(1, row.width); height: Math.max(1, row.height)
        property real mx: 0
        property real mb: 0
        LS.Window.layer: LS.Window.LayerTop
        LS.Window.anchors: LS.Window.AnchorBottom | LS.Window.AnchorLeft
        LS.Window.keyboardInteractivity: LS.Window.KeyboardInteractivityNone
        LS.Window.exclusionZone: -1
        LS.Window.scope: "martin-island-bay"
        LS.Window.activateOnShow: false
        // qmllint disable incompatible-type
        LS.Window.margins: Qt.rect(mx, 0, 0, mb)
        // qmllint enable incompatible-type
        function place() {
            var p = row.mapToItem(null, 0, 0)
            mx = Math.round(p.x); mb = Math.round(bay.host.height - p.y - row.height)
        }
        onVisibleChanged: { if (visible) Qt.callLater(place); else { bay.hover = -1; bay.hoverPart = null } }
        Timer { interval: 500; repeat: true; running: hit.visible; onTriggered: hit.place() }
        Connections { target: row; function onWidthChanged() { Qt.callLater(hit.place) } function onXChanged() { Qt.callLater(hit.place) }
                                   function onYChanged() { Qt.callLater(hit.place) } }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: bay.hover >= 0 && bay.hoverPart && bay.hoverPart.t !== "body" ? Qt.PointingHandCursor : Qt.ArrowCursor
            onPositionChanged: (m) => { var h = bay.pick(m.x, m.y); bay.hover = h.i; bay.hoverPart = h.part }
            onExited: { bay.hover = -1; bay.hoverPart = null }
            onClicked: (m) => { var h = bay.pick(m.x, m.y); bay.activate(h.i, h.part) }
        }
    }
}
