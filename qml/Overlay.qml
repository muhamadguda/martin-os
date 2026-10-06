// MARTIN immersive mode: while MARTIN listens, thinks or speaks, the screen dims
// behind a large orb, the edges glow, and the conversation is captioned live.
// Esc or a click anywhere cancels. Runs as martin-overlay.service.
import QtQuick
import QtQuick.Window
import QtCore

Window {
    id: win
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
    title: link.name

    readonly property bool artifactMode: link.artifact !== null && link.artifact !== undefined
    readonly property bool driveMode: link.drive !== null && link.drive !== undefined && !artifactMode
    readonly property bool docked: artifactMode || driveMode   // orb on the left, something on stage right
    // Adaptive presence: quick exchanges stay in the Island (Island.qml, over the deck);
    // the stage opens only once the daemon promotes the exchange (tools, long answer, …).
    readonly property bool wanted: link.immersive && ((link.active && (link.presence === "stage" || driveMode)) || artifactMode)
    property real reveal: 0            // 0..1 fade for scrim, glow and captions
    property real flight: 0            // 0 = orb docked in its widget, 1 = centre stage
    property real side: docked ? 1 : 0   // 0 = orb centre stage, 1 = orb left, panel right
    Behavior on side { NumberAnimation { duration: 950; easing.type: Easing.InOutCubic } }
    // Panel reveal: only after the orb has (almost) finished moving aside and landed.
    readonly property real panelShow: Math.max(0, Math.min(1, (side - 0.72) / 0.28)) * Math.max(0, Math.min(1, (flight - 0.85) / 0.15))

    // Where the orb lives when it isn't fullscreen: the desktop widget if there is
    // one, else the panel orb. Panel coordinates are window-local, so offset them.
    // With an app in front of the desktop widget (link.entry === "drop") the orb comes
    // from above the screen instead ("sky"): it drops in with a little bounce.
    // The deck's orb (panel) is the usual source: the orb rises out of its socket.
    readonly property var liveDock: {
        if (link.entry !== "drop" && link.docks.desktop) {
            var a = link.docks.desktop
            return { kind: "desktop", x: a.x, y: a.y, w: a.w, sphere: a.sphere, hud: a.hud }
        }
        var p = link.docks.panel
        if (p && p.winW > 0 && p.winH > 0) {
            // Panel coordinates are local to the panel window: centred on the bottom edge.
            return { kind: "panel", x: (Screen.width - p.winW) / 2 + p.x, y: Screen.height - p.winH + p.y,
                     w: p.w, sphere: p.sphere || 0.52, hud: p.hud !== false }
        }
        var sw = Math.min(Screen.height * 0.56, Screen.width * 0.5)
        return { kind: "sky", x: (Screen.width - sw) / 2, y: -sw * 1.15, w: sw, sphere: 0.46, hud: true }
    }
    // Frozen when the orb leaves, so it returns the way it came even if windows change.
    property var dock: liveDock
    readonly property bool dropEntry: dock !== null && dock.kind === "sky"
    function lerp(a, b, t) { return a + (b - a) * t }
    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"

    MartinLink {
        id: link
        demo: Qt.application.arguments.indexOf("--demo") >= 0
        // (Re)started while nothing is on screen: make sure the widget owns its orb.
        onOnlineChanged: if (online && !win.visible) setDocked(true)
    }

    // --demo: walk through a conversation without the daemon (for design work).
    SequentialAnimation {
        running: link.demo
        ScriptAction { script: { link.immersive = true; link.state = "listening"; link.partial = "" } }
        PauseAnimation { duration: 400 }
        ScriptAction { script: link.partial = "what's on my calendar" }
        PauseAnimation { duration: 500 }
        ScriptAction { script: link.partial = "what's on my calendar tomorrow morning" }
        PauseAnimation { duration: 700 }
        ScriptAction { script: { link.heard = "what's on my calendar tomorrow morning"; link.state = "thinking"; link.activity = "Bash: Checking calendar" } }
        PauseAnimation { duration: 1600 }
        ScriptAction { script: { link.reply = "You have a design review at ten, then lunch with Sara at one. Shall I set a reminder for the review?"; link.state = "speaking" } }
    }
    Timer {   // fake voice level in demo
        running: link.demo; repeat: true; interval: 40
        onTriggered: link.level = link.state === "listening" ? 0.35 + Math.random() * 0.4
                               : link.state === "speaking" ? 0.3 + Math.random() * 0.5 : 0
    }

    // Palette mirrors the orb so glow, captions and orb agree.
    readonly property var tint: ({
        listening: ["#22d3ee", "#2dd4bf", "#a5f3fc"],
        thinking:  ["#a855f7", "#ec4899", "#6366f1"],
        speaking:  ["#60a5fa", "#22d3ee", "#a78bfa"],
        error:     ["#fb7185", "#f43f5e", "#fda4af"]
    })
    readonly property var t: tint[link.state] || tint.speaking
    property color t1: t[0]; property color t2: t[1]; property color t3: t[2]
    Behavior on t1 { ColorAnimation { duration: 600 } }
    Behavior on t2 { ColorAnimation { duration: 600 } }
    Behavior on t3 { ColorAnimation { duration: 600 } }

    onWantedChanged: {
        if (wanted) {
            hideTimer.stop()
            if (!visible) {
                win.dock = win.liveDock          // decide the entrance now, then keep it
                win.flight = 0
                win.showFullScreen()
            }
            fadeOut.stop()
            // Morph: take the orb from its widget (ours is the real one until we fly back).
            // Drop: the widget keeps its orb; ours falls in from above.
            link.setDocked(false, win.dock.kind === "sky" ? "" : win.dock.kind)
            fadeIn.restart()
            win.requestActivate()
        } else {
            hideTimer.restart()
        }
    }
    Timer { id: hideTimer; interval: 1600; onTriggered: fadeOut.restart() }
    ParallelAnimation {
        id: fadeIn
        NumberAnimation { target: win; property: "reveal"; to: 1; duration: 480; easing.type: Easing.OutCubic }
        NumberAnimation { target: win; property: "flight"; to: 1; duration: win.dropEntry ? 950 : 820
                          easing.type: win.dropEntry ? Easing.OutBack : Easing.OutQuint; easing.overshoot: 1.1 }
    }
    SequentialAnimation {
        id: fadeOut
        ParallelAnimation {
            NumberAnimation { target: win; property: "reveal"; to: 0; duration: 520; easing.type: Easing.InOutCubic }
            NumberAnimation { target: win; property: "flight"; to: 0; duration: win.dropEntry ? 650 : 760
                              easing.type: win.dropEntry ? Easing.InBack : Easing.InOutCubic }
        }
        ScriptAction { script: if (!win.wanted) { link.setDocked(true); win.hide(); win.dock = Qt.binding(() => win.liveDock) } }
    }

    Item {
        id: root
        anchors.fill: parent
        opacity: win.reveal
        focus: true
        Keys.onEscapePressed: win.artifactMode ? link.send({ cmd: "artifact_close" }) : link.cancel()
        Keys.onSpacePressed: link.listen()

        // Scrim: the desktop recedes to a faint silhouette; darker toward the edges.
        Rectangle { anchors.fill: parent; color: "#e0070912" }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0.0; color: "#70000000" }
                GradientStop { position: 0.25; color: "#00000000" }
                GradientStop { position: 0.75; color: "#00000000" }
                GradientStop { position: 1.0; color: "#70000000" }
            }
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#60000000" }
                GradientStop { position: 0.3; color: "#00000000" }
                GradientStop { position: 0.7; color: "#00000000" }
                GradientStop { position: 1.0; color: "#80000000" }
            }
        }

        MouseArea { anchors.fill: parent; onClicked: win.artifactMode ? link.send({ cmd: "artifact_close" }) : link.cancel() }

        ShaderEffect {
            anchors.fill: parent
            fragmentShader: Qt.resolvedUrl("edge.frag.qsb")
            property real time: orb.clock
            property real level: orb.smoothLevel
            property real aspect: width / Math.max(1, height)
            property real strength: 0.85
            property color c1: win.t1
            property color c2: win.t2
            property color c3: win.t3
        }

        // Status line: tiny monospace HUD label above the orb.
        Text {
            id: status
            anchors.horizontalCenter: stage.horizontalCenter
            anchors.bottom: stage.top
            anchors.bottomMargin: -stage.height * 0.06
            font.family: win.mono
            font.pixelSize: Math.max(11, win.height * 0.012)
            font.letterSpacing: 4
            color: Qt.alpha(win.t3, 0.8)
            text: {
                var s = link.state === "listening" ? "LISTENING"
                      : link.state === "thinking" ? (link.activity ? link.activity.toUpperCase() : "THINKING")
                      : link.state === "speaking" ? link.name.toUpperCase() : ""
                return s.length > 60 ? s.slice(0, 57) + "…" : s
            }
            Behavior on text { SequentialAnimation {
                NumberAnimation { target: status; property: "opacity"; to: 0; duration: 120 }
                PropertyAction {}
                NumberAnimation { target: status; property: "opacity"; to: 1; duration: 200 }
            } }
        }

        // Live thought feed: what the brain is doing right now (full log: martin transcript -f).
        Column {
            id: feed
            anchors.horizontalCenter: stage.horizontalCenter
            anchors.bottom: status.top
            anchors.bottomMargin: 10
            width: win.docked ? win.width * 0.34 : Math.min(win.width * 0.5, 820)
            spacing: 4
            opacity: link.state === "thinking" ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 400 } }
            Repeater {
                model: link.thoughts
                Text {
                    required property var modelData
                    required property int index
                    width: feed.width
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    font.family: win.mono
                    font.pixelSize: Math.max(10, win.height * 0.0105)
                    color: modelData.kind === "tool" ? Qt.alpha(win.t3, 0.9)
                         : modelData.kind === "reasoning" ? Qt.alpha("#d8b4fe", 0.8) : Qt.alpha("#aab4cc", 0.75)
                    opacity: 0.35 + 0.65 * (index + 1) / Math.max(1, link.thoughts.length)
                    text: (modelData.kind === "tool" ? "\u25B8 " : modelData.kind === "result" ? "  \u21B3 " : modelData.kind === "reasoning" ? "\u25C6 " : "\u25CF ") + modelData.text
                }
            }
        }

        // Where the orb sits at centre stage; captions hang off this, not the moving orb.
        Item {
            id: stage
            // With an artifact on screen the orb steps aside to the left third. One
            // progress value (win.side) drives both the orb and the panel, so they never
            // overlap: the orb moves first, the panel appears only once it has cleared.
            readonly property real centreW: Math.min(win.height * 0.56, win.width * 0.5)
            readonly property real sideW: Math.min(win.height * 0.40, win.width * 0.27)
            width: win.lerp(centreW, sideW, win.side)
            height: width
            x: win.lerp((win.width - centreW) / 2, win.width * 0.2 - sideW / 2, win.side)
            y: win.lerp(win.height / 2 - centreW / 2 - win.height * 0.07, win.height * 0.40 - sideW / 2, win.side)
        }

        // What you said: live partial while listening, final transcript after.
        Text {
            id: you
            width: win.docked ? win.width * 0.34 : Math.min(win.width * 0.62, 1100)
            anchors.horizontalCenter: stage.horizontalCenter
            anchors.top: stage.bottom
            anchors.topMargin: -stage.height * 0.04
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            maximumLineCount: 2
            elide: Text.ElideRight
            font.family: win.display
            font.pixelSize: Math.max(16, win.height * 0.022)
            font.weight: Font.Light
            color: Qt.alpha("#e6ecff", link.state === "listening" ? 0.92 : 0.55)
            text: {
                var s = link.state === "listening" ? link.partial : link.heard
                return s ? "“" + s.charAt(0).toUpperCase() + s.slice(1) + "”" : (link.state === "listening" ? "Go ahead…" : "")
            }
            Behavior on color { ColorAnimation { duration: 300 } }
        }

        // MARTIN's reply in a fixed "karaoke" window: long replies scroll up instead of
        // running off the screen; the newest spoken line is always visible.
        Item {
            id: answerBox
            width: win.docked ? win.width * 0.32 : Math.min(win.width * 0.58, 1000)
            height: Math.min(answer.implicitHeight, win.height * (win.docked ? 0.30 : 0.22))
            anchors.horizontalCenter: stage.horizontalCenter
            anchors.top: you.bottom
            anchors.topMargin: win.height * 0.022
            clip: true
            // (Not bound to answer.visible: a child's visibility includes its parent's,
            // which made this a loop and hid the captions entirely.)
            visible: link.state === "speaking" || (link.state === "idle" && link.reply !== "")
        Text {
            id: answer
            property int shown: 0
            width: parent.width
            y: Math.min(0, parent.height - implicitHeight)
            Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            font.family: win.display
            font.pixelSize: Math.max(20, win.height * 0.03)
            font.weight: Font.Normal
            lineHeight: 1.15
            color: "#ffffff"
            style: Text.Raised
            styleColor: Qt.alpha(win.t1, 0.35)
            // Follow the voice: the daemon reports how much of the reply is audible.
            text: link.reply.slice(0, shown)
            // A streamed reply grows; only start over when it's a different reply.
            property string prev: ""
            Connections {
                target: link
                function onReplyChanged() {
                    if (!link.reply.startsWith(answer.prev)) answer.shown = 0
                    answer.prev = link.reply
                }
            }
            // Ease toward the spoken position so words appear smoothly, never ahead of the voice.
            Timer {
                interval: 16; repeat: true
                running: answer.visible && answer.shown < answer.target
                onTriggered: answer.shown = Math.min(answer.target, answer.shown + Math.max(1, Math.ceil((answer.target - answer.shown) / 4)))
            }
            readonly property int target: link.state === "idle" || link.spoken < 0 ? link.reply.length : Math.min(link.spoken, link.reply.length)
        }

        }

        // The artifact: MARTIN's rich answer, sliding in on the right.
        ArtifactView {
            id: artView
            property var held: null            // keep content while it fades out
            // Always a clear gap from the orb's final place (orb item includes its HUD + glow).
            x: Math.max(win.width * 0.40, win.width * 0.2 + stage.sideW / 2 + 48)
            width: win.width - x - win.width * 0.045
            // Size to the content (no dead glass), centred; long answers scroll inside.
            height: Math.min(win.height * 0.88, Math.max(win.height * 0.32, naturalHeight))
            y: (win.height - height) / 2
            Behavior on height { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }
            artifact: held
            choice: link.choice
            botName: link.name
            accent: win.t1
            accent2: win.t3
            opacity: win.panelShow
            visible: opacity > 0.01
            transform: Translate { x: (1 - win.panelShow) * 70 }
            onChosen: i => link.send({ cmd: "choose", index: i })
            Connections {
                target: link
                function onArtifactChanged() { if (link.artifact) artView.held = link.artifact }
                function onScrollRequested(dir) { artView.scrollBy(dir) }
                function onPinRequested(id) {
                    var path = StandardPaths.writableLocation(StandardPaths.HomeLocation).toString().replace("file://", "")
                               + "/Martin/artifacts/" + id + "/thumb.png"
                    artView.grabToImage(function(r) { r.saveToFile(path); link.send({ cmd: "pinned", id: id, thumb: path }) },
                                        Qt.size(512, Math.round(512 * artView.height / artView.width)))
                }
            }
        }

        // Hint strip
        Text {
            anchors.horizontalCenter: win.driveMode ? stage.horizontalCenter : parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: win.height * 0.05
            font.family: win.mono
            font.pixelSize: Math.max(10, win.height * 0.0105)
            font.letterSpacing: 3
            color: "#5b6478"
            visible: !win.artifactMode || link.state === "thinking"     // the panel has its own hints
            text: win.driveMode ? "DRIVING  " + (link.drive.app || "").toUpperCase() + "      ESC  STOP" : link.state === "thinking" ? "ESC  STOP      OR SAY \u201C" + link.name.toUpperCase() + "\u201D" : win.artifactMode ? "ESC  CLOSE      SAY \u201CPIN IT\u201D  TO KEEP IT" : "ESC  CANCEL      SPACE  " + (link.state === "listening" ? "DONE" : "SPEAK")
        }
    }

    // The orb itself: never fades, it flies. Starts exactly on top of the widget's
    // orb (same size, same sphere scale, same wall-clock animation) and grows to
    // centre stage; on the way out it lands back in the widget before we hide.
    Orb {
        id: orb
        themeColors: link.realmColors
        readonly property real dx: win.dock ? win.dock.x : stage.x
        readonly property real dy: win.dock ? win.dock.y : stage.y
        readonly property real dw: win.dock ? win.dock.w : stage.width
        x: win.lerp(dx, stage.x, win.flight)
        y: win.lerp(dy, stage.y, win.flight)
        width: win.lerp(dw, stage.width, win.flight)
        height: width
        mode: link.state === "offline" ? "offline" : (link.state === "idle" ? "idle" : link.state)
        level: link.level
        sphereScale: win.lerp(win.dock ? win.dock.sphere : 0.46, 0.46, win.flight)
        hudFactor: win.dock && !win.dock.hud ? win.flight : 1
        opacity: win.dock ? 1 : win.reveal
    }
}
