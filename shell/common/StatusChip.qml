// Network · volume · battery as one quiet chip; MARTIN's background work joins it when he
// has some (amber when a job waits on you). Click: the control center. Wheel: volume.
import QtQuick
import Quickshell
import ".."

MouseArea {
    id: chip
    property var battery
    property var net
    property real volume: 0
    property bool muted: false
    property var jobs: []
    signal activated()
    readonly property int running: jobs.filter(j => j.status === "running" || j.status === "queued").length
    readonly property int waiting: jobs.filter(j => (j.pending || []).length > 0).length
    width: row.implicitWidth + 20
    height: 34
    hoverEnabled: true
    onClicked: chip.activated()
    onWheel: w => Quickshell.execDetached(["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", w.angleDelta.y > 0 ? "5%+" : "5%-"])

    function wifiGlyph() {
        if (!net) return "\u{F092D}"
        return net.connectivity === 4 ? "\u{F0928}" : net.connectivity >= 2 ? "\u{F0921}" : "\u{F092D}"
    }
    function volGlyph() { return muted || volume <= 0.001 ? "\u{F075F}" : volume < 0.34 ? "\u{F057F}" : volume < 0.67 ? "\u{F0580}" : "\u{F057E}" }
    function batGlyph() {
        if (!battery || !battery.hasInternalBatteries) return ""
        const p = battery.percent
        if (battery.pluggedIn) return "\u{F0084}"
        const g = ["\u{F007A}", "\u{F007B}", "\u{F007C}", "\u{F007D}", "\u{F007E}", "\u{F007F}", "\u{F0080}", "\u{F0081}", "\u{F0082}", "\u{F0079}"]
        return g[Math.max(0, Math.min(9, Math.floor(p / 10)))]
    }

    Rectangle {
        anchors.fill: parent
        radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : height / 2
        color: chip.waiting > 0 ? Theme.a(Theme.neu, 0.16) : chip.containsMouse ? Theme.a(Theme.ink, 0.10) : Theme.a(Theme.ink, 0.04)
        border.width: chip.waiting > 0 ? 1 : 0
        border.color: Theme.a(Theme.neu, 0.5)
        Behavior on color { ColorAnimation { duration: Theme.fast } }
    }
    Row {
        id: row
        anchors.centerIn: parent
        spacing: 10
        Row {
            visible: chip.running > 0 || chip.waiting > 0
            spacing: 6
            anchors.verticalCenter: parent.verticalCenter
            Rectangle {
                width: 7; height: 7; radius: 3.5
                anchors.verticalCenter: parent.verticalCenter
                color: chip.waiting ? Theme.neu : Theme.accent
                SequentialAnimation on opacity {
                    running: chip.running > 0 && !chip.waiting
                    loops: Animation.Infinite
                    NumberAnimation { to: 0.25; duration: 800; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 1; duration: 800; easing.type: Easing.InOutSine }
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: chip.waiting ? Theme.label(chip.waiting + " needs you") : Theme.label(chip.running + (chip.running > 1 ? " jobs" : " job"))
                font.family: Theme.ui; font.pixelSize: 12
                color: chip.waiting ? Theme.neu : Theme.soft
            }
        }
        Text { anchors.verticalCenter: parent.verticalCenter; text: chip.wifiGlyph(); font.family: Theme.glyphs; font.pixelSize: 15; color: Theme.ink }
        Text { anchors.verticalCenter: parent.verticalCenter; text: chip.volGlyph(); font.family: Theme.glyphs; font.pixelSize: 15; color: Theme.ink }
        Row {
            visible: chip.batGlyph() !== ""
            spacing: 4
            anchors.verticalCenter: parent.verticalCenter
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: chip.batGlyph()
                font.family: Theme.glyphs; font.pixelSize: 15
                color: chip.battery && chip.battery.percent <= 15 && !chip.battery.pluggedIn ? Theme.neg : Theme.ink
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: chip.battery ? chip.battery.percent + "%" : ""
                font.family: Theme.ui; font.pixelSize: 12; font.features: { "tnum": 1 }
                color: Theme.soft
            }
        }
    }
}
