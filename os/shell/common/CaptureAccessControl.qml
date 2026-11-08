import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import ".."
import "../services"

// Part of the realm's reserved taskbar; never creates an overlay surface.
Rectangle {
    id:control
    required property var shell
    property bool compact:false
    visible:CaptureAccess.streams.length>0 && !shell.screenLocked
    implicitWidth:compact ? 50 : label.implicitWidth+16
    implicitHeight:30
    radius:Theme.corner("button",6)
    color:mouse.containsMouse ? Theme.a(Theme.ink,.08) : "transparent"
    border.width:activeFocus ? 1 : 0
    border.color:Theme.accent
    activeFocusOnTab:true
    Accessible.role:Accessible.Button
    Accessible.name:CaptureAccess.streams.length+" capture streams. Inspect capture access"
    Accessible.onPressAction:shell.openCaptureAccess()
    Keys.onReturnPressed:shell.openCaptureAccess()
    Keys.onSpacePressed:shell.openCaptureAccess()
    Text {id:label;anchors.centerIn:parent;text:(control.compact ? "●" : CaptureAccess.streams.every(s=>s.kind==="Microphone/audio") ? "Mic" : "Capture")+" · "+CaptureAccess.streams.length;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
    Controls.ToolTip.visible:mouse.containsMouse
    Controls.ToolTip.delay:600
    Controls.ToolTip.text:"Inspect capture access · "+CaptureAccess.streams.length+" open streams"
    MouseArea {id:mouse;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:control.shell.openCaptureAccess()}
    Timer {interval:150;repeat:true;running:control.visible && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const p=control.mapToItem(null,0,0);CaptureAccess.controlGeometry={realm:Theme.id,x:p.x,y:p.y,width:control.width,height:control.height,namespace:Theme.id==="halo" ? "martin-halo" : Theme.id==="monolith" ? "martin-spine" : Theme.id==="vanguard" ? "martin-crew" : Theme.id==="solace" ? "martin-corner" : "martin-realm-seat"}}}
}
