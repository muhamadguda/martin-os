// A voice waveform: the last ~1.5 s of MARTIN's audio level as bars (cheap: one Repeater
// of rectangles, updated at 22 Hz only while he is live).
import QtQuick
import "../services"

Row {
    id: w
    property int bars: 32
    property color color: "white"
    property var hist: []
    spacing: 2
    height: 22
    Timer {
        interval: 45; repeat: true; running: Brain.live
        onTriggered: { const h = w.hist.slice(-(w.bars - 1)); h.push(Math.min(1, Brain.link.level * 2.6)); w.hist = h }
    }
    Repeater {
        model: w.bars
        Rectangle {
            readonly property real v: w.hist.length > index ? w.hist[w.hist.length - w.bars + index] || 0 : 0
            width: 2.5; radius: 1.25
            height: Math.max(2.5, w.height * v)
            anchors.verticalCenter: parent.verticalCenter
            color: w.color
            opacity: 0.35 + 0.65 * (index / w.bars)
        }
    }
}
