// Passive, delayed gesture discovery; stays outside the panel's clipped surface.
import QtQuick
import Quickshell
import ".."
import "../services"

Scope {
    id: hint
    required property var target
    property bool shown: false
    readonly property bool wanted: target.visible && (target.containsMouse || target.activeFocus) && !target.pressed && !Brain.live
    onWantedChanged: {
        shown = false
        if (wanted) dwell.restart()
        else dwell.stop()
    }
    Timer { id: dwell; interval: 650; onTriggered: hint.shown = hint.wanted }
    PopupWindow {
        id: popup
        visible: hint.shown && hint.wanted
        anchor.item: hint.target
        anchor.edges: Edges.Top
        anchor.gravity: Edges.Top
        anchor.margins.top: 12
        anchor.adjustment: PopupAdjustment.FlipY | PopupAdjustment.Slide
        implicitWidth: 292
        implicitHeight: 154
        color: "transparent"
        mask: Region {}
        Rectangle {
            anchors.fill: parent
            anchors.margins: 1
            radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 4 : 18
            color: Theme.surface
            border.width: 1
            border.color: Theme.a(Theme.line, .25)
            Column {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 9
                Text { text: Theme.label("Martin, within reach"); font.family: Theme.ui; font.pixelSize: Theme.font(13); font.weight: Font.DemiBold; color: Theme.ink }
                Repeater {
                    model: [{gesture:"Click", action:"Search & ask"}, {gesture:"Right / double-click", action:"Speak"}, {gesture:"Middle-click", action:"Stop"}, {gesture:"Drop a file", action:"Preview & choose an action"}]
                    Row {
                        required property var modelData
                        width: parent.width
                        Text { width: 165; text: modelData.gesture; font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.soft }
                        Text { text: modelData.action; font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.accent }
                    }
                }
                Text { text: Brain.online ? "Super + Space opens search anywhere" : "Offline · local search still works"; font.family: Theme.ui; font.pixelSize: Theme.font(10); color: Theme.dim }
            }
        }
    }
}
