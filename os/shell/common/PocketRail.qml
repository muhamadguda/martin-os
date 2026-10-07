pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:rail
    required property var shell
    PanelWindow {
        id:scene;screen:rail.shell.focusedScreen
        visible:Pockets.items.length>0 && !rail.shell.screenLocked && !rail.shell.desktopSheetOpen && !ClearDesk.active
        anchors {right:true}
        margins {right:12}
        implicitWidth:150;implicitHeight:Math.min(screen ? screen.height*.6 : 500,entries.implicitHeight+24)
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-pocket-rail"
        WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;radius:Theme.upper ? 2 : 14;color:Theme.a(Theme.bg,.97);border.width:1;border.color:Theme.a(Theme.line,.3)}
        Flickable {
            anchors.fill:parent;anchors.margins:12;contentHeight:entries.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
            Controls.ScrollBar.vertical:SurfaceScrollBar {}
            Column {id:entries;width:parent.width;spacing:8
                Text {text:"Pockets";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim}
                Repeater {model:Pockets.items;delegate:ActionButton {required property var modelData;width:entries.width;text:modelData.name.slice(0,15);primary:modelData.here;enabled:!Pockets.busy && modelData.available;accessibleName:"Toggle pocket "+modelData.name;onClicked:Pockets.request({action:"toggle",id:modelData.id})}}
                ActionButton {width:parent.width;text:"Manage";onClicked:rail.shell.openPockets()}
            }
        }
    }
}
