/*
    MARTIN Shell: one plasmoid, many parts, every theme.

    The active theme (identity/forge -> Tokens.qml) decides the language; the panel layout
    script of each theme places parts in the order its UX needs:

      orb       MARTIN: click = command center, middle click = talk. Reports its screen
                position so the Island and the immersive overlay grow out of it.
      tasks     pinned + running apps (dock / rail / pill / named channels)
      clock     the theme's time readout
      status    battery / network / volume / cpu, plus MARTIN's jobs and attention mode
      sentence  what MARTIN is doing, in one line (Solace's pill, Vanguard's callsign)

    Performance: static layers, animation only on hover, state changes or live voice.
*/
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.private.kicker as Kicker

PlasmoidItem {
    id: root

    readonly property string part: Plasmoid.configuration.part || "orb"
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    Tokens { id: tk }
    readonly property alias tk: tk

    Plasmoid.icon: "start-here-kde"
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.constraintHints: part === "tasks" ? Plasmoid.CanFillArea : 0
    preferredRepresentation: compactRepresentation
    hideOnWindowDeactivate: true
    toolTipMainText: ""
    toolTipSubText: ""

    // ---- MARTIN link (only parts that show him connect) --------------------------------
    readonly property bool needsLink: part === "orb" || part === "sentence" || part === "status"
    Loader { id: linkLoader; active: root.needsLink; source: "MartinLink.qml" }
    readonly property var link: linkLoader.item
    readonly property bool online: link ? link.online : false
    readonly property string mState: link && link.online ? link.state : "offline"
    readonly property bool live: ["listening", "thinking", "speaking"].indexOf(mState) >= 0

    // ---- sound ---------------------------------------------------------------------------
    Loader { id: sfxLoader; source: "Sfx.qml"; asynchronous: true }
    readonly property var sfx: sfxLoader.item
    function sound(name) { if (sfx) sfx.play(name) }
    onExpandedChanged: if (part === "orb") sound(expanded ? "open" : "close")

    // ---- launcher data (orb part only) -----------------------------------------------------
    Loader {
        id: kicker
        active: root.part === "orb"
        sourceComponent: QtObject {
            property var apps: Kicker.RootModel {
                id: appsRoot
                autoPopulate: false
                appletInterface: root
                flat: true; sorted: true; showSeparators: false; showTopLevelItems: false
                showAllApps: true; showAllAppsCategorized: true; showRecentApps: true; showRecentDocs: false
                showPowerSession: false; showFavoritesPlaceholder: false
                Component.onCompleted: { favoritesModel.initForClient("org.martin.launcher.favorites"); appsRoot.refresh() }
            }
            property var runner: Kicker.RunnerModel {
                appletInterface: root
                favoritesModel: appsRoot.favoritesModel
                mergeResults: true
            }
        }
    }

    property date now: new Date()
    Timer { interval: 1000; running: root.part === "clock" || root.part === "sentence" || root.part === "orb"; repeat: true; triggeredOnStart: true; onTriggered: root.now = new Date() }
    function pad(n) { return n < 10 ? "0" + n : "" + n }

    fullRepresentation: Loader {
        active: root.part === "orb" && kicker.item
        Layout.preferredWidth: item ? item.Layout.preferredWidth : 960
        Layout.preferredHeight: item ? item.Layout.preferredHeight : 660
        Layout.minimumWidth: 820
        Layout.minimumHeight: 560
        sourceComponent: CommandCenter {
            tk: root.tk
            sfx: root.sfx
            link: root.link
            apps: kicker.item.apps
            favorites: kicker.item.apps.favoritesModel
            runner: kicker.item.runner
            onAskRequested: text => { root.link.send({ cmd: "ask", text: text, speak: true }); root.expanded = false }
            onTalkRequested: { root.link.listen(); root.expanded = false }
            onCloseRequested: root.expanded = false
        }
    }

    compactRepresentation: Item {
        id: host
        readonly property Item content: loader.item
        Layout.fillWidth: root.part === "tasks" && !root.vertical && tk.layout === "cockpit"
        Layout.fillHeight: root.part === "tasks" && root.vertical
        Layout.preferredWidth: content ? content.implicitWidth : 10
        Layout.preferredHeight: content ? content.implicitHeight : 10
        Layout.minimumWidth: root.vertical ? -1 : Layout.preferredWidth
        Layout.minimumHeight: root.vertical ? Layout.preferredHeight : -1
        Loader {
            id: loader
            anchors.fill: parent
            source: ({ orb: "OrbPart.qml", tasks: "TasksPart.qml", clock: "ClockPart.qml",
                       status: "StatusPart.qml", sentence: "SentencePart.qml" })[root.part] || "OrbPart.qml"
        }
    }
}
