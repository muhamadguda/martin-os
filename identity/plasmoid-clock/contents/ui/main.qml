/*
    MARTIN Clock: HH:MM in mono, the date as a readout, a 12-tick seconds bar
    (one tick per 5 s). Click for the month calendar.
*/
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.workspace.calendar as PlasmaCalendar

PlasmoidItem {
    id: root
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color ink: "#e6ecff"
    readonly property color cyan: "#22d3ee"
    property date now: new Date()
    function pad(n) { return n < 10 ? "0" + n : "" + n }

    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: compactRepresentation
    toolTipMainText: Qt.formatDate(now, Qt.locale().dateFormat(Locale.LongFormat))
    toolTipSubText: Qt.formatTime(now, Qt.locale().timeFormat(Locale.LongFormat))

    Timer {
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: root.now = new Date()
    }

    compactRepresentation: MouseArea {
        id: area
        Layout.minimumWidth: col.implicitWidth + 16
        Layout.preferredWidth: col.implicitWidth + 16
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        Rectangle {
            anchors.fill: parent
            anchors.margins: 3
            radius: 2
            color: area.containsMouse || root.expanded ? Qt.rgba(1, 1, 1, 0.05) : "transparent"
        }
        Column {
            id: col
            anchors.centerIn: parent
            spacing: 2
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 1
                Text {
                    text: root.pad(root.now.getHours()) + ":" + root.pad(root.now.getMinutes())
                    font.family: root.mono
                    font.pixelSize: Math.max(12, Math.round(area.height * 0.36))
                    color: root.ink
                }
            }
            Row {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 6
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: Qt.formatDate(root.now, "ddd dd").toUpperCase()
                    font.family: root.mono
                    font.pixelSize: 9
                    font.letterSpacing: 1.5
                    color: Qt.alpha(root.cyan, 0.85)
                }
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 1.5
                    Repeater {
                        model: 12
                        Rectangle {
                            width: 1.5; height: 5
                            color: index * 5 <= root.now.getSeconds() ? root.cyan : Qt.rgba(1, 1, 1, 0.15)
                        }
                    }
                }
            }
        }
    }

    fullRepresentation: PlasmaCalendar.MonthView {
        Layout.preferredWidth: 360
        Layout.preferredHeight: 340
        today: root.now
        showWeekNumbers: false
    }
}
