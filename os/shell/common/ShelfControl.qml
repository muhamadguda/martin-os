import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import ".."
import "../services"

// Lives inside the realm's reserved navigation surface, never above app content.
Rectangle {
    id: control
    required property var shell
    property bool compact: false
    property bool fileOver: false
    function stage(urls){StagingShelf.stage(urls,"inbox");shell.openShelf()}
    visible: StagingShelf.rail && !shell.screenLocked && !ClearDesk.active
    implicitWidth: compact ? 38 : label.implicitWidth + 42
    implicitHeight: 36
    radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 2 : Theme.id === "solace" || Theme.id === "atlas" ? 6 : 18
    color: fileOver ? Theme.accent : mouse.containsMouse ? Theme.a(Theme.ink,.08) : "transparent"
    border.width: activeFocus || fileOver ? 1 : 0
    border.color: Theme.accent
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: "Staging shelf, " + StagingShelf.items.length + " files"
    Accessible.onPressAction: shell.openShelf()
    Keys.onReturnPressed: shell.openShelf()
    Keys.onSpacePressed: shell.openShelf()
    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Item {
        x: control.compact ? (parent.width-width)/2 : 10
        anchors.verticalCenter: parent.verticalCenter
        width: 18; height: 18
        readonly property color ink: fileOver ? Theme.accentInk : Theme.soft
        Rectangle { x:3;y:2;width:12;height:9;radius:1;color:"transparent";border.width:1;border.color:parent.ink }
        Rectangle { x:0;y:8;width:18;height:8;radius:2;color:control.color;border.width:1;border.color:parent.ink }
        Rectangle { x:6;y:8;width:6;height:3;color:parent.ink }
    }
    Text {
        id:label;visible:!control.compact
        x:34;anchors.verticalCenter:parent.verticalCenter
        text:Theme.label(fileOver ? "Drop files" : "Shelf") + (StagingShelf.items.length ? "  " + StagingShelf.items.length : "")
        font.family:Theme.upper ? Theme.mono : Theme.ui;font.pixelSize:Theme.font(12)
        color:fileOver ? Theme.accentInk : Theme.soft
    }
    Timer {
        interval:150;repeat:true;running:control.visible && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered:{const p=control.mapToItem(null,0,0);StagingShelf.controlGeometry={realm:Theme.id,x:p.x,y:p.y,width:control.width,height:control.height,namespace:Theme.id==="halo" ? "martin-halo" : Theme.id==="monolith" ? "martin-spine" : Theme.id==="vanguard" ? "martin-crew" : Theme.id==="solace" ? "martin-corner" : "martin-realm-seat"}}
    }
    Controls.ToolTip.visible:mouse.containsMouse
    Controls.ToolTip.delay:600
    Controls.ToolTip.text:"Staging shelf · drop files here"
    MouseArea {id:mouse;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:control.shell.openShelf()}
}
