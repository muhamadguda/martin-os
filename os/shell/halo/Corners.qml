// The two quiet corners of a Halo screen.
//   top left   the mission you're in (its windows as tiny icons) and the other missions as
//              dots; click opens Missions (Super+Tab)
//   top right  Now: the date, what's next, and the system only when it matters; click opens
//              the Now sheet (Super+N). Agent cards slide in below it.
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Scope {
    id: corners
    required property var screen
    required property var shell
    property bool missionChip: true
    property bool nowChip: true
    // both chips stay tucked into their corners until the pointer visits; an alert brings Now out
    readonly property bool missionShown: mCorner.hovered || mHover.hovered || mStay.running
    readonly property bool nowShown: nCorner.hovered || nHover.hovered || nStay.running || !!Now.ambient
    Timer { id: mStay; interval: 900 }
    Timer { id: nStay; interval: 900 }
    Connections { target: mHover; function onHoveredChanged() { if (!mHover.hovered) mStay.restart() } }
    Connections { target: mCorner; function onHoveredChanged() { if (!mCorner.hovered) mStay.restart() } }
    Connections { target: nHover; function onHoveredChanged() { if (!nHover.hovered) nStay.restart() } }
    Connections { target: nCorner; function onHoveredChanged() { if (!nCorner.hovered) nStay.restart() } }
    component CornerHint: Rectangle { width: 18; height: 18; radius: 9; color: Theme.accent; Behavior on opacity { NumberAnimation { duration: Theme.base } } }

    // ---------------- mission ----------------
    PanelWindow {
        id: mw
        visible: corners.missionChip
        screen: corners.screen
        anchors { top: true; left: true }
        implicitWidth: mpill.width + 54
        implicitHeight: 84
        exclusiveZone: 0
        color: "transparent"
        WlrLayershell.namespace: "martin-mission"
        mask: Region { item: mHot; Region { item: corners.missionShown ? mpill : mHot } }
        Item { id: mHot; width: 30; height: 30; HoverHandler { id: mCorner }
               CornerHint { x: -9; y: -9; opacity: corners.missionShown ? 0 : 0.5 } }
        Item {
            id: mpill
            x: corners.missionShown ? 14 : -width - 30; y: 14
            opacity: corners.missionShown ? 1 : 0
            Behavior on x { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutQuint } }
            Behavior on opacity { NumberAnimation { duration: Theme.base } }
            HoverHandler { id: mHover }
            height: 40
            width: mrow.implicitWidth + 28
            Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
            Glass { anchors.fill: parent; radius: 20; sx: parent.x; sy: parent.y; screenW: mw.screen.width; screenH: mw.screen.height; shadowStrength: 0.6 }
            MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: corners.shell.openMissions() }
            Row {
                id: mrow
                anchors.centerIn: parent
                spacing: 10
                Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: Theme.accent }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Missions.currentName
                    font.family: Theme.display; font.pixelSize: Theme.font(14); font.weight: Font.DemiBold
                    color: Theme.ink
                }
                Row {
                    spacing: 4
                    anchors.verticalCenter: parent.verticalCenter
                    Repeater {
                        model: Missions.windowsOf(Missions.current).slice(0, 5)
                        IconImage { implicitSize: 16; source: Apps.iconFor(modelData.wayland ? modelData.wayland.appId : ""); opacity: modelData.activated ? 1 : 0.6 }
                    }
                }
                Row {     // the other missions, as dots
                    spacing: 5
                    anchors.verticalCenter: parent.verticalCenter
                    visible: Missions.list.length > 1
                    Rectangle { width: 1; height: 16; color: Qt.rgba(1, 1, 1, 0.14); anchors.verticalCenter: parent.verticalCenter }
                    Repeater {
                        model: Missions.list
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: modelData === Missions.current ? 14 : 6; height: 6; radius: 3
                            color: modelData === Missions.current ? Theme.ink : Qt.rgba(1, 1, 1, 0.35)
                            Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                            MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: Missions.go(modelData) }
                        }
                    }
                }
            }
        }
    }

    // ---------------- now ----------------
    PanelWindow {
        id: nw
        screen: corners.screen
        anchors { top: true; right: true }
        implicitWidth: 434
        implicitHeight: 634
        exclusiveZone: 0
        color: "transparent"
        WlrLayershell.namespace: "martin-now"
        mask: Region { item: nHot; Region { item: corners.nowShown && corners.nowChip ? npill : nHot } Region { item: cards } }
        Item { id: nHot; visible: corners.nowChip; anchors.right: parent.right; width: corners.nowChip ? 30 : 0; height: 30; HoverHandler { id: nCorner }
               CornerHint { x: parent.width - 9; y: -9; opacity: corners.nowShown ? 0 : 0.5 } }
        Item {
            id: npill
            visible: corners.nowChip
            anchors.right: parent.right; anchors.rightMargin: corners.nowShown ? 14 : -width - 30; y: 14
            opacity: corners.nowShown ? 1 : 0
            Behavior on anchors.rightMargin { NumberAnimation { duration: Theme.slow; easing.type: Easing.OutQuint } }
            Behavior on opacity { NumberAnimation { duration: Theme.base } }
            HoverHandler { id: nHover }
            height: 40
            width: nrow.implicitWidth + 30
            Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
            Glass { anchors.fill: parent; radius: 20; sx: nw.screen.width - nw.width + parent.x; sy: parent.y; screenW: nw.screen.width; screenH: nw.screen.height; shadowStrength: 0.6 }
            MouseArea { anchors.fill: parent; hoverEnabled: true; onClicked: corners.shell.openNow() }
            Row {
                id: nrow
                anchors.centerIn: parent
                spacing: 10
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: text.length > 0
                    readonly property var nx: Now.next.length ? Now.next[0] : null
                    text: Now.ambient ? Now.ambient : nx ? nx.title + "  ·  " + nx.at : ""
                    font.family: Theme.ui; font.pixelSize: Theme.font(12)
                    color: Now.ambient ? Theme.neu : Theme.soft
                    elide: Text.ElideRight
                    width: Math.min(implicitWidth, 240)
                }
                Rectangle { visible: Now.next.length || Now.ambient; width: 1; height: 16; color: Qt.rgba(1, 1, 1, 0.14); anchors.verticalCenter: parent.verticalCenter }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Qt.formatDate(Now.now, "ddd d MMM")
                    font.family: Theme.ui; font.pixelSize: Theme.font(12); font.weight: Font.Medium
                    color: Theme.ink
                }
            }
        }
        AgentCards {
            id: cards
            anchors.right: parent.right; anchors.rightMargin: 14
            y: corners.nowChip ? 14 + npill.height + 12 : 14
            width: 360
            screenW: nw.screen.width; screenH: nw.screen.height
            originX: nw.screen.width - 14 - 360; originY: 14 + npill.height + 12
            shell: corners.shell
        }
    }
}
