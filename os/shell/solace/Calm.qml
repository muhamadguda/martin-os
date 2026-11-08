/*
    SOLACE: nothing, until it matters.

    The screen is paper and light. On the desktop itself (under your windows, never over
    them): the time in a big serif, one sentence, the chapter you're in (missions are
    chapters here), and today's interruption budget, because attention is the scarce thing.
    Above your windows there is only a small orb in the corner. When MARTIN speaks, his words
    arrive as a note on warm paper; Super+Space opens a letter to him.
*/
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"
import "../realms"

Scope {
    id: calm
    required property var screen
    required property var shell
    SolaceSheet {screenModel:calm.screen;shell:calm.shell}
    readonly property int interruptions: Stream.events.filter(e => e.kind === "alert" || e.kind === "ask").length
    readonly property int budget: 5
    readonly property string sentence: {
        if (Brain.waiting.length) return Brain.waiting[0].title + " is waiting for your yes."
        if (Now.ambient) return Now.ambient
        const nx = Now.next.length ? Now.next[0] : null
        const quiet = Brain.mode === "quiet" ? " I'll keep quiet." : ""
        if (nx && nx.mins < 60) return nx.title + " in " + nx.mins + " minutes." + quiet
        return ({ morning: "A quiet morning. Nothing needs you.", afternoon: "A calm afternoon. Nothing needs you.",
                  evening: "A gentle evening. Nothing needs you.", night: "It's late. I'm here if you need me." })[Now.part] + quiet
    }

    // ---------------- the desk (under windows) ----------------
    PanelWindow {
        id: desk
        screen: calm.screen
        anchors { bottom: true; left: true }
        margins { left: 64; bottom: 60 }
        implicitWidth: 760; implicitHeight: 330
        exclusiveZone: 0
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Bottom
        WlrLayershell.namespace: "martin-desk"
        mask: Region { item: deskCol }
        Column {
            id: deskCol
            anchors.bottom: parent.bottom
            spacing: 8
            Text {
                text: Theme.label("Chapter · " + Missions.currentName)
                font.family: Theme.ui; font.pixelSize: Theme.font(12); font.weight: Font.DemiBold; font.letterSpacing: 2.4
                font.capitalization: Font.AllUppercase
                color: Theme.dim
                MouseArea { anchors.fill: parent; onClicked: calm.shell.openMissions() }
            }
            Rectangle { width:42;height:1;color:Theme.a(Theme.accent,0.45) }
            Text {
                text: Now.now.getHours() + ":" + Now.pad(Now.now.getMinutes())
                font.family: Theme.display; font.pixelSize: Theme.font(128); font.weight: Font.Light
                font.features: { "lnum": 1, "tnum": 1 }
                color: Theme.ink
                MouseArea { anchors.fill: parent; onClicked: calm.shell.openNow() }
            }
            Text {
                width: 700
                wrapMode: Text.WordWrap
                text: calm.sentence
                font.family: Theme.display; font.pixelSize: Theme.font(24); font.italic: true; font.weight: Font.Light
                color: Theme.soft
            }
            Row {
                spacing: 10
                topPadding: 8
                Repeater {
                    model: calm.budget
                    Rectangle {
                        width: 18; height: 4; radius: 2
                        anchors.verticalCenter: parent.verticalCenter
                        color: index < calm.interruptions ? Theme.accent : Theme.a(Theme.ink, 0.14)
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Math.min(calm.interruptions, 99) + " of " + calm.budget + " interruptions today"
                    font.family: Theme.ui; font.pixelSize: Theme.font(12)
                    color: calm.interruptions > calm.budget ? Theme.neg : Theme.dim
                }
            }
            AgentPresence { shell:calm.shell;quiet:true;maximumWidth:Math.min(520,desk.width) }
        }
    }

    // ---------------- the corner orb (over windows) ----------------
    PanelWindow {
        id: corner
        screen: calm.screen
        anchors { bottom: true; left: true; right: true }
        margins { bottom: 16 }
        implicitHeight: 48
        mask: Region { x:16; y:0; width:54+shelf.width+(captureControl.visible ? captureControl.width+8 : 0); height:48 }
        exclusiveZone: 72
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.namespace: "martin-corner"
        OrbSeat { id: seat; shelfTarget:shelf; originX:0;originY:corner.screen.height-corner.height-16;x:21;anchors.verticalCenter:parent.verticalCenter; size: 38; onActivated:calm.shell.openIntent(); onTalk: { calm.shell.dismiss(); Brain.listen() } }

        CaptureAccessControl {id:captureControl;shell:calm.shell;x:shelf.x+shelf.width+8;anchors.verticalCenter:parent.verticalCenter}
        ShelfControl { id:shelf; shell:calm.shell; x:70; anchors.verticalCenter:parent.verticalCenter }

        Timer {
            interval: 3000; running: true; repeat: true; triggeredOnStart: true
            onTriggered: Brain.link.reportAnchor({ kind: "panel", x: 16 + 5, y: corner.screen.height - 16 - 48 + 5, w: 38,
                                                  winW: corner.screen.width, winH: corner.screen.height, edge: "bottom", sphere: 0.54, hud: false })
        }
    }

    // ---------------- his words, on paper ----------------
    PanelWindow {
        id: note
        screen: calm.screen
        anchors.bottom: true
        margins.bottom: 40
        implicitWidth: 720; implicitHeight: 260
        exclusiveZone: 0
        color: "transparent"
        visible: Brain.live && Brain.line.length > 0 && !letter.open
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "martin-note"
        mask: Region {}
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            width: Math.min(parent.width, words.implicitWidth + 80); height: words.paintedHeight + 64
            RectangularShadow { anchors.fill: parent; radius: 22; blur: 40; offset.y: 12; spread: -6; color: Qt.rgba(0.35, 0.22, 0.14, 0.28) }
            Rectangle { anchors.fill: parent; radius: 22; color: Theme.surface; border.width: 1; border.color: Theme.a(Theme.line,0.12) }
            Rectangle { x:20;y:20;width:2;height:parent.height-40;color:Theme.a(Theme.accent,0.3) }
            Text {
                x: 40; y: 16
                text: Brain.state === "listening" ? "You" : Brain.name
                font.family: Theme.ui; font.pixelSize: Theme.font(11); font.weight: Font.DemiBold; font.letterSpacing: 1.6
                font.capitalization: Font.AllUppercase
                color: Theme.accent
            }
            Text {
                id: words
                x: 40; y: 36
                width: Math.min(implicitWidth, 640)
                wrapMode: Text.WordWrap; maximumLineCount: 4; elide: Text.ElideLeft
                text: Brain.state === "listening" && !Brain.link.partial ? "I'm listening…" : Brain.state === "thinking" && !Brain.link.activity ? "Let me think…" : Brain.line
                font.family: Theme.display; font.pixelSize: Theme.font(22); font.italic: Brain.state !== "speaking"
                lineHeight: 1.2
                color: Theme.ink
            }
        }
    }

    // ---------------- a letter to him ----------------
    Letter { id: letter; screen: calm.screen; shell: calm.shell }
    function closeIntent() { letter.open = false }
    function openIntent() { letter.toggle() }
}
