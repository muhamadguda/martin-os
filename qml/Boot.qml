// MARTIN boot finale: picks up exactly where the splash (lookandfeel splash/Splash.qml)
// leaves off, at a calmer pace, and lets you in.
//
//   handoff   the first frame is the splash's last one (same backdrop, orb, ring, wordmark,
//             log), so the swap is invisible
//   online    the boot log keeps going; MARTIN greets you by name
//   waiting   the orb follows your pointer and the ring drains: click the orb or press
//             Space to talk to MARTIN, any other key/click (or the timeout) to enter
//   enter     the scene dissolves into the desktop while the orb flies into the deck
//
//   qml Boot.qml [-- --demo]      (martin-boot.service, once per login)
import QtQuick
import QtQuick.Window
import org.kde.layershell as LS
import org.kde.coreaddons as KCoreAddons

Window {
    id: win
    width: Screen.width
    height: Screen.height
    visible: true
    color: "transparent"
    title: "martin-boot"
    flags: Qt.FramelessWindowHint

    LS.Window.layer: LS.Window.LayerOverlay
    LS.Window.anchors: LS.Window.AnchorTop | LS.Window.AnchorBottom | LS.Window.AnchorLeft | LS.Window.AnchorRight
    LS.Window.keyboardInteractivity: phase === "enter" ? LS.Window.KeyboardInteractivityNone : LS.Window.KeyboardInteractivityExclusive
    LS.Window.exclusionZone: -1
    LS.Window.scope: "martin-boot"

    readonly property bool demo: Qt.application.arguments.indexOf("--demo") >= 0
    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color cyan: "#22d3ee"
    readonly property color ink: "#e6ecff"
    readonly property real u: height / 1080
    readonly property url backdropUrl: Qt.resolvedUrl("../identity/lookandfeel/org.martin.os.desktop/contents/splash/images/backdrop.png")

    MartinLink { id: link; demo: win.demo }
    KCoreAddons.KUser { id: kuser }
    readonly property string who: link.userName || (kuser.fullName || "").split(" ")[0] || kuser.loginName || ""

    property string phase: "handoff"         // handoff → online → waiting → enter
    property real wait: 7000                  // ms before entering on its own
    property real waitLeft: 1                 // 1 → 0 while waiting
    property bool wantsTalk: false

    function greeting() {
        var h = new Date().getHours()
        var part = h < 5 ? "Working late" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
        return part + (win.who ? ", " + win.who : "") + "."
    }

    function enter(talk) {
        if (phase === "enter") return
        wantsTalk = talk
        phase = "enter"
        leave.start()
    }

    // Choreography
    Timer { interval: 450; running: true; onTriggered: win.phase = "online" }
    Timer { interval: 2600; running: true; onTriggered: if (win.phase === "online") { win.phase = "waiting"; drain.start() } }
    NumberAnimation { id: drain; target: win; property: "waitLeft"; from: 1; to: 0; duration: win.wait
                      onFinished: win.enter(false) }
    Timer { interval: 16000; running: true; onTriggered: Qt.quit() }       // never stay up

    // ---------------- the scene (fades away on enter) ----------------
    Item {
        id: scene
        anchors.fill: parent
        focus: true
        Keys.onPressed: e => { win.enter(e.key === Qt.Key_Space); e.accepted = true }

        Rectangle { anchors.fill: parent; color: "#05070e"; opacity: scene.bgOpacity }
        property real bgOpacity: 1
        Image {
            anchors.fill: parent
            source: win.backdropUrl
            fillMode: Image.PreserveAspectCrop
            opacity: scene.bgOpacity
            // parallax against the pointer; zoom just enough that a shifted edge never shows
            // (1.0 while centred, so the handoff from the splash stays pixel-identical)
            transform: Translate { x: -pointer.dx * 10 * win.u; y: -pointer.dy * 8 * win.u }
            scale: 1 + 2 * Math.max((Math.abs(pointer.dx) * 10 * win.u + 1) / width,
                                    (Math.abs(pointer.dy) * 8 * win.u + 1) / height)
        }

        MouseArea {
            id: pointer
            anchors.fill: parent
            hoverEnabled: true
            // -1..1 from the centre
            property real dx: containsMouse ? (mouseX - width / 2) / (width / 2) : 0
            property real dy: containsMouse ? (mouseY - height / 2) / (height / 2) : 0
            Behavior on dx { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
            Behavior on dy { NumberAnimation { duration: 400; easing.type: Easing.OutCubic } }
            onClicked: win.enter(false)
        }

        // wordmark (same geometry as the splash)
        Item {
            id: chrome
            anchors.fill: parent
            opacity: win.phase === "enter" ? 0 : 1
            Behavior on opacity { NumberAnimation { duration: 500; easing.type: Easing.InCubic } }

            Row {
                id: word
                anchors.horizontalCenter: parent.horizontalCenter
                y: core.y + core.height + win.height * 0.045
                spacing: win.height * 0.024
                Repeater {
                    model: ["M", "A", "R", "T", "I", "N"]
                    delegate: Text {
                        required property string modelData
                        required property int index
                        text: modelData
                        font.family: win.display; font.weight: Font.Light
                        font.pixelSize: Math.round(win.height * 0.036)
                        color: win.ink
                        // a slow shimmer runs across the letters while waiting
                        opacity: win.phase === "waiting" ? 0.75 + 0.25 * Math.max(0, Math.cos((shimmer.t - index * 0.18) * Math.PI * 2)) : 1
                    }
                }
            }
            QtObject { id: shimmer; property real t: 0 }
            NumberAnimation { target: shimmer; property: "t"; from: 0; to: 1; duration: 2400; loops: Animation.Infinite; running: win.phase === "waiting" }

            Text {
                id: tagline
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: word.bottom
                anchors.topMargin: win.height * 0.012
                text: "AGENTIC  OPERATING  SYSTEM"
                font.family: win.mono; font.pixelSize: Math.round(win.height * 0.0115); font.letterSpacing: win.height * 0.006
                color: Qt.alpha(win.cyan, 0.7)
            }
            // the greeting types itself under the tagline
            Text {
                id: hello
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: tagline.bottom
                anchors.topMargin: win.height * 0.04
                // The daemon picks the line (and says the same one when you enter); the
                // local one only shows if MARTIN isn't up yet.
                property string full: link.greeting || win.greeting()
                onFullChanged: shown = 0
                property int shown: 0
                text: full.slice(0, shown)
                font.family: win.display; font.pixelSize: Math.round(win.height * 0.026); font.weight: Font.Light
                color: win.ink
                Timer { interval: 45; repeat: true; running: win.phase !== "handoff" && hello.shown < hello.full.length
                        onTriggered: hello.shown++ }
            }
            // prompt + draining line
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom
                anchors.bottomMargin: win.height * 0.09
                spacing: 10 * win.u
                opacity: win.phase === "waiting" ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 500 } }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "CLICK OR PRESS ANY KEY TO ENTER      SPACE OR CLICK THE ORB TO TALK"
                    font.family: win.mono; font.pixelSize: Math.round(win.height * 0.0105); font.letterSpacing: win.height * 0.004
                    color: "#7f8aa6"
                }
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 360 * win.u; height: 1
                    color: Qt.rgba(1, 1, 1, 0.08)
                    Rectangle { width: parent.width * win.waitLeft; height: 1; color: win.cyan; anchors.horizontalCenter: parent.horizontalCenter }
                }
            }
            // boot log: the splash's six lines, then MARTIN's own
            Column {
                anchors.left: parent.left
                anchors.bottom: parent.bottom
                anchors.margins: win.height * 0.045
                spacing: win.height * 0.005
                Repeater {
                    model: [
                        "  kernel handoff ............ ok", "  graphics & compositor ..... ok", "  session services .......... ok",
                        "  desktop shell ............. ok", "  agents & voice link ....... ok", "▸ martin online",
                        "  voice ..................... " + (link.online ? "ready" : "waking"),
                        "  memory .................... restored",
                        "  briefing .................. ready"]
                    delegate: Text {
                        id: logLine
                        required property string modelData
                        required property int index
                        visible: index < 6 || win.phase !== "handoff"
                        text: modelData
                        font.family: win.mono; font.pixelSize: Math.round(win.height * 0.0115)
                        color: index === 5 ? win.cyan : Qt.rgba(0.62, 0.68, 0.80, 0.7)
                        opacity: index < 6 ? 1 : 0
                        Component.onCompleted: if (index >= 6) appear.start()
                        SequentialAnimation {
                            id: appear
                            PauseAnimation { duration: 600 + (index - 6) * 520 }
                            NumberAnimation { target: logLine; property: "opacity"; to: 1; duration: 260 }
                        }
                    }
                }
            }
            Text {   // the splash's 100% becomes the clock
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.margins: win.height * 0.045
                text: win.phase === "handoff" ? "100%" : Qt.formatTime(new Date(), "HH:mm")
                font.family: win.mono; font.pixelSize: Math.round(win.height * 0.0115); font.letterSpacing: win.height * 0.003
                color: Qt.rgba(0.62, 0.68, 0.80, 0.7)
            }
        }
    }

    // ---------------- orb + ring (flies into the deck on enter) ----------------
    readonly property real coreW: Math.round(height * 0.30)
    readonly property real homeX: (width - coreW) / 2
    readonly property real homeY: height / 2 - coreW / 2 - height * 0.04
    // Where the deck's orb is (panel-window coordinates, bottom-centred panel).
    readonly property var dock: link.docks.panel || null
    readonly property real deckW: dock ? dock.w : 92
    readonly property real deckX: dock && dock.winW > 0 ? (width - dock.winW) / 2 + dock.x : (width - deckW) / 2
    readonly property real deckY: dock && dock.winH > 0 ? height - dock.winH + dock.y : height - 88
    property real fly: 0                     // 0 home … 1 in the deck

    Item {
        id: core
        width: win.coreW + (win.deckW / 0.42 * 0.52 - win.coreW) * win.fly
        height: width
        // follow the pointer a little while waiting; arc down into the deck on enter
        x: win.homeX + (win.deckX - (width - win.deckW) / 2 - win.homeX) * win.fly + pointer.dx * 18 * win.u * (1 - win.fly)
        y: win.homeY + (win.deckY - (height - win.deckW) / 2 - win.homeY) * (win.fly * win.fly) + pointer.dy * 14 * win.u * (1 - win.fly)

        Orb {
            id: orb
            anchors.fill: parent
            mode: orbHover.containsMouse || win.wantsTalk ? "listening" : "speaking"
            showHud: true
            sphereScale: 0.42
            level: 0.4 + (orbHover.containsMouse ? 0.3 : 0)
            hudFactor: 1 - win.fly
        }
        // progress ring: full at handoff, then drains with the wait
        Item {
            anchors.fill: parent
            opacity: 1 - win.fly * 2
            rotation: pointer.dx * 6
            Repeater {
                model: 72
                delegate: Item {
                    required property int index
                    anchors.fill: parent
                    rotation: index * 5
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        y: core.height * 0.115
                        width: Math.max(1, 2 * win.u)
                        height: (index % 6 === 0 ? 11 : 6) * win.u
                        radius: width / 2
                        readonly property bool lit: win.phase !== "waiting" || index / 72 < win.waitLeft
                        color: lit ? win.cyan : Qt.rgba(1, 1, 1, 0.10)
                        Behavior on color { ColorAnimation { duration: 200 } }
                    }
                }
            }
        }
        MouseArea {
            id: orbHover
            anchors.centerIn: parent
            width: parent.width * 0.5; height: width
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: win.enter(true)
        }
    }

    // ---------------- leaving ----------------
    SequentialAnimation {
        id: leave
        ParallelAnimation {
            NumberAnimation { target: scene; property: "bgOpacity"; to: 0; duration: 900; easing.type: Easing.InOutCubic }
            NumberAnimation { target: win; property: "fly"; to: 1; duration: 1050; easing.type: Easing.InOutCubic }
        }
        ScriptAction { script: link.send({ cmd: "booted", talk: win.wantsTalk }) }
        PauseAnimation { duration: 120 }
        ScriptAction { script: Qt.quit() }
    }
}
