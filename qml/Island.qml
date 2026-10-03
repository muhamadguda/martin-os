// MARTIN Island: the light way MARTIN talks. A glass capsule grows out of the deck's
// orb for a quick exchange — a live waveform while you speak, the work trace while he
// thinks, the reply karaoke-style while he speaks — and folds back into the orb after.
// When the daemon promotes the exchange to the stage (tools, a long answer, an artifact,
// slow thinking), the Island folds away as the orb rises into the fullscreen overlay.
//
//   qml Island.qml [--demo]      (martin-island.service)
//
// Between exchanges it is MARTIN's peripheral vision (ambient mode): the day's briefing,
// "welcome back", battery, a reminder coming up (ambient.py, via the daemon), what's
// playing (MPRIS, read here), and a live countdown for a reminder/timer due within 30 min.
// Live jobs share the notice shell; answer feedback uses the same click-through chip strip.
// Ambient priority: notice, track flash, final-minute countdown, jobs, longer countdown.
// bin/martin-island forwards MARTIN_WS for isolated previews; the default daemon is unchanged.
//
// Click-through, no keyboard focus: it never gets in the way of what you're doing.
// A layer-shell surface on the bottom edge; the capsule hangs on a tether over the orb.
pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import org.kde.layershell as LS
import org.kde.plasma.private.mpris as Mpris

Window {
    id: win
    width: Screen.width
    height: 420
    color: "transparent"
    title: "martin-island"
    flags: Qt.FramelessWindowHint | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
    visible: false

    LS.Window.layer: LS.Window.LayerTop
    LS.Window.anchors: LS.Window.AnchorBottom | LS.Window.AnchorLeft | LS.Window.AnchorRight
    LS.Window.keyboardInteractivity: LS.Window.KeyboardInteractivityNone
    LS.Window.exclusionZone: -1           // screen-anchored: we place ourselves over the deck's orb
    LS.Window.scope: "martin-island"
    LS.Window.activateOnShow: false

    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"

    MartinLink { id: link; objectName: "islandLink"; role: "island"; demo: Qt.application.arguments.indexOf("--demo") >= 0 }

    // ---- when to show --------------------------------------------------------------------
    // The stage holds the screen: a promoted exchange (presence only counts while active),
    // an artifact on stage, or MARTIN driving an app.
    readonly property bool stageTaken: link.immersive && ((link.active && link.presence === "stage") || !!link.drive || !!link.artifact)
    readonly property bool exchange: link.online && link.active && !stageTaken
    property bool showExchange: false     // the exchange view (stays up a moment after the last word)
    onExchangeChanged: {
        if (exchange) { linger.stop(); if (!showExchange) { wave = []; started = Date.now(); elapsed = 0 } showExchange = true }
        else if (!feedbackVisible) linger.restart()
    }
    // After the last word, keep the answer up a moment, then fold away (or turn into the
    // ambient card if one is waiting). Promoted to the stage: fold at once.
    Timer { id: linger; interval: win.stageTaken ? 0 : 2600; onTriggered: win.showExchange = false }

    readonly property string ambientKind: !link.online || link.active || win.stageTaken || win.showExchange ? ""
        : win.notice ? "notice" : win.mediaFlash ? "media"
        : win.countdown && win.left <= 60 ? "countdown" : win.displayJob ? "job" : win.countdown ? "countdown" : ""
    readonly property bool stageJobs: link.online && stageTaken && liveJobs.length > 0
    readonly property bool wanted: showExchange || ambientKind !== "" || stageJobs
    property real open: 0                 // 0 folded into the orb … 1 fully grown
    Behavior on open { NumberAnimation { duration: win.open < 0.5 ? 520 : 380; easing.type: win.wanted ? Easing.OutBack : Easing.InOutCubic; easing.overshoot: 0.9 } }
    onWantedChanged: { if (wanted) { visible = true; open = 1 } else open = 0 }
    onOpenChanged: if (open <= 0.001 && !wanted) visible = false

    // A stable newest-job target avoids rotating the Cancel control under the pointer.
    readonly property var liveJobs: link.jobs.filter(j => j.status === "queued" || j.status === "running")
        .slice().sort((a, b) => b.created - a.created || String(a.id).localeCompare(String(b.id)))
    readonly property var currentJob: liveJobs.length ? liveJobs[0] : null
    property var displayJob: null
    property string cancelRef: ""
    property string cancellingRef: ""
    onCurrentJobChanged: {
        if (currentJob) { jobGrace.stop(); displayJob = currentJob }
        else jobGrace.restart()
        if (!currentJob || currentJob.id !== cancelRef) cancelRef = ""
        if (!liveJobs.some(j => j.id === cancellingRef)) cancellingRef = ""
    }
    // Jobs and DONE notices arrive separately. Keep the shell open across that small gap.
    Timer { id: jobGrace; interval: 900; onTriggered: win.displayJob = null }
    Timer { id: cancelClock; interval: 3000; onTriggered: win.cancelRef = "" }

    property bool answerPending: false
    property bool feedbackVisible: false
    property string feedbackAck: ""
    Connections {
        target: link
        function onStateReceived() {
            if (link.active) {
                win.answerPending = true
                win.feedbackVisible = false
                win.feedbackAck = ""
                feedbackClock.stop(); ackClock.stop()
            } else if (win.answerPending && link.state === "idle") {
                win.answerPending = false
                if (link.reply && win.showExchange && !win.stageTaken) {
                    linger.stop()
                    win.feedbackVisible = true
                    feedbackClock.restart()
                }
            } else if (!link.online || link.state === "offline") win.endFeedback()
        }
    }
    function endFeedback() {
        feedbackVisible = false; feedbackAck = ""; feedbackClock.stop(); ackClock.stop()
        if (!exchange) linger.restart()
    }
    Connections { target: link; function onOnlineChanged() { if (!link.online) { win.answerPending = false; win.endFeedback() } } }
    onStageTakenChanged: if (stageTaken) { endFeedback(); showExchange = false }
    Timer {
        id: feedbackClock; interval: 8000
        onTriggered: { if (win.chipHover >= 0) restart(); else win.endFeedback() }
    }
    Timer { id: ackClock; interval: 550; onTriggered: win.endFeedback() }

    // ---- ambient: notices from the daemon, one at a time --------------------------------
    property var notice: null
    property var queue: []
    Connections {
        target: link
        function onNoticed(n) {
            if (n.kind === "clip") {        // a newer copy replaces the older card
                win.queue = win.queue.filter(function (q) { return q.kind !== "clip" })
                if (win.notice && win.notice.kind === "clip") { win.notice = n; noticeClock.restart(); return }
            }
            win.queue = win.queue.concat([n]).slice(-4)
            if (!win.notice) win.nextNotice()
        }
    }
    function nextNotice() {
        // a clipboard card that waited out a long exchange is stale by then
        while (queue.length && queue[0].kind === "clip" && Date.now() / 1000 - queue[0].id > 90) queue = queue.slice(1)
        if (!queue.length) { notice = null; return }
        notice = queue[0]; queue = queue.slice(1)
    }
    function dismissNotice() { win.notice = null; gap.restart() }
    Timer {     // a notice's time on screen only counts while it's actually showing (and not hovered)
        id: noticeClock
        interval: (win.notice && win.notice.ttl ? win.notice.ttl : 6) * 1000
        running: win.ambientKind === "notice" && win.open >= 1 && win.chipHover < 0
        onTriggered: win.dismissNotice()
    }
    Timer { id: gap; interval: 450; onTriggered: win.nextNotice() }

    // ---- ambient: what's playing (MPRIS), shown briefly when the track changes ----------
    Mpris.Mpris2Model { id: mpris }
    readonly property var player: mpris.currentPlayer
    readonly property bool playing: player !== null && player.playbackStatus === Mpris.PlaybackStatus.Playing
    readonly property string trackKey: player && playing ? (player.track || "") + "\u0001" + (player.artist || "") : ""
    property string lastTrack: ""
    property bool mediaFlash: false
    onTrackKeyChanged: {
        if (trackKey && trackKey !== lastTrack && player.track) { mediaFlash = true; mediaTimer.restart() }
        if (trackKey) lastTrack = trackKey
    }
    Timer { id: mediaTimer; interval: 6000; onTriggered: win.mediaFlash = false }

    // ---- ambient: countdown to the next reminder/timer within 30 minutes ----------------
    property double nowS: Date.now() / 1000
    Timer {
        interval: 1000; repeat: true; triggeredOnStart: true; running: win.visible || !!link.upcoming
        onTriggered: { win.nowS = Date.now() / 1000; win.elapsed = Math.floor(win.nowS - win.started / 1000) }
    }
    readonly property real left: link.upcoming ? link.upcoming.at - nowS : -1
    readonly property bool countdown: left > 0 && left <= 1800
    // Compact after a few seconds (just the ring and the time); full again in the last minute.
    property bool settledCountdown: false
    readonly property bool compact: ambientKind === "countdown" && settledCountdown && left > 60
    onAmbientKindChanged: {
        settledCountdown = false
        if (ambientKind === "countdown") compactTimer.restart()
        if (ambientKind !== "job") { cancelRef = ""; cancelClock.stop() }
    }
    Timer { id: compactTimer; interval: 8000; onTriggered: win.settledCountdown = true }
    function mmss(t) { t = Math.max(0, Math.round(t)); var m = Math.floor(t / 60), s2 = t % 60; return (m < 10 ? "0" : "") + m + ":" + (s2 < 10 ? "0" : "") + s2 }

    readonly property var kindTint: ({ brief: "#22d3ee", welcome: "#22d3ee", soon: "#fbbf24", battery: "#fb7185",
                                       power: "#34d399", info: "#60a5fa", media: "#34d399", countdown: "#fbbf24",
                                       clip: "#2dd4bf" })
    readonly property string ambientTag: ambientKind === "notice" ? (notice.kind || "info") : ambientKind
    property color edge: showExchange ? t1 : (kindTint[ambientTag] || "#22d3ee")
    Behavior on edge { ColorAnimation { duration: 400 } }
    property double started: 0
    property int elapsed: 0

    // ---- palette: the orb's, so orb, deck and Island agree -------------------------------
    readonly property var tint: ({
        listening: ["#22d3ee", "#2dd4bf", "#a5f3fc"],
        thinking:  ["#a855f7", "#ec4899", "#c4b5fd"],
        speaking:  ["#60a5fa", "#22d3ee", "#a78bfa"],
        idle:      ["#60a5fa", "#22d3ee", "#a78bfa"],
        error:     ["#fb7185", "#f43f5e", "#fda4af"]
    })
    readonly property var t: tint[link.state] || tint.speaking
    property color t1: t[0]; property color t2: t[1]; property color t3: t[2]
    Behavior on t1 { ColorAnimation { duration: 500 } }
    Behavior on t2 { ColorAnimation { duration: 500 } }
    Behavior on t3 { ColorAnimation { duration: 500 } }

    // ---- where the deck's orb is (it reports its anchor in panel-window coordinates) ------
    readonly property var dock: link.docks.panel || null
    readonly property real orbX: dock && dock.winW > 0 ? (Screen.width - dock.winW) / 2 + dock.x + dock.w / 2 : Screen.width / 2
    readonly property real orbW: dock ? dock.w * 0.5 : 60
    // Top of the orb's socket ring, in our coordinates (window = screen bottom strip).
    readonly property real orbTop: dock && dock.winH > 0 ? height - dock.winH + dock.y + dock.w * 0.13 : height - 96
    readonly property real tether: 20

    // ---- demo: a quick exchange, no daemon ---------------------------------------------------
    SequentialAnimation {
        running: link.demo; loops: Animation.Infinite
        ScriptAction { script: { link.immersive = true; link.presence = "island"; link.thoughts = []; link.reply = ""; link.heard = ""; link.partial = ""; link.state = "listening" } }
        PauseAnimation { duration: 500 }
        ScriptAction { script: link.partial = "what's the weather" }
        PauseAnimation { duration: 600 }
        ScriptAction { script: link.partial = "what's the weather like this evening" }
        PauseAnimation { duration: 800 }
        ScriptAction { script: { link.heard = link.partial; link.state = "thinking"; link.activity = "Checking the forecast" } }
        ScriptAction { script: link.thoughts = [{ kind: "tool", text: "martin-web search: weather Amman tonight" }] }
        PauseAnimation { duration: 700 }
        ScriptAction { script: link.thoughts = link.thoughts.concat([{ kind: "result", text: "18°C, clear, light wind from the west" }]) }
        PauseAnimation { duration: 700 }
        ScriptAction { script: { link.reply = "Clear and mild tonight — about eighteen degrees, with a light westerly breeze. A jacket after nine."; link.spoken = 0; link.state = "speaking" } }
        NumberAnimation { target: link; property: "spoken"; from: 0; to: 104; duration: 4200 }
        ScriptAction { script: link.state = "idle" }
        PauseAnimation { duration: 4500 }
    }
    Timer {
        running: link.demo; repeat: true; interval: 40
        onTriggered: link.level = link.state === "listening" ? 0.25 + Math.random() * 0.5
                               : link.state === "speaking" ? 0.2 + Math.random() * 0.45 : 0
    }

    // ---- voice history for the waveform ---------------------------------------------------
    readonly property int bars: 44
    property var wave: []
    property real smooth: 0
    Timer {
        interval: 45; repeat: true
        running: win.visible && (link.state === "listening" || link.state === "speaking")
        onTriggered: {
            win.smooth += (link.level - win.smooth) * 0.5
            var w = win.wave.slice(-(win.bars - 1)); w.push(win.smooth); win.wave = w
        }
    }
    // Quiet job marker. Over a conversation it is a small tab straddling the capsule's top
    // edge (part of the frame, not floating above it); on stage it sits by the orb.
    Item {
        objectName: "jobIndicator"
        visible: link.online && win.liveJobs.length > 0 && (win.showExchange || win.stageTaken)
        width: jobTag.implicitWidth + (win.stageTaken ? 0 : 12); height: 14
        x: win.stageTaken ? win.orbX + 24 : capsule.x + capsule.width - width - 34
        y: win.stageTaken ? win.orbTop - 16 : capsule.y - height / 2
        Rectangle {
            anchors.fill: parent
            visible: !win.stageTaken
            color: "#0d1220"
            border.color: Qt.alpha("#22d3ee", 0.45); border.width: 1
        }
        Text {
            id: jobTag
            anchors.centerIn: parent
            text: "\u{F06A9} " + win.liveJobs.length
            color: "#22d3ee"
            font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 1
            opacity: win.stageTaken ? 0.7 : 0.9
        }
    }
    // ======================================================================================
    Item {
        id: capsule
        // Grown size, then scaled by `open` out of the orb (width first, then height).
        property real fullW: win.showExchange ? 560 : win.compact ? 150 : 460
        readonly property real fullH: (win.showExchange ? content.implicitHeight : amb.implicitHeight) + 30
            + (chipRow.visible ? chipRow.height + 8 : 0)
        Behavior on fullW { enabled: win.open >= 1; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
        readonly property real grow: Math.max(0, Math.min(1, win.open))
        width: win.orbW + (fullW - win.orbW) * Math.min(1, grow * 1.25)
        height: Math.max(0, fullH * Math.max(0, (grow - 0.15) / 0.85))
        Behavior on height { enabled: win.open >= 1; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        x: Math.max(12, Math.min(win.width - width - 12, win.orbX - width / 2))
        y: win.orbTop - win.tether - height
        opacity: Math.min(1, grow * 2)
        visible: grow > 0.001 && !win.stageTaken
        readonly property real ch: 14         // chamfer: the deck's language

        // glass body
        Shape {
            anchors.fill: parent
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                strokeWidth: 1
                strokeColor: Qt.rgba(0.55, 0.8, 1, 0.16)
                fillGradient: LinearGradient {
                    x1: 0; y1: 0; x2: 0; y2: capsule.height
                    GradientStop { position: 0; color: Qt.rgba(0.05, 0.08, 0.15, 0.95) }
                    GradientStop { position: 1; color: Qt.rgba(0.02, 0.03, 0.07, 0.97) }
                }
                startX: capsule.ch; startY: 0
                PathLine { x: capsule.width - capsule.ch; y: 0 }
                PathLine { x: capsule.width; y: capsule.ch }
                PathLine { x: capsule.width; y: capsule.height - capsule.ch }
                PathLine { x: capsule.width - capsule.ch; y: capsule.height }
                PathLine { x: capsule.ch; y: capsule.height }
                PathLine { x: 0; y: capsule.height - capsule.ch }
                PathLine { x: 0; y: capsule.ch }
                PathLine { x: capsule.ch; y: 0 }
            }
            // corner accents in the state colour
            ShapePath {
                strokeWidth: 2; strokeColor: Qt.alpha(win.edge, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
                startX: 0; startY: capsule.ch + 10
                PathLine { x: 0; y: capsule.ch }
                PathLine { x: capsule.ch; y: 0 }
                PathLine { x: capsule.ch + 10; y: 0 }
            }
            ShapePath {
                strokeWidth: 2; strokeColor: Qt.alpha(win.edge, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
                startX: capsule.width; startY: capsule.ch + 10
                PathLine { x: capsule.width; y: capsule.ch }
                PathLine { x: capsule.width - capsule.ch; y: 0 }
                PathLine { x: capsule.width - capsule.ch - 10; y: 0 }
            }
        }
        // top light line, brightest in the middle, breathing with the voice
        Rectangle {
            x: capsule.ch; width: capsule.width - 2 * capsule.ch; height: 1.5
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.alpha(win.edge, 0.0) }
                GradientStop { position: 0.5; color: Qt.alpha(win.showExchange ? win.t3 : win.edge, Math.min(1, 0.55 + win.smooth * 1.2)) }
                GradientStop { position: 1; color: Qt.alpha(win.edge, 0.0) }
            }
        }
        Rectangle {
            visible: win.ambientKind === "job"
            x: capsule.ch + (capsule.width - 2 * capsule.ch - width) * ((Math.floor(win.nowS) % 5) / 4)
            y: capsule.height - 1
            width: 48; height: 1
            color: Qt.alpha(win.edge, 0.45)
            Behavior on x { enabled: win.ambientKind === "job"; NumberAnimation { duration: 350; easing.type: Easing.InOutSine } }
        }
        // tether: a thread of light down to the orb's socket
        Rectangle {
            x: win.orbX - capsule.x - 1
            y: capsule.height
            width: 2; height: win.tether
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(win.edge, 0.9) }
                GradientStop { position: 1; color: Qt.alpha(win.edge, 0.0) }
            }
        }
        Rectangle {
            x: win.orbX - capsule.x - 4; y: capsule.height - 4
            width: 8; height: 8; rotation: 45
            color: "#070a14"; border.width: 1.5; border.color: win.edge
        }

        // ---------------------------------------------------------------------------------
        Column {
            id: content
            x: 22; y: 15
            width: capsule.fullW - 44
            spacing: 9
            visible: win.showExchange
            opacity: Math.max(0, (win.open - 0.55) / 0.45)

            // header: state · elapsed
            Item {
                width: parent.width; height: 12
                Rectangle {
                    id: dot
                    width: 6; height: 6; radius: 3
                    anchors.verticalCenter: parent.verticalCenter
                    color: win.t1
                    SequentialAnimation on opacity {
                        running: win.visible && link.state === "thinking"; loops: Animation.Infinite
                        NumberAnimation { to: 0.25; duration: 420 } NumberAnimation { to: 1; duration: 420 }
                    }
                }
                Text {
                    anchors.left: dot.right; anchors.leftMargin: 8
                    anchors.right: clock.left; anchors.rightMargin: 12
                    anchors.verticalCenter: parent.verticalCenter
                    elide: Text.ElideRight
                    font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 2.5
                    color: Qt.alpha(win.t3, 0.9)
                    text: (link.state === "listening" ? "LISTENING"
                         : link.state === "thinking" ? (link.activity || "THINKING")
                         : link.state === "speaking" ? link.name
                         : link.name).toUpperCase()
                }
                Text {
                    id: clock
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 1.5
                    color: "#5b6478"
                    text: "T+" + (win.elapsed < 10 ? "0" : "") + win.elapsed + "s"
                }
            }

            // waveform (you, then his voice): mirrored bars, newest in the middle
            Item {
                width: parent.width
                height: link.state === "thinking" ? 0 : 26
                visible: height > 0
                clip: true
                Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                Row {
                    anchors.centerIn: parent
                    spacing: 3
                    Repeater {
                        model: win.bars
                        Rectangle {
                            required property int index
                            // centre = newest sample; older samples spread out to both sides
                            readonly property int age: Math.abs(index - (win.bars - 1) / 2) * 2
                            readonly property real v: win.wave.length > age ? win.wave[win.wave.length - 1 - Math.floor(age)] : 0
                            width: 3
                            height: Math.max(2, Math.min(26, 2 + v * 44 * (1 - age / (win.bars * 1.3))))
                            radius: 1.5
                            anchors.verticalCenter: parent.verticalCenter
                            color: Qt.tint(win.t1, Qt.alpha(win.t3, age / win.bars))
                            opacity: 0.35 + 0.65 * (1 - age / win.bars)
                        }
                    }
                }
            }

            // thinking: a light sweeping along a hairline (KITT, not a spinner)
            Item {
                width: parent.width
                height: link.state === "thinking" ? 10 : 0
                visible: height > 0
                clip: true
                Behavior on height { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }
                Rectangle {
                    anchors.verticalCenter: parent.verticalCenter
                    x: parent.width * 0.15; width: parent.width * 0.7; height: 1
                    color: Qt.rgba(0.55, 0.8, 1, 0.12)
                }
                Rectangle {
                    id: sweep
                    anchors.verticalCenter: parent.verticalCenter
                    width: 90; height: 2; radius: 1
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: Qt.alpha(win.t1, 0) }
                        GradientStop { position: 0.5; color: win.t3 }
                        GradientStop { position: 1; color: Qt.alpha(win.t2, 0) }
                    }
                    SequentialAnimation on x {
                        running: win.visible && link.state === "thinking"; loops: Animation.Infinite
                        NumberAnimation { from: content.width * 0.15 - 45; to: content.width * 0.85 - 45; duration: 900; easing.type: Easing.InOutSine }
                        NumberAnimation { from: content.width * 0.85 - 45; to: content.width * 0.15 - 45; duration: 900; easing.type: Easing.InOutSine }
                    }
                }
            }

            // what you said
            Text {
                width: parent.width
                visible: text !== ""
                elide: link.state === "listening" ? Text.ElideLeft : Text.ElideRight
                horizontalAlignment: Text.AlignHCenter
                font.family: win.display; font.pixelSize: 13; font.weight: Font.Light; font.italic: true
                color: Qt.alpha("#e6ecff", link.state === "listening" ? 0.92 : 0.5)
                text: {
                    var s = link.state === "listening" ? link.partial : link.heard
                    return s ? "“" + s.charAt(0).toUpperCase() + s.slice(1) + "”" : (link.state === "listening" ? "Go ahead…" : "")
                }
            }

            // work trace: what the brain is doing
            Column {
                width: parent.width
                spacing: 3
                visible: link.state === "thinking" && link.thoughts.length > 0
                Repeater {
                    model: link.thoughts.slice(-3)
                    Text {
                        required property var modelData
                        required property int index
                        width: parent.width
                        elide: Text.ElideRight
                        horizontalAlignment: Text.AlignHCenter
                        font.family: win.mono; font.pixelSize: 10
                        color: modelData.kind === "tool" ? Qt.alpha(win.t3, 0.95) : modelData.kind === "reasoning" ? "#c4b5fd" : "#8b95ad"
                        opacity: 0.45 + 0.55 * (index + 1) / Math.min(3, link.thoughts.length)
                        text: (modelData.kind === "tool" ? "▸ " : modelData.kind === "result" ? "  ↳ " : "◆ ") + modelData.text
                    }
                }
            }

            // his reply, following the voice; the newest line always in view
            Item {
                id: replyBox
                width: parent.width
                height: Math.min(reply.implicitHeight, 3 * 21)
                visible: reply.text !== ""
                clip: true
                Text {
                    id: reply
                    width: parent.width
                    y: Math.min(0, replyBox.height - implicitHeight)
                    Behavior on y { NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    font.family: win.display; font.pixelSize: 16
                    lineHeight: 1.12
                    color: "#ffffff"
                    property int shown: 0
                    readonly property int target: link.state === "idle" || link.spoken < 0 ? link.reply.length : Math.min(link.spoken, link.reply.length)
                    text: link.reply.slice(0, shown)
                    property string prev: ""
                    Connections {
                        target: link
                        function onReplyChanged() {
                            if (!link.reply.startsWith(reply.prev)) reply.shown = 0
                            reply.prev = link.reply
                        }
                    }
                    Timer {
                        interval: 16; repeat: true
                        running: win.visible && reply.shown < reply.target
                        onTriggered: reply.shown = Math.min(reply.target, reply.shown + Math.max(1, Math.ceil((reply.target - reply.shown) / 4)))
                    }
                }
            }
        }

        // ---------------- ambient card ----------------------------------------------------
        Item {
            id: amb
            x: 20; y: 15
            width: capsule.fullW - 40
            implicitHeight: win.compact ? 44 : Math.max(44, textCol.implicitHeight)
            visible: !win.showExchange
            opacity: reveal * Math.max(0, (win.open - 0.55) / 0.45)
            readonly property color tint: win.edge
            // What to show (kept while folding away, so the card doesn't go blank mid-fold).
            property var n: null
            property string kind: ""
            Connections {
                target: win
                function onAmbientKindChanged() { if (win.ambientKind) amb.refresh() }
                function onNoticeChanged() { if (win.ambientKind === "notice") amb.refresh() }
            }
            property real reveal: 1
            NumberAnimation { id: ambientReveal; target: amb; property: "reveal"; from: 0.55; to: 1; duration: 260 }
            function refresh() {
                if (kind !== win.ambientKind) ambientReveal.restart()
                kind = win.ambientKind; n = win.notice
            }

            readonly property string tag: kind === "job" ? "BACKGROUND · " + Math.max(1, win.liveJobs.length) + (win.liveJobs.length > 1 ? " JOBS" : " JOB")
                : kind === "media" ? "NOW PLAYING"
                : kind === "countdown" ? "COMING UP"
                : !n ? "" : n.kind === "clip" ? "COPIED · " + (n.tag || "")
                : ({ brief: "BRIEFING", welcome: "WELCOME BACK", soon: "REMINDER", job: "BACKGROUND JOB",
                              battery: "POWER", power: "POWER" })[n.kind] || "NOTICE"
            readonly property string title: kind === "job" ? (win.displayJob ? win.displayJob.title : "")
                : kind === "media" ? (win.player ? win.player.track : "")
                : kind === "countdown" ? (link.upcoming ? link.upcoming.text : "") : n ? n.title : ""
            readonly property string body: kind === "job" ? (win.displayJob ? (win.displayJob.pending && win.displayJob.pending.length ? win.displayJob.pending[0].text : win.displayJob.activity) || (win.displayJob.status === "queued" ? "Queued" : "Working") : "")
                : kind === "media" ? (win.player ? (win.player.artist || win.player.identity || "") : "")
                : kind === "countdown" ? "" : n ? (n.sub || "") : ""
            readonly property string meta: kind === "notice" && n ? (n.body || "") : ""
            readonly property string swatch: kind === "notice" && n && n.swatch ? n.swatch : ""
            readonly property var actions: kind === "notice" && n && n.actions ? n.actions : []
            readonly property string glyph: kind === "job" ? "\u{F06A9}" : kind === "countdown" ? "\u{F13AB}" : !n ? "\u{F0387}"
                : n.kind === "clip" ? (n.glyph || "\u{F014C}")
                : ({ brief: "\u{F0599}", welcome: "\u{F0004}", soon: "\u{F0020}", battery: "\u{F008E}", job: "\u{F06A9}",
                     power: "\u{F0084}" })[n.kind] || "\u{F02FC}"

            // badge: album art, or a glyph in a framed square (a progress ring for countdowns)
            Item {
                id: badge
                width: 44; height: 44
                anchors.verticalCenter: parent.verticalCenter
                Rectangle { anchors.fill: parent; color: Qt.alpha(amb.tint, 0.08); border.width: 1; border.color: Qt.alpha(amb.tint, 0.35) }
                Rectangle {     // a copied colour shows itself
                    anchors.fill: parent; anchors.margins: 5
                    visible: amb.swatch !== ""
                    color: amb.swatch || "transparent"
                }
                Image {
                    id: art
                    anchors.fill: parent; anchors.margins: 1
                    visible: amb.kind === "media" && status === Image.Ready
                    source: amb.kind === "media" && win.player ? (win.player.artUrl || "") : ""
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    sourceSize: Qt.size(88, 88)
                }
                Text {
                    anchors.centerIn: parent
                    visible: !art.visible && amb.swatch === ""
                    text: amb.glyph
                    font.family: win.mono; font.pixelSize: 20
                    color: amb.tint
                }
                // countdown ring: drains toward zero over the last 30 minutes
                Shape {
                    anchors.fill: parent
                    visible: amb.kind === "countdown"
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeWidth: 2; strokeColor: amb.tint; fillColor: "transparent"; capStyle: ShapePath.FlatCap
                        PathAngleArc {
                            centerX: 22; centerY: 22; radiusX: 17; radiusY: 17
                            startAngle: -90
                            sweepAngle: 360 * Math.max(0, Math.min(1, win.left / 1800))
                        }
                    }
                }
            }

            Column {
                id: textCol
                visible: !win.compact
                anchors.left: badge.right; anchors.leftMargin: 14
                anchors.right: side.left; anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Text {
                    width: parent.width
                    elide: Text.ElideRight
                    font.family: win.mono; font.pixelSize: 8; font.letterSpacing: 2.5
                    color: Qt.alpha(amb.tint, 0.9)
                    // short details ride in the tag; long ones get their own line below
                    text: amb.tag + (amb.meta && amb.meta.length <= 22 ? "   ·   " + amb.meta : "")
                }
                Text {
                    width: parent.width
                    elide: Text.ElideRight
                    font.family: win.display; font.pixelSize: 15
                    color: "#ffffff"
                    text: amb.title
                }
                Text {
                    width: parent.width
                    visible: amb.meta.length > 22
                    elide: Text.ElideRight
                    font.family: win.mono; font.pixelSize: 9; font.letterSpacing: 1.2
                    color: "#aab4cc"
                    text: amb.meta
                }
                Text {
                    width: parent.width
                    visible: text !== ""
                    elide: Text.ElideRight
                    font.family: win.display; font.pixelSize: 11
                    color: "#8b95ad"
                    text: amb.body
                }

            }

            // right side: countdown readout, media progress, battery level
            Item {
                id: side
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                width: amb.kind === "job" ? 48 : amb.kind === "countdown" ? 64 : amb.kind === "media" || (amb.n && amb.n.value !== null && amb.n.value !== undefined) ? 56 : 0
                height: 30
                Text {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    visible: amb.kind === "countdown" || amb.kind === "job"
                    font.family: win.mono; font.pixelSize: amb.kind === "job" ? 10 : 18; font.weight: Font.Medium
                    color: amb.tint
                    text: amb.kind === "job" ? win.mmss(win.nowS - (win.displayJob ? win.displayJob.started || win.displayJob.created : win.nowS)) : win.mmss(win.left)
                }
                Row {       // segmented bar: media position or battery level
                    id: bar
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    visible: amb.kind === "media" || (amb.kind === "notice" && amb.n && amb.n.value !== null && amb.n.value !== undefined)
                    spacing: 2
                    readonly property real v: amb.kind === "media"
                        ? (win.player && win.player.length > 0 ? win.player.position / win.player.length : 0)
                        : (amb.n && amb.n.value ? amb.n.value : 0)
                    Repeater {
                        model: 8
                        Rectangle {
                            required property int index
                            width: 5; height: 10
                            color: index < Math.round(bar.v * 8) ? amb.tint : Qt.rgba(1, 1, 1, 0.09)
                        }
                    }
                }
            }
        }
            Row {
            id: chipRow
            objectName: "chipRow"
            x: win.showExchange ? (capsule.width - width) / 2 : 78
            y: (win.showExchange ? content.implicitHeight : amb.implicitHeight) + 23
            opacity: win.feedbackAck ? 0.6 : Math.max(0, (win.open - 0.55) / 0.45)
            scale: win.feedbackAck ? 0.94 : 1
            Behavior on scale { NumberAnimation { duration: 180 } }
            Behavior on opacity { NumberAnimation { duration: 180 } }
            visible: win.chipActions.length > 0
            spacing: 6
            Repeater {
                id: chipRep
                model: win.chipActions
                Item {
                    id: chip
                    required property var modelData
                    required property int index
                    readonly property bool hot: win.chipHover === index
                    width: chipText.implicitWidth + 22; height: 24
                    Shape {     // a chamfered chip, like the deck's controls
                        anchors.fill: parent
                        preferredRendererType: Shape.CurveRenderer
                        ShapePath {
                            strokeWidth: 1
                            strokeColor: Qt.alpha(win.edge, chip.hot ? 0.95 : 0.4)
                            fillColor: Qt.alpha(win.edge, chip.hot ? 0.22 : 0.06)
                            startX: 6; startY: 0
                            PathLine { x: chip.width; y: 0 }
                            PathLine { x: chip.width; y: chip.height - 6 }
                            PathLine { x: chip.width - 6; y: chip.height }
                            PathLine { x: 0; y: chip.height }
                            PathLine { x: 0; y: 6 }
                            PathLine { x: 6; y: 0 }
                        }
                    }
                    Text {
                        id: chipText
                        anchors.centerIn: parent
                        font.family: win.mono; font.pixelSize: win.feedbackVisible && !win.feedbackAck ? 11 : 9; font.letterSpacing: 1.5
                        color: chip.hot ? "#ffffff" : Qt.alpha(win.edge, 0.95)
                        text: chip.modelData.id ? chip.modelData.label.toUpperCase() : chip.modelData.label
                    }
                }
            }
        }
    }

    function jobActions(j) {
        var actions = [{ id: "cancel", label: cancellingRef === j.id ? "Cancelling…" : cancelRef === j.id ? "Cancel?" : "Cancel" },
                       { id: "show", label: "Details" }]
        var pending = j.pending || []
        if (pending.length) {
            var p = pending[0]
            if (p.kind === "approval") {
                actions.push({ id: "approve", label: "Approve", item: p.id })
                actions.push({ id: "deny", label: "Deny", item: p.id })
            } else actions.push({ id: "answer", label: "Answer", item: p.id })
        }
        return actions
    }
    // One visual strip and one input surface serve notices, jobs and answer feedback.
    property int chipHover: -1
    readonly property var chipActions: showExchange && feedbackVisible && !link.active && !stageTaken
        ? feedbackAck ? [{ id: "ack", label: "\u2713 THANK YOU" }]
                      : [{ id: "positive", label: "\u{F0513}" }, { id: "negative", label: "\u{F0511}" }]
        : ambientKind === "job" && currentJob
          ? jobActions(currentJob)
        : ambientKind === "notice" && notice && (notice.kind === "clip" || notice.kind === "job" || notice.kind === "job-ask") && amb.actions.length
          ? amb.actions.concat([{ id: "", label: "\u2715" }]) : []
    readonly property bool chipsLive: link.online && open >= 1 && chipActions.length > 0 && !feedbackAck
        && !(ambientKind === "job" && currentJob && cancellingRef === currentJob.id)
    function activateChip(i) {
        if (!chipsLive || i < 0 || i >= chipActions.length) return
        var a = chipActions[i]
        if (showExchange && feedbackVisible) {
            link.send({ cmd: "feedback", kind: a.id })
            feedbackAck = a.id; feedbackClock.stop(); ackClock.restart()
        } else if (ambientKind === "job" && currentJob) {
            if (a.id !== "cancel") {
                link.send({ cmd: "job", action: a.id, ref: currentJob.id, item: a.item || "" })
                return
            }
            if (cancelRef === currentJob.id && cancelClock.running) {
                link.send({ cmd: "job", action: "cancel", ref: cancelRef })
                cancellingRef = cancelRef
                cancelRef = ""; cancelClock.stop()
            } else { cancelRef = currentJob.id; cancelClock.restart() }
        } else if (ambientKind === "notice" && notice) {
            if (a.id) link.send(notice.kind === "clip" ? { cmd: "clip", action: a.id }
                : { cmd: "chip", kind: notice.kind, action: a.id })
            dismissNotice()
        }
    }
    function chipAt(x) {
        for (var i = 0; i < chipRep.count; i++) {
            var c = chipRep.itemAt(i)
            if (c && x >= c.x && x < c.x + c.width) return i
        }
        return -1
    }
    // The visual shell stays click-through; only the visible job card accepts taps.
    Window {
        id: jobHit
        objectName: "jobHit"
        transientParent: null
        color: "transparent"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        visible: link.online && win.open >= 1 && win.ambientKind === "job" && !!win.currentJob
        width: Math.max(1, amb.width); height: Math.max(1, amb.implicitHeight)
        property real mx: 0
        property real mb: 0
        LS.Window.layer: LS.Window.LayerTop
        LS.Window.anchors: LS.Window.AnchorBottom | LS.Window.AnchorLeft
        LS.Window.keyboardInteractivity: LS.Window.KeyboardInteractivityNone
        LS.Window.exclusionZone: -1
        LS.Window.scope: "martin-island-job"
        LS.Window.activateOnShow: false
        LS.Window.margins: Qt.rect(mx, 0, 0, mb)
        function place() {
            var p = amb.mapToItem(null, 0, 0)
            mx = Math.round(p.x); mb = Math.round(win.height - p.y - height)
        }
        onVisibleChanged: if (visible) Qt.callLater(place)
        Timer { interval: 1000; repeat: true; running: jobHit.visible; onTriggered: jobHit.place() }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: if (win.currentJob) link.send({ cmd: "job", action: "show", ref: win.currentJob.id })
        }
    }
    Window {
        id: chipHit
        objectName: "chipHit"
        // A layer surface owns its visibility; parent hide/show must not suppress its input.
        transientParent: null
        color: "transparent"
        flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
        // chipsLive already requires a nonempty model. Row width settles on the next polish;
        // gating visibility on that transient width can strand the input window hidden.
        visible: win.chipsLive
        width: Math.max(1, chipRow.width); height: Math.max(1, chipRow.height)
        property real mx: 0
        property real mb: 0
        LS.Window.layer: LS.Window.LayerTop
        LS.Window.anchors: LS.Window.AnchorBottom | LS.Window.AnchorLeft
        LS.Window.keyboardInteractivity: LS.Window.KeyboardInteractivityNone
        LS.Window.exclusionZone: -1
        LS.Window.scope: "martin-island-chips"
        LS.Window.activateOnShow: false
        // qmllint disable incompatible-type
        LS.Window.margins: Qt.rect(mx, 0, 0, mb)      // LayerShellQt accepts QRectF as QMargins.
        // qmllint enable incompatible-type
        function place() {
            var p = chipRow.mapToItem(null, 0, 0)
            mx = Math.round(p.x); mb = Math.round(win.height - p.y - chipRow.height)
        }
        // Reposition after content/width transitions, then only once a second while live.
        // The body animates independently; no geometry callback runs JS every frame.
        Timer { interval: 1000; repeat: true; running: win.chipsLive; onTriggered: chipHit.place() }
        Timer { id: chipPlace; interval: 400; onTriggered: chipHit.place() }
        Connections { target: win; function onChipActionsChanged() { Qt.callLater(chipHit.place); chipPlace.restart() } }
        onVisibleChanged: { if (!visible) win.chipHover = -1; else Qt.callLater(place) }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: win.chipHover >= 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
            onPositionChanged: (m) => win.chipHover = win.chipAt(m.x)
            onExited: win.chipHover = -1
            onClicked: (m) => win.activateChip(win.chipAt(m.x))
        }
    }
}
