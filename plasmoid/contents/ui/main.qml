// MARTIN widget. On the desktop: the living orb with captions; in a panel: a
// small live orb. Click to talk (click again when done). Scroll = nothing; right
// click for wake word, immersive mode, MARTIN's folder and today's log.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    readonly property bool onDesktop: Plasmoid.formFactor === PlasmaCore.Types.Planar
                                      || Plasmoid.formFactor === PlasmaCore.Types.MediaCenter
    preferredRepresentation: compactRepresentation
    // Never switch to a "full" popup representation; the orb is the whole UI.
    switchWidth: Kirigami.Units.gridUnit * 1000
    switchHeight: Kirigami.Units.gridUnit * 1000
    fullRepresentation: Item {}
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.icon: "audio-input-microphone"
    toolTipMainText: link.name
    toolTipSubText: link.state === "offline" ? "Not running: systemctl --user start martin"
                  : link.wake ? "Say “" + link.name + "”, clap three times, or click to talk" : "Click to talk"

    MartinLink { id: link }

    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: source => disconnectSource(source)
        function run(cmd) { connectSource(cmd) }
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: "Wake word “" + link.name + "”"
            checkable: true
            checked: link.wake
            icon.name: "audio-input-microphone"
            onTriggered: link.setOption("wake_word", checked)
        },
        PlasmaCore.Action {
            text: "Immersive mode"
            checkable: true
            checked: link.immersive
            icon.name: "view-fullscreen"
            onTriggered: link.setOption("immersive", checked)
        },
        PlasmaCore.Action {
            text: "Open " + link.name + "'s folder"
            icon.name: "folder"
            onTriggered: exec.run("xdg-open " + "$HOME/Martin")
        },
        PlasmaCore.Action {
            text: "Brain: " + (link.brain === "codex" ? "Codex \u2192 switch to Claude" : "Claude \u2192 switch to Codex")
            icon.name: "exchange-positions"
            onTriggered: link.send({ cmd: "brain", name: link.brain === "codex" ? "claude" : "codex", speak: true })
        },
        PlasmaCore.Action {
            text: "Restart " + link.name
            icon.name: "view-refresh"
            onTriggered: exec.run("martin restart --all --now")
        },
        PlasmaCore.Action {
            text: "Conversation history\u2026"
            icon.name: "view-history"
            onTriggered: exec.run("martin history today")
        },
        PlasmaCore.Action {
            text: "Show thinking transcript\u2026"
            icon.name: "view-list-text"
            onTriggered: exec.run("konsole -e martin transcript -f")
        },
        PlasmaCore.Action {
            text: "Calibrate microphone\u2026"
            icon.name: "audio-input-microphone"
            onTriggered: exec.run("konsole --hold -e martin calibrate")
        },
        PlasmaCore.Action {
            text: "Today's log"
            icon.name: "view-list-text"
            onTriggered: exec.run("sh -c 'xdg-open \"$HOME/Martin/logs/$(date +%F).jsonl\"'")
        }
    ]

    // Tells MARTIN where an orb sits on screen so the overlay can morph from/to it.
    component Anchor: Item {
        id: anchorRoot
        property Item target
        property string kind
        property real sphere: 0.46
        property bool hud: true
        function report() {
            if (!target || !target.Window.window) return
            var p = target.mapToItem(null, 0, 0)
            var w = target.Window.window
            link.reportAnchor({ kind: kind, x: p.x, y: p.y, w: target.width,
                                winW: w.width, winH: w.height,
                                edge: Plasmoid.location === PlasmaCore.Types.BottomEdge ? "bottom"
                                    : Plasmoid.location === PlasmaCore.Types.TopEdge ? "top"
                                    : Plasmoid.location === PlasmaCore.Types.LeftEdge ? "left"
                                    : Plasmoid.location === PlasmaCore.Types.RightEdge ? "right" : "none",
                                sphere: sphere, hud: hud })
        }
        Timer { id: debounce; interval: 400; onTriggered: anchorRoot.report() }
        Timer { interval: 5000; running: true; repeat: true; onTriggered: anchorRoot.report() }   // survives daemon restarts
        Connections { target: anchorRoot.target; function onXChanged() { debounce.restart() } function onYChanged() { debounce.restart() } function onWidthChanged() { debounce.restart() } }
        Connections { target: link; function onOnlineChanged() { if (link.online) debounce.restart() } }
        Component.onCompleted: debounce.restart()
        Component.onDestruction: link.reportAnchor({ kind: kind, gone: true })
    }

    compactRepresentation: Loader {
        sourceComponent: root.onDesktop ? desktopOrb : panelOrb
        Layout.minimumWidth: item ? item.Layout.minimumWidth : 0
        Layout.minimumHeight: item ? item.Layout.minimumHeight : 0
        Layout.preferredWidth: item ? item.Layout.preferredWidth : 0
        Layout.preferredHeight: item ? item.Layout.preferredHeight : 0
    }

    // ---- panel: a small live orb ------------------------------------------
    Component {
        id: panelOrb
        MouseArea {
            Layout.minimumWidth: Kirigami.Units.iconSizes.medium
            Layout.preferredWidth: Kirigami.Units.iconSizes.medium
            hoverEnabled: true
            onClicked: link.listen()
            Orb {
                id: pOrb
                anchors.centerIn: parent
                width: Math.min(parent.width, parent.height) * 1.25
                height: width
                mode: link.state
                level: link.level
                showHud: false
                showBars: false
                sphereScale: 0.62
                // The overlay borrows this orb for the morph; hide our copy meanwhile.
                opacity: !link.docked && link.morphKind === "panel" ? 0 : 1
                Anchor { target: pOrb; kind: "panel"; sphere: 0.62; hud: false }
                scale: parent.containsMouse ? 1.08 : 1
                Behavior on scale { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
            }
        }
    }

    // ---- desktop: the orb and its captions -----------------------------------
    Component {
        id: desktopOrb
        MouseArea {
            id: area
            Layout.minimumWidth: Kirigami.Units.gridUnit * 10
            Layout.minimumHeight: Kirigami.Units.gridUnit * 12
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            Layout.preferredHeight: Kirigami.Units.gridUnit * 20
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: link.listen()

            Orb {
                id: orb
                width: Math.min(area.width, area.height - captions.height)
                height: width
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.top: parent.top
                mode: link.state
                level: link.level
                opacity: !link.docked && link.morphKind === "desktop" ? 0 : 1
                Anchor { target: orb; kind: "desktop"; sphere: orb.sphereScale; hud: true }
                scale: area.containsMouse && link.state === "idle" ? 1.035 : 1
                Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }
            }

            Column {
                id: captions
                width: parent.width
                opacity: link.docked ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: 250 } }
                anchors.top: orb.bottom
                anchors.topMargin: -orb.height * 0.08
                spacing: Kirigami.Units.smallSpacing

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    font.family: "JetBrainsMono Nerd Font"
                    font.pixelSize: Math.max(9, area.width * 0.032)
                    font.letterSpacing: 3
                    color: Qt.rgba(0.75, 0.85, 1, 0.75)
                    style: Text.Raised; styleColor: "#80000000"
                    text: {
                        switch (link.state) {
                        case "listening": return "LISTENING"
                        case "thinking": return link.activity ? link.activity.toUpperCase().slice(0, 40) : "THINKING"
                        case "speaking": return link.name.toUpperCase() + " \u00B7 " + link.brain.toUpperCase()
                        case "offline": return "OFFLINE"
                        default: return link.wake ? "SAY “" + link.name.toUpperCase() + "”" : "CLICK TO TALK"
                        }
                    }
                }
                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    font.family: "Inter Variable"
                    font.pixelSize: Math.max(11, area.width * 0.048)
                    font.weight: Font.Normal
                    color: "white"
                    style: Text.Raised; styleColor: "#90000000"
                    opacity: text ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 300 } }
                    text: link.state === "listening" ? (link.partial ? "“" + link.partial + "”" : "")
                        : link.state === "thinking" ? (link.heard ? "“" + link.heard + "”" : "")
                        : (link.state === "speaking" && link.spoken >= 0 ? link.reply.slice(0, link.spoken) : link.reply)
                }
            }
        }
    }
}
