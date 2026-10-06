// The theme's clock. (Monolith, Solace and Vanguard faces arrive with their shells.)
import QtQuick
import ".."

Item {
    id: clock
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }
    function pad(n) { return n < 10 ? "0" + n : "" + n }
    width: col.implicitWidth + 16
    height: col.implicitHeight
    Column {
        id: col
        anchors.centerIn: parent
        spacing: -1
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: clock.pad(clock.now.getHours()) + ":" + clock.pad(clock.now.getMinutes())
            font.family: Theme.display; font.pixelSize: 16; font.weight: Font.DemiBold
            font.features: { "tnum": 1 }
            color: Theme.ink
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatDate(clock.now, "ddd d MMM")
            font.family: Theme.ui; font.pixelSize: 10
            color: Theme.dim
        }
    }
}
