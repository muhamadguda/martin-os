import QtQuick
import QtQuick.Window
Window {
    width: 160; height: 90; visible: true; color: "transparent"
    readonly property string out: Qt.application.arguments[Qt.application.arguments.length - 1]
    Item { id: shot; width: 300; height: 300
        Orb { anchors.fill: parent; mode: "listening"; sphereScale: 0.5; level: 0.3 } }
    Timer { interval: 900; running: true; onTriggered: shot.grabToImage(r => { r.saveToFile(out); Qt.quit() }) }
}
