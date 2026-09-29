// MARTIN Island: the light way MARTIN talks. A glass capsule grows out of the deck's
// orb for a quick exchange — a live waveform while you speak, the work trace while he
// thinks, the reply karaoke-style while he speaks — and folds back into the orb after.
// When the daemon promotes the exchange to the stage (tools, a long answer, an artifact,
// slow thinking), the Island folds away as the orb rises into the fullscreen overlay.
//
//   qml Island.qml [--demo]      (martin-island.service)
//
// Click-through, no keyboard focus: it never gets in the way of what you're doing.
// A layer-shell surface on the bottom edge; the capsule hangs on a tether over the orb.
import QtQuick
import QtQuick.Window
import QtQuick.Shapes
import org.kde.layershell as LS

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

    MartinLink { id: link; role: "island"; demo: Qt.application.arguments.indexOf("--demo") >= 0 }

    // ---- when to show --------------------------------------------------------------------
    readonly property bool stageTaken: link.immersive && (link.presence === "stage" || link.drive || link.artifact)
    readonly property bool wanted: link.online && link.active && !stageTaken
    property real open: 0                 // 0 folded into the orb … 1 fully grown
    Behavior on open { NumberAnimation { duration: win.open < 0.5 ? 520 : 380; easing.type: win.wanted ? Easing.OutBack : Easing.InOutCubic; easing.overshoot: 0.9 } }
    onWantedChanged: {
        if (wanted) { linger.stop(); if (!visible) { wave = []; started = Date.now() } visible = true; open = 1 }
        else linger.restart()
    }
    // After the last word, keep the answer up a moment, then fold away. Promoted to the
    // stage: fold at once, the orb is already flying.
    Timer { id: linger; interval: win.stageTaken ? 0 : 2600; onTriggered: win.open = 0 }
    onOpenChanged: if (open <= 0.001 && !wanted) visible = false
    property double started: 0
    property int elapsed: 0
    Timer { interval: 250; repeat: true; running: win.visible; onTriggered: win.elapsed = Math.floor((Date.now() - win.started) / 1000) }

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
    // ======================================================================================
    Item {
        id: capsule
        // Grown size, then scaled by `open` out of the orb (width first, then height).
        readonly property real fullW: 560
        readonly property real fullH: content.implicitHeight + 30
        readonly property real grow: Math.max(0, Math.min(1, win.open))
        width: win.orbW + (fullW - win.orbW) * Math.min(1, grow * 1.25)
        height: Math.max(0, fullH * Math.max(0, (grow - 0.15) / 0.85))
        Behavior on height { enabled: win.open >= 1; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
        x: Math.max(12, Math.min(win.width - width - 12, win.orbX - width / 2))
        y: win.orbTop - win.tether - height
        opacity: Math.min(1, grow * 2)
        visible: grow > 0.001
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
                strokeWidth: 2; strokeColor: Qt.alpha(win.t1, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
                startX: 0; startY: capsule.ch + 10
                PathLine { x: 0; y: capsule.ch }
                PathLine { x: capsule.ch; y: 0 }
                PathLine { x: capsule.ch + 10; y: 0 }
            }
            ShapePath {
                strokeWidth: 2; strokeColor: Qt.alpha(win.t1, 0.85); fillColor: "transparent"; capStyle: ShapePath.FlatCap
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
                GradientStop { position: 0; color: Qt.alpha(win.t1, 0.0) }
                GradientStop { position: 0.5; color: Qt.alpha(win.t3, Math.min(1, 0.55 + win.smooth * 1.2)) }
                GradientStop { position: 1; color: Qt.alpha(win.t1, 0.0) }
            }
        }
        // tether: a thread of light down to the orb's socket
        Rectangle {
            x: win.orbX - capsule.x - 1
            y: capsule.height
            width: 2; height: win.tether
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(win.t3, 0.9) }
                GradientStop { position: 1; color: Qt.alpha(win.t1, 0.0) }
            }
        }
        Rectangle {
            x: win.orbX - capsule.x - 4; y: capsule.height - 4
            width: 8; height: 8; rotation: 45
            color: "#070a14"; border.width: 1.5; border.color: win.t3
        }

        // ---------------------------------------------------------------------------------
        Column {
            id: content
            x: 22; y: 15
            width: capsule.fullW - 44
            spacing: 9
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
    }
}
