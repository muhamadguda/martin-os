// Render MARTIN OS Plymouth assets: qml render-plymouth.qml -- OUTDIR
import QtQuick
import QtQuick.Window

Window {
    id: win
    width: 160; height: 90; visible: true; color: "transparent"
    readonly property string outDir: Qt.application.arguments[Qt.application.arguments.length - 1]
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color cyan: "#22d3ee"

    FontLoader { id: inter; source: "file://" + Qt.resolvedUrl("../sddm/martin/InterVariable.ttf").toString().replace("file://", "") }

    Item {
        id: logo; width: 320; height: 320
        Orb { anchors.fill: parent; mode: "listening"; sphereScale: 0.44; level: 0.25 }
    }
    Item {
        id: word; width: 520; height: 90
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 0
            text: "M A R T I N"
            font.family: inter.status === FontLoader.Ready ? inter.name : "sans-serif"
            font.weight: Font.Light
            font.pixelSize: 40
            color: "#e6ecff"
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 62
            text: "AGENTIC  OPERATING  SYSTEM"
            font.family: win.mono
            font.pixelSize: 12
            font.letterSpacing: 6
            color: Qt.alpha(win.cyan, 0.75)
        }
    }
    Item {
        id: entry; width: 380; height: 46
        Rectangle { anchors.fill: parent; radius: 2; color: Qt.rgba(0.03, 0.05, 0.10, 0.85); border.width: 1; border.color: Qt.alpha(win.cyan, 0.45) }
        Brackets { anchors.fill: parent; len: 12; th: 2; color: win.cyan }
    }
    Item {
        id: label; width: 380; height: 18
        Text { text: "DISK LOCKED  //  PASSPHRASE"; font.family: win.mono; font.pixelSize: 11; font.letterSpacing: 3; color: "#8f9ab4" }
    }
    Rectangle { id: bullet; width: 8; height: 8; radius: 1; color: "#a5f3fc" }
    Item {
        id: pbox; width: 380; height: 6
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 2; color: Qt.rgba(1, 1, 1, 0.10) }
    }
    Item {
        id: pbar; width: 380; height: 6
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 6; radius: 3; color: Qt.alpha(win.cyan, 0.22) }
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 2; color: win.cyan }
    }

    property var jobs: [[logo, "logo.png"], [word, "word.png"], [entry, "entry.png"], [label, "label.png"],
                        [bullet, "bullet.png"], [pbox, "progress_box.png"], [pbar, "progress_bar.png"]]
    property int n: 0
    function next() {
        if (n >= jobs.length) { Qt.quit(); return }
        const j = jobs[n++]
        j[0].grabToImage(r => { r.saveToFile(win.outDir + "/" + j[1]); win.next() })
    }
    Timer { interval: 1200; running: true; onTriggered: win.next() }
}
