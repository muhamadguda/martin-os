pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

PanelWindow {
    id: seat
    required property var screenModel
    required property var shell
    signal activated(var origin)
    function orbPoint() {
        const p=orb.mapToItem(null,orb.width/2,orb.height/2)
        const left=Theme.id==="atlas" ? 24 : Theme.id==="observatory" ? screen.width-width-24 : (screen.width-width)/2
        return {screenName:seat.screen.name,x:left+p.x,y:screen.height-height-18+p.y,size:44}
    }
    function activate() { activated(orbPoint()) }
    screen: screenModel
    anchors { bottom: true; left: Theme.id === "atlas"; right: Theme.id === "observatory" }
    margins { bottom: 18; left: 24; right: 24 }
    implicitWidth: 224; implicitHeight: 62; exclusiveZone: 0; color: "transparent"
    WlrLayershell.layer: WlrLayer.Top; WlrLayershell.namespace: "martin-realm-seat"
    mask: Region { item: presence }
    Row {
        id: presence
        anchors.centerIn: parent; spacing: 12
        OrbSeat { id: orb; size: 44; originX:Theme.id==="atlas" ? 24 : Theme.id==="observatory" ? seat.screen.width-seat.width-24 : (seat.screen.width-seat.width)/2;originY:seat.screen.height-seat.height-18; onActivated: seat.activate(); onTalk: { seat.shell.dismiss(); Brain.listen() } }

        Item {
            width:caption.implicitWidth; height:caption.implicitHeight; anchors.verticalCenter:parent.verticalCenter
            Column {
                id:caption; spacing:3
                Text { text: Theme.id === "atlas" ? "Navigate your space" : Theme.id === "tide" ? "A thought, a direction" : "Open your sky"; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.ink }
                Text { text: Brain.live ? Brain.state : "Search · right-click to speak"; font.family: Theme.ui; font.pixelSize: Theme.font(10); color: Theme.dim }
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: seat.activate() }
        }
    }
    Timer {
        interval: 3000; repeat: true; running: true; triggeredOnStart: true
        onTriggered: {
            const p=orb.mapToItem(null,0,0)
            const sx=Theme.id==="atlas" ? 24 : Theme.id==="observatory" ? seat.screen.width-seat.width-24 : (seat.screen.width-seat.width)/2
            Brain.link.reportAnchor({ kind:"panel", x:sx+p.x, y:seat.screen.height-seat.height-18+p.y, w:orb.width,
                winW:seat.screen.width, winH:seat.screen.height, edge:"bottom", sphere:0.54, hud:false })
        }
    }
}
