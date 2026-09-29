/*
    MARTIN OS start menu. In the panel: MARTIN's living orb (it shows his real state).
    Click it, or press Meta: the command center rises from the orb (Launcher.qml).

    Data comes from Plasma's Kicker models (favourites, recent + all apps, categories,
    KRunner search), so everything Plasma knows about is here; the interface is ours.
*/
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.private.kicker as Kicker

PlasmoidItem {
    id: root

    Plasmoid.icon: "start-here-kde"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    toolTipMainText: "MARTIN"
    toolTipSubText: "Apps, search, and ask " + martinLink.name
    hideOnWindowDeactivate: true

    MartinLink { id: martinLink }

    // Rows: Recent Applications, All Applications, then each category (flattened).
    // Favourites (pinned) live in KActivities stats, like Kickoff's.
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
    // First run with no favourites at all: pin a sensible set.
    Timer {
        id: seedTimer
        interval: 1500
        onTriggered: {
            const fav = appsRoot.favoritesModel
            if (Plasmoid.configuration.favoritesSeeded || !fav) return
            if (fav.count === 0) {
                ["org.kde.dolphin.desktop", "org.kde.konsole.desktop", "chromium.desktop",
                 "org.kde.kate.desktop", "systemsettings.desktop", "org.kde.spectacle.desktop",
                 "org.kde.discover.desktop", "spotify.desktop"].forEach(id => fav.addFavorite("applications:" + id, -1))
            }
            Plasmoid.configuration.favoritesSeeded = true
        }
    }
    // Search: every enabled KRunner plugin, merged and ranked (like KRunner itself).
    Kicker.RunnerModel {
        id: runnerModel
        appletInterface: root
        favoritesModel: appsRoot.favoritesModel
        mergeResults: true
    }

    function ask(text) {
        if (!text) return
        martinLink.send({ cmd: "ask", text: text, speak: true })
        root.expanded = false
    }
    function talk() {
        martinLink.listen()
        root.expanded = false
    }

    // ---- panel: the orb -------------------------------------------------------------
    compactRepresentation: MouseArea {
        id: button
        readonly property real orbCell: Math.max(Kirigami.Units.iconSizes.medium, parent ? parent.height : 0)
        // Live strip: grows out of the orb while MARTIN listens, thinks or speaks.
        readonly property bool live: martinLink.online && ["listening", "thinking", "speaking"].indexOf(martinLink.state) >= 0
        property real strip: live ? 320 : 0
        Behavior on strip { NumberAnimation { duration: 420; easing.type: Easing.OutQuint } }
        Layout.minimumWidth: orbCell + strip
        Layout.preferredWidth: orbCell + strip
        Layout.maximumWidth: orbCell + strip
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton
        property bool wasExpanded: false
        onPressed: wasExpanded = root.expanded
        onClicked: mouse => {
            if (mouse.button === Qt.MiddleButton) { root.talk(); return }
            root.expanded = !wasExpanded
        }

        // Halo behind the orb: brightens on hover and while the menu is open.
        Rectangle {
            x: (button.orbCell - width) / 2
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(button.orbCell, parent.height) * 0.95
            height: width
            radius: width / 2
            color: "#22d3ee"
            opacity: root.expanded ? 0.18 : button.containsMouse ? 0.10 : 0.0
            Behavior on opacity { NumberAnimation { duration: 180 } }
        }
        Item {
            id: liveStrip
            x: button.orbCell - 4
            width: button.strip
            height: parent.height
            clip: true
            visible: width > 1
            readonly property color tint: martinLink.state === "thinking" ? "#c084fc" : martinLink.state === "speaking" ? "#60a5fa" : "#22d3ee"
            Rectangle {
                anchors.fill: parent
                anchors.topMargin: 5; anchors.bottomMargin: 5
                radius: 2
                color: Qt.rgba(0.02, 0.03, 0.07, 0.55)
                border.width: 1
                border.color: Qt.alpha(liveStrip.tint, 0.25)
            }
            Brackets { anchors.fill: parent; anchors.topMargin: 5; anchors.bottomMargin: 5; len: 6; th: 1.5; color: liveStrip.tint }
            // Waveform: 14 bars riding the voice level (a slow shimmer while thinking).
            Row {
                id: wave
                x: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                property real t: 0
                FrameAnimation { running: button.live; onTriggered: wave.t += frameTime }
                Repeater {
                    model: 14
                    Rectangle {
                        readonly property real n: 0.5 + 0.5 * Math.sin(wave.t * (5 + index * 0.9) + index * 1.7)
                        readonly property real lvl: martinLink.state === "thinking" ? 0.25 + 0.2 * n : Math.min(1, martinLink.level * 2.2) * (0.35 + 0.65 * n)
                        width: 2
                        height: 3 + lvl * (liveStrip.height * 0.42)
                        anchors.verticalCenter: parent.verticalCenter
                        radius: 1
                        color: liveStrip.tint
                        opacity: 0.55 + 0.45 * n
                    }
                }
            }
            Column {
                anchors.left: wave.right
                anchors.leftMargin: 10
                anchors.right: parent.right
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                spacing: 1
                Text {
                    text: martinLink.state === "listening" ? "LISTENING" : martinLink.state === "thinking" ? "THINKING" : "SPEAKING"
                    font.family: "JetBrainsMono Nerd Font"
                    font.pixelSize: 8
                    font.letterSpacing: 2
                    color: liveStrip.tint
                }
                Text {
                    width: parent.width
                    elide: martinLink.state === "speaking" ? Text.ElideLeft : Text.ElideRight
                    text: martinLink.state === "listening" ? (martinLink.partial || "…")
                        : martinLink.state === "thinking" ? (martinLink.activity || martinLink.heard || "…")
                        : (martinLink.spoken >= 0 ? martinLink.reply.slice(0, martinLink.spoken) : martinLink.reply)
                    font.family: "Inter Variable"
                    font.pixelSize: 12
                    color: "#e6ecff"
                }
            }
        }
        Orb {
            id: pOrb
            x: (button.orbCell - width) / 2
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(button.orbCell, parent.height) * 1.3
            height: width
            mode: martinLink.online ? (root.expanded && martinLink.state === "idle" ? "listening" : martinLink.state) : "idle"
            level: martinLink.level
            showHud: false
            showBars: false
            sphereScale: 0.60
            scale: button.pressed ? 0.92 : button.containsMouse || root.expanded ? 1.08 : 1
            Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutCubic } }
            // The fullscreen overlay borrows this orb for its morph; hide our copy meanwhile.
            opacity: !martinLink.docked && martinLink.morphKind === "panel" ? 0 : 1
        }
        // Tell MARTIN where the panel orb is, so the overlay can morph out of it.
        Timer { id: anchorDebounce; interval: 400; onTriggered: button.reportAnchor() }
        Timer { interval: 5000; running: true; repeat: true; onTriggered: button.reportAnchor() }
        Connections { target: martinLink; function onOnlineChanged() { if (martinLink.online) anchorDebounce.restart() } }
        onWidthChanged: anchorDebounce.restart()
        onXChanged: anchorDebounce.restart()
        Component.onCompleted: anchorDebounce.restart()
        function reportAnchor() {
            if (!pOrb.Window.window) return
            const p = pOrb.mapToItem(null, 0, 0)
            const w = pOrb.Window.window
            martinLink.reportAnchor({ kind: "panel", x: p.x, y: p.y, w: pOrb.width, winW: w.width, winH: w.height,
                                      edge: Plasmoid.location === PlasmaCore.Types.BottomEdge ? "bottom"
                                          : Plasmoid.location === PlasmaCore.Types.TopEdge ? "top"
                                          : Plasmoid.location === PlasmaCore.Types.LeftEdge ? "left"
                                          : Plasmoid.location === PlasmaCore.Types.RightEdge ? "right" : "none",
                                      sphere: 0.60, hud: false })
        }
    }

    Loader { id: sfxLoader; source: "Sfx.qml"; asynchronous: true }
    onExpandedChanged: if (sfxLoader.item) sfxLoader.item.play(expanded ? "open" : "close")

    fullRepresentation: Launcher {
        sfx: sfxLoader.item
        link: martinLink
        apps: appsRoot
        favorites: appsRoot.favoritesModel
        runner: runnerModel
        onAskRequested: text => root.ask(text)
        onTalkRequested: root.talk()
        onCloseRequested: root.expanded = false
    }

    Plasmoid.contextualActions: [
        PlasmaCore.Action {
            text: "Edit Applications…"
            icon.name: "kmenuedit"
            onTriggered: menuEditor.runMenuEditor()
        }
    ]
    Kicker.ProcessRunner { id: menuEditor }
}
