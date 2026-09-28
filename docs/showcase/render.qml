// Off-screen renderer for the artifact showcase:
//   QML_XHR_ALLOW_FILE_READ=1 qml render.qml -- <artifact.json> <out.png>
// Renders one artifact with whichever ArtifactView.qml sits next to this file
// (the showcase script swaps in the old or the new one) and saves a PNG.
import QtQuick
import QtQuick.Window

Window {
    id: win
    width: 1100; height: 1400
    visible: true
    color: "#07090f"
    flags: Qt.FramelessWindowHint
    readonly property var args: Qt.application.arguments
    property var art: null

    Component.onCompleted: {
        var x = new XMLHttpRequest()
        x.open("GET", "file://" + args[args.length - 2], false)
        x.send()
        art = JSON.parse(x.responseText)
    }

    ArtifactView {
        id: view
        x: 30; y: 30
        width: win.width - 60
        height: Math.min(win.height - 60, Math.max(400, view.naturalHeight !== undefined ? view.naturalHeight : win.height - 60))
        artifact: win.art
        choice: -1
    }

    Timer {
        interval: 3200; running: true
        onTriggered: {
            var h = Math.min(win.height, view.height + 60)
            win.contentItem.grabToImage(function(r) { r.saveToFile(win.args[win.args.length - 1]); Qt.quit() }, Qt.size(win.width, win.height))
        }
    }
}
