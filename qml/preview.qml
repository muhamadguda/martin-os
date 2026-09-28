// Design preview: renders the orb in every state, saves a PNG, and quits.
//   /usr/lib/qt6/bin/qml preview.qml -- <out.png>
import QtQuick
import QtQuick.Window

Window {
    id: win
    width: 1500; height: 420
    visible: true
    color: "#0a0c14"
    title: "martin-orb-preview"

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 10
        Repeater {
            model: [["idle", 0], ["listening", 0.55], ["thinking", 0], ["speaking", 0.75], ["error", 0.1], ["offline", 0]]
            Column {
                spacing: 6
                Orb {
                    width: 240; height: 240
                    mode: modelData[0]
                    level: modelData[1]
                    // Let the colour Behaviours settle instantly for the snapshot.
                    Component.onCompleted: { cA = pal.a; cB = pal.b; cC = pal.c; cG = pal.g }
                }
                Text { text: modelData[0]; color: "#8b93a7"; font.pixelSize: 14; anchors.horizontalCenter: parent.horizontalCenter }
            }
        }
    }

    Timer {
        interval: 2500; running: true
        onTriggered: win.contentItem.grabToImage(r => {
            r.saveToFile(Qt.application.arguments[Qt.application.arguments.length - 1])
            Qt.quit()
        })
    }
}
