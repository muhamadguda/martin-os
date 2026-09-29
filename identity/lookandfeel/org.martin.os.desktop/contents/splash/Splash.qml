/*
    MARTIN OS splash: the few seconds between login and the desktop, staged as a boot.

    ksplash raises `stage` 1..6 as Plasma starts. The orb ignites from a point of light,
    the wordmark resolves letter by letter, and a mono boot log reports each stage while
    a thin ring around the orb fills. At stage 6 ksplash fades us out (KWin's login
    effect), so the last frame is the orb fully lit: it becomes the desktop widget's orb.

    Performance: backdrop is a pre-rendered image; the orb is a small live shader;
    every other animation is opacity / scale / translate (GPU-cheap on integrated graphics).
*/
import QtQuick

Rectangle {
    id: root
    color: "#05070e"

    property int stage: 0
    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color cyan: "#22d3ee"
    readonly property color ink: "#e6ecff"
    readonly property real u: height / 1080        // one design pixel at 1080p

    // What each ksplash stage means, in MARTIN's voice.
    readonly property var log: ["", dots("kernel handoff"), dots("graphics & compositor"), dots("session services"),
                                dots("desktop shell"), dots("agents & voice link"), "martin online"]
    function dots(label) { return label + " " + ".".repeat(Math.max(3, 26 - label.length)) + " ok" }
    property real progress: Math.min(stage, 6) / 6
    Behavior on progress { NumberAnimation { duration: 650; easing.type: Easing.OutCubic } }

    Image {
        id: backdrop
        anchors.fill: parent
        source: "images/backdrop.png"
        fillMode: Image.PreserveAspectCrop
        opacity: 0
        scale: 1.04
        NumberAnimation on opacity { to: 1; duration: 900; easing.type: Easing.OutCubic }
        NumberAnimation on scale { to: 1.0; duration: 2600; easing.type: Easing.OutCubic }
    }

    // ---- orb + progress ring ---------------------------------------------------------
    Item {
        id: core
        width: Math.round(root.height * 0.30)
        height: width
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -root.height * 0.04

        // Ignition: a point of light that swells into the orb.
        Rectangle {
            id: spark
            anchors.centerIn: parent
            width: 6 * root.u; height: width; radius: width / 2
            color: "#e0fbff"
            opacity: 0
            SequentialAnimation on opacity {
                NumberAnimation { to: 1; duration: 180 }
                PauseAnimation { duration: 120 }
                NumberAnimation { to: 0; duration: 500; easing.type: Easing.InQuad }
            }
            SequentialAnimation on scale {
                PauseAnimation { duration: 200 }
                NumberAnimation { to: 18; duration: 600; easing.type: Easing.OutCubic }
            }
        }

        Orb {
            id: orb
            anchors.fill: parent
            mode: root.stage >= 6 ? "speaking" : root.stage >= 2 ? "listening" : "idle"
            showHud: true
            sphereScale: 0.42
            level: 0.15 + root.progress * 0.25
            opacity: 0
            scale: 0.55
            SequentialAnimation on opacity {
                PauseAnimation { duration: 260 }
                NumberAnimation { to: 1; duration: 700; easing.type: Easing.OutCubic }
            }
            SequentialAnimation on scale {
                PauseAnimation { duration: 260 }
                NumberAnimation { to: 1.0; duration: 1100; easing.type: Easing.OutBack; easing.overshoot: 0.9 }
            }
        }

        // Progress ring: 72 ticks around the orb light up as Plasma starts.
        Repeater {
            model: 72
            delegate: Item {
                anchors.fill: parent
                rotation: index * 5
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: core.height * 0.115
                    width: Math.max(1, 2 * root.u)
                    height: (index % 6 === 0 ? 11 : 6) * root.u
                    radius: width / 2
                    readonly property bool lit: index / 72 < root.progress
                    color: lit ? root.cyan : Qt.rgba(1, 1, 1, 0.10)
                    opacity: lit ? 1 : 0.8
                    Behavior on color { ColorAnimation { duration: 260 } }
                }
            }
        }
    }

    // ---- wordmark ------------------------------------------------------------------
    Row {
        id: word
        anchors.horizontalCenter: parent.horizontalCenter
        y: core.y + core.height + root.height * 0.045
        spacing: root.height * 0.024
        Repeater {
            model: ["M", "A", "R", "T", "I", "N"]
            delegate: Text {
                id: letter
                text: modelData
                font.family: root.display
                font.weight: Font.Light
                font.pixelSize: Math.round(root.height * 0.036)
                color: root.ink
                opacity: 0
                transform: Translate { id: lift; y: 10 * root.u }
                SequentialAnimation {
                    running: true
                    PauseAnimation { duration: 700 + index * 70 }
                    ParallelAnimation {
                        NumberAnimation { target: letter; property: "opacity"; to: 1; duration: 420; easing.type: Easing.OutCubic }
                        NumberAnimation { target: lift; property: "y"; to: 0; duration: 520; easing.type: Easing.OutQuint }
                    }
                }
            }
        }
    }
    Text {
        id: tagline
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: word.bottom
        anchors.topMargin: root.height * 0.012
        text: "AGENTIC  OPERATING  SYSTEM"
        font.family: root.mono
        font.pixelSize: Math.round(root.height * 0.0115)
        font.letterSpacing: root.height * 0.006
        color: Qt.alpha(root.cyan, 0.7)
        opacity: 0
        SequentialAnimation on opacity {
            PauseAnimation { duration: 1250 }
            NumberAnimation { to: 1; duration: 600 }
        }
    }

    // ---- boot log, bottom-left ---------------------------------------------------------
    Column {
        anchors.left: parent.left
        anchors.bottom: parent.bottom
        anchors.margins: root.height * 0.045
        spacing: root.height * 0.005
        Repeater {
            model: root.stage
            delegate: Text {
                visible: index > 0
                text: (index === 6 ? "▸ " : "  ") + root.log[index]
                font.family: root.mono
                font.pixelSize: Math.round(root.height * 0.0115)
                color: index === 6 ? root.cyan : Qt.rgba(0.62, 0.68, 0.80, 0.7)
                opacity: 0
                x: -8 * root.u
                Component.onCompleted: { opacity = 1; x = 0 }
                Behavior on opacity { NumberAnimation { duration: 260 } }
                Behavior on x { NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            }
        }
    }

    // Percentage, bottom-right.
    Text {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: root.height * 0.045
        text: Math.round(root.progress * 100) + "%"
        font.family: root.mono
        font.pixelSize: Math.round(root.height * 0.0115)
        font.letterSpacing: root.height * 0.003
        color: Qt.rgba(0.62, 0.68, 0.80, 0.7)
    }
}
