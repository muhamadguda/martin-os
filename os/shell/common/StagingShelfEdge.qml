import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:edge
    required property var shell
    PanelWindow {
        screen:edge.shell.focusedScreen;visible:StagingShelf.rail && !edge.shell.screenLocked && !edge.shell.desktopSheetOpen && !ClearDesk.active
        anchors {bottom:true;right:true}
        margins {bottom:110;right:16}
        implicitWidth:118;implicitHeight:58;exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-staging-edge";WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;radius:Theme.upper ? 2 : 12;color:drop.containsDrag ? Theme.accent : Theme.a(Theme.bg,.96);border.width:1;border.color:Theme.a(Theme.accent,.6)
            Text {anchors.centerIn:parent;text:drop.containsDrag ? "Drop to shelf" : "Shelf · "+StagingShelf.items.length;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:drop.containsDrag ? Theme.bg : Theme.ink}
            MouseArea {anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:edge.shell.openShelf()}
            DropArea {id:drop;anchors.fill:parent;onEntered:drag=>{drag.accepted=drag.hasUrls && drag.urls.length>0};onDropped:drop=>{if(drop.hasUrls && drop.urls.length){StagingShelf.stage(drop.urls,"inbox");drop.accept(Qt.CopyAction);edge.shell.openShelf()}else drop.accepted=false}}
        }
    }
}
