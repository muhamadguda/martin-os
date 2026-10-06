// qml render-wallpaper.qml -- SHADER.qsb OUT.png WIDTH HEIGHT [seed] [variant]
import QtQuick
import QtQuick.Window

Window {
    id: win
    readonly property var args: Qt.application.arguments.slice(Qt.application.arguments.indexOf("--") + 1)
    readonly property int outW: parseInt(args[2] || 1920)
    readonly property int outH: parseInt(args[3] || 1080)
    width: 160; height: 90
    visible: true
    color: "black"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnBottomHint
    ShaderEffect {
        id: shot
        width: win.outW; height: win.outH
        property real aspect: width / height
        property real px: height
        property real seed: parseFloat(win.args[4] || 3)
        property real variant: parseFloat(win.args[5] || 0)
        fragmentShader: "file://" + win.args[0]
    }
    Timer {
        interval: 900; running: true
        onTriggered: shot.grabToImage(function (r) { r.saveToFile(win.args[1]); Qt.quit() })
    }
}
