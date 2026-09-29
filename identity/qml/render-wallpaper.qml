// Render the MARTIN OS wallpaper to PNG:
//   qml render-wallpaper.qml -- OUT.png WIDTH HEIGHT [variant]
// variant: "desktop" (default, focus upper-centre) | "lock" (stronger arc, centred) | "preview"
import QtQuick
import QtQuick.Window

Window {
    id: win
    readonly property var args: Qt.application.arguments.slice(Qt.application.arguments.indexOf("--") + 1)
    readonly property string out: args[0] || "/tmp/martin-wallpaper.png"
    readonly property string variant: args[3] || "desktop"
    readonly property int outW: parseInt(args[1] || 1920)
    readonly property int outH: parseInt(args[2] || 1080)
    // A small window: the render target below has its own exact size (not the screen's).
    width: 160
    height: 90
    visible: true
    color: "black"
    flags: Qt.FramelessWindowHint

    Item {
        id: shot
        width: win.outW
        height: win.outH
    Space {
        id: bg
        anchors.fill: parent
        time: 37.0                        // a frame we like; stars are fixed by position anyway
        focusX: 0.5
        focusY: win.variant === "lock" ? 0.47 : 0.40
        arc: 0.0
        grid: 0.9
    }

    // Maker's mark, bottom-left: quiet enough to live with.
    Text {
        visible: false        // the desktop orb widget sits here; it carries the name
        anchors.horizontalCenter: parent.horizontalCenter
        y: win.outH * 0.80
        text: "MARTIN  //  AGENTIC OS"
        font.family: "JetBrainsMono Nerd Font"
        font.pixelSize: Math.round(win.outH * 0.0105)
        font.letterSpacing: win.outH * 0.0045
        color: Qt.rgba(0.60, 0.85, 1.0, 0.16)
    }
    }

    Timer {
        interval: 700; running: true
        onTriggered: shot.grabToImage(function (r) { r.saveToFile(win.out); Qt.quit() })
    }
}
