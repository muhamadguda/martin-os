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
        return {screenName:seat.screen.name,x:p.x,y:screen.height-height-18+p.y,size:44}
    }
    function activate() { activated(orbPoint()) }
    screen: screenModel
    anchors { bottom: true; left:true; right:true }
    margins { bottom: 18 }
    implicitWidth: presence.implicitWidth + 24; implicitHeight: 62; exclusiveZone: 88; color: "transparent"
    WlrLayershell.layer: WlrLayer.Top; WlrLayershell.namespace: "martin-realm-seat"
    mask: Region { item: presence }
    Row {
        id: presence
        x:Theme.id==="atlas" ? 24 : Theme.id==="observatory" ? seat.width-width-24 : (seat.width-width)/2
        anchors.verticalCenter:parent.verticalCenter; spacing: 12
        OrbSeat { id: orb; shelfTarget:shelf; size: 44; originX:0;originY:seat.screen.height-seat.height-18; onActivated: seat.activate(); onTalk: { seat.shell.dismiss(); Brain.listen() } }

        Item {
            width:caption.implicitWidth; height:caption.implicitHeight; anchors.verticalCenter:parent.verticalCenter
            Column {
                id:caption; spacing:3
                Text { text: Theme.id === "atlas" ? "Navigate your space" : Theme.id === "tide" ? "A thought, a direction" : "Open your sky"; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.ink }
                Text { text: Brain.live ? Brain.state : "Search · right-click to speak"; font.family: Theme.ui; font.pixelSize: Theme.font(10); color: Theme.dim }
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: seat.activate() }
        }
        CaptureAccessControl {shell:seat.shell;anchors.verticalCenter:parent.verticalCenter}
        ShelfControl { id:shelf; shell:seat.shell; anchors.verticalCenter:parent.verticalCenter }
    }
    Timer {
        interval: 3000; repeat: true; running: true; triggeredOnStart: true
        onTriggered: {
            const p=orb.mapToItem(null,0,0)
            Brain.link.reportAnchor({ kind:"panel", x:p.x, y:seat.screen.height-seat.height-18+p.y, w:orb.width,
                winW:seat.screen.width, winH:seat.screen.height, edge:"bottom", sphere:0.54, hud:false })
        }
    }
}
