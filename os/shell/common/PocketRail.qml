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
        anchors {top:true;bottom:true;right:true}
        implicitWidth:154;exclusiveZone:154;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-pocket-rail"
        WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
        // Only the visible navigation receives input; its edge is reserved for apps.
        mask:Region {item:plate}
        Rectangle {
            id:plate;x:0;anchors.verticalCenter:parent.verticalCenter
            width:parent.width-12;height:Math.min(scene.height*.6,entries.implicitHeight+24)
            radius:Theme.corner("panel",14);color:Theme.bg
            border.width:1;border.color:Theme.a(Theme.line,.3)
            Flickable {
                id:scroll;anchors.fill:parent;anchors.margins:12
                contentHeight:entries.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:entries;width:scroll.width;spacing:8
                    Text {width:parent.width;text:Theme.label("Pockets");font.family:Theme.upper ? Theme.mono : Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim;elide:Text.ElideRight}
                    Repeater {id:buttons;model:Pockets.items
                        delegate:ActionButton {
                            id:entry;required property var modelData;width:entries.width
                            text:modelData.name;primary:modelData.here;enabled:!Pockets.busy && modelData.available
                            accessibleName:(modelData.here ? "Put away " : "Pull out ")+modelData.name
                            Controls.ToolTip.visible:hovered;Controls.ToolTip.delay:500
                            Controls.ToolTip.text:modelData.name+(modelData.available ? "" : " · App is closed")
                            onClicked:Pockets.request({action:"toggle",id:modelData.id})
                        }
                    }
                    ActionButton {id:manage;width:parent.width;text:"Manage";onClicked:rail.shell.openPockets()}
                }
            }
        }
        Timer {
            interval:150;repeat:true;running:scene.visible && Quickshell.env("MARTIN_OS_TEST")==="1"
            onTriggered:{const points=[];for(let i=0;i<buttons.count;i++){const b=buttons.itemAt(i),p=b.mapToItem(null,b.width/2,b.height/2);points.push({id:b.modelData.id,x:p.x,y:p.y})}Pockets.testPoints=points}
        }
    }
}
