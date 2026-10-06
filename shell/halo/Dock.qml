// HALO dock: a floating slab of liquid glass.
//
//   material   the wallpaper itself, pre-blurred (frost.png), seen through the slab: real
//              frosted glass at zero GPU cost (the dock always sits over the wallpaper);
//              a tint, a sheen across the upper half, a two-tone rim, a soft deep shadow
//   apps       44 px icons; under the pointer they rise and magnify (cosine falloff over
//              ~2 cells) and their neighbours make room; a glass label floats above
//   feedback   a launch hop, a pulse while starting, dots for running, an accent dot +
//              glow for the focused app, amber when an app needs you
//   MARTIN     the orb on the left; the rim breathes in his colour while he is live
//   right      tray, quick status (opens the control center), clock
//
// The window is wider/taller than the slab (headroom for magnification and labels); its
// input mask is the slab only, so the empty space never blocks your windows.
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import Quickshell.Services.SystemTray
import Quickshell.Services.Pipewire
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager
import org.kde.plasma.private.battery
import org.kde.plasma.networkmanagement as PlasmaNM
import ".."
import "../common"
import "../martin"

PanelWindow {
    id: win
    required property var modelData
    screen: modelData
    required property var shell

    readonly property int slabH: 64
    readonly property int gap: 10            // floating above the screen edge
    readonly property int head: 46           // headroom for magnification + labels
    readonly property int icon: Theme.iconSize
    readonly property int cell: icon + 12

    anchors.bottom: true
    margins.bottom: 0
    exclusiveZone: gap + slabH + 4
    implicitWidth: Math.min(screen.width, slab.maxWidth + 80)
    implicitHeight: head + slabH + gap + 8
    color: "transparent"
    WlrLayershell.namespace: "martin-dock"
    WlrLayershell.layer: WlrLayer.Top
    mask: Region { item: slab }

    // ---------------- data ----------------
    TaskManager.VirtualDesktopInfo { id: desktops }
    TaskManager.ActivityInfo { id: activities }
    TaskManager.TasksModel {
        id: tasks
        sortMode: TaskManager.TasksModel.SortManual
        groupMode: TaskManager.TasksModel.GroupApplications
        launchInPlace: true
        separateLaunchers: false
        filterByVirtualDesktop: true
        filterByActivity: true
        filterByScreen: false
        virtualDesktop: desktops.currentDesktop
        activity: activities.currentActivity
        launcherList: win.shell.launchersLoaded ? win.shell.launchers : []
        onLauncherListChanged: win.shell.saveLaunchers(launcherList)
    }
    BatteryControlModel { id: battery }
    PlasmaNM.NetworkStatus { id: net }
    PwObjectTracker { objects: [Pipewire.defaultAudioSink] }
    readonly property var sink: Pipewire.defaultAudioSink
    readonly property real volume: sink && sink.audio ? sink.audio.volume : 0
    readonly property bool muted: sink && sink.audio ? sink.audio.muted : false

    readonly property var link: win.shell.link
    readonly property string mState: link && link.online ? link.state : "offline"
    readonly property bool live: ["listening", "thinking", "speaking"].indexOf(mState) >= 0
    readonly property color liveTint: mState === "thinking" ? Theme.accent2 : Theme.accent

    // pointer along the app row, for magnification
    property real px: -1
    property real hover: 0          // 0..1, eases in/out so magnification never snaps
    Behavior on hover { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }

    // ---------------- the slab ----------------
    Item {
        id: slab
        readonly property real maxWidth: content.implicitWidth + 2 * 14 + tasks.count * win.cell * 0.55
        width: content.implicitWidth + 28
        height: win.slabH
        anchors.horizontalCenter: parent.horizontalCenter
        y: win.head
        Behavior on width { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }

        RectangularShadow {
            anchors.fill: parent
            anchors.topMargin: 6
            radius: 22
            blur: 34
            spread: -6
            offset.y: 10
            color: Qt.rgba(0, 0, 0, 0.55)
        }
        ClippingRectangle {
            id: glass
            anchors.fill: parent
            radius: 22
            color: "transparent"
            // the frosted wallpaper, aligned with the screen
            Image {
                source: Theme.frost
                width: win.screen.width
                height: win.screen.height
                x: -((win.screen.width - win.width) / 2 + slab.x)
                y: -(win.screen.height - win.height + slab.y)
                fillMode: Image.Stretch
                smooth: true
                cache: true
            }
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg, 0.46) }
            Rectangle {           // sheen: light from above
                anchors.left: parent.left; anchors.right: parent.right
                height: parent.height * 0.55
                gradient: Gradient {
                    GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.10) }
                    GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.0) }
                }
            }
            Rectangle {           // MARTIN live: a wash of his colour from below
                anchors.fill: parent
                opacity: win.live ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.slow } }
                gradient: Gradient {
                    GradientStop { position: 0.4; color: "transparent" }
                    GradientStop { position: 1; color: Theme.a(win.liveTint, 0.22) }
                }
            }
        }
        // rim: brighter on top (specular), quiet below
        Rectangle {
            anchors.fill: parent
            radius: 22
            color: "transparent"
            border.width: 1
            border.color: win.live ? Theme.a(win.liveTint, 0.55) : Qt.rgba(1, 1, 1, 0.10)
            Behavior on border.color { ColorAnimation { duration: Theme.base } }
        }
        Rectangle {
            x: 22; width: parent.width - 44; height: 1; y: 0.5
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: Qt.rgba(1, 1, 1, 0.0) }
                GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.42) }
                GradientStop { position: 1; color: Qt.rgba(1, 1, 1, 0.0) }
            }
        }

        // ---------------- content ----------------
        Row {
            id: content
            x: 14
            height: parent.height
            spacing: 6

            // MARTIN
            OrbSeat {
                anchors.verticalCenter: parent.verticalCenter
                size: 46
                link: win.link
                tint: win.liveTint
                live: win.live
                onActivated: win.shell.toggleCommandCenter(win.screen)
                onTalk: if (win.link) win.link.listen()
            }
            Divider {}

            // apps
            Item {
                id: apps
                width: appRow.width
                height: parent.height
                HoverHandler {
                    id: appHover
                    onHoveredChanged: win.hover = hovered ? 1 : 0
                    onPointChanged: win.px = point.position.x
                }
                Row {
                    id: appRow
                    height: parent.height
                    Repeater {
                        model: tasks
                        delegate: DockIcon {
                            tasksModel: tasks
                            shell: win.shell
                            iconSize: win.icon
                            baseWidth: win.cell
                            slabHeight: win.slabH
                            pointer: win.px
                            hoverAmount: win.hover
                            screenX: (win.screen.width - win.width) / 2 + slab.x + content.x + apps.x
                            screenY: win.screen.height - win.height + slab.y
                        }
                    }
                }
            }
            Divider {}

            // tray
            Row {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 2
                Repeater {
                    model: SystemTray.items
                    delegate: TrayIcon { window: win }
                }
            }
            // quick status: one chip, opens the control center
            StatusChip {
                anchors.verticalCenter: parent.verticalCenter
                battery: battery
                net: net
                volume: win.volume
                muted: win.muted
                jobs: win.link ? (win.link.jobs || []) : []
                onActivated: win.shell.toggleControlCenter(win.screen)
            }
            Clock { anchors.verticalCenter: parent.verticalCenter }
            Item { width: 2; height: 1 }
        }
    }

    component Divider: Rectangle {
        anchors.verticalCenter: parent.verticalCenter
        width: 1; height: 30
        color: Qt.rgba(1, 1, 1, 0.12)
    }
}
