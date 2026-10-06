// MARTIN OS backdrop (see shaders/space.frag). Set `animated` for live screens.
import QtQuick

ShaderEffect {
    id: space
    property bool animated: false
    property real time: 0
    property real aspect: width / Math.max(1, height)
    property real grid: 1.0
    property real arc: 1.0
    property real nebula: 1.0
    property real focusX: 0.5
    property real focusY: 0.42
    property real dim: 0.0
    property color tint: "#22d3ee"
    property color tint2: "#8b5cf6"
    fragmentShader: Qt.resolvedUrl("space.frag.qsb")

    FrameAnimation {
        running: space.animated && space.visible
        onTriggered: space.time = (Date.now() % 1800000) / 1000
    }
}
