pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Scope {
    id:frames
    property bool enabled:true
    required property var shell
    PanelWindow {
        visible:false
        anchors { bottom:true;left:true }
        margins { bottom:94;left:24 }
        implicitWidth:restoreChip.implicitWidth;implicitHeight:40;exclusiveZone:0;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-minimized"
        ActionButton { id:restoreChip;text:Hyprland.toplevels.values.filter(t=>t.workspace && t.workspace.name==="special:martin-hidden").length+" minimized · Restore";onClicked:frames.shell.openWindows("minimized") }
    }
    Variants {
        model:Hyprland.toplevels.values
        delegate:Scope {
            id:frame
            required property var modelData
            readonly property var client:WindowMode.clients.find(c=>c.address===Missions.address(modelData).slice(8)) || null
            readonly property var targetScreen:Quickshell.screens.find(s=>modelData && modelData.monitor && s.name===modelData.monitor.name) || Quickshell.screens[0]
            readonly property bool shown:!!(frames.enabled && client!==null && modelData && client.floating && !client.fullscreen && modelData.activated && modelData.workspace && modelData.monitor && modelData.monitor.activeWorkspace && modelData.workspace.id===modelData.monitor.activeWorkspace.id)
            property real offsetX:0
            property real offsetY:0
            property bool moving:false
            function maximize() {
                WindowMode.maximize(modelData)
            }
            PanelWindow {
                id:bar
                visible:frame.shown
                screen:frame.targetScreen
                anchors { top:true;left:true }
                margins {
                    left:frame.client ? Math.max(0,frame.client.at[0]-screen.x+frame.offsetX) : 0
                    top:frame.client ? Math.max(0,frame.client.at[1]-screen.y-34+frame.offsetY) : 0
                }
                implicitWidth:frame.client ? Math.max(230,frame.client.size[0]) : 230
                implicitHeight:34
                exclusionMode:ExclusionMode.Ignore
                WlrLayershell.layer:WlrLayer.Overlay
                WlrLayershell.namespace:"martin-window-frame"
                color:"transparent"
                Rectangle {
                    anchors.fill:parent;radius:Theme.upper ? 0 : 8;color:Theme.surface
                    border.width:1;border.color:Theme.a(Theme.accent,0.5)
                    Text { x:12;anchors.verticalCenter:parent.verticalCenter;width:parent.width-130;text:frame.modelData.title || "App";elide:Text.ElideRight;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(12) }
                    MouseArea {
                        width:parent.width-114;height:parent.height;cursorShape:Qt.SizeAllCursor
                        onPressed:mouse=>WindowMode.beginGesture(frame.modelData,"move",{x:bar.screen.x+bar.margins.left+mouse.x,y:bar.screen.y+bar.margins.top+mouse.y})
                        onReleased:WindowMode.finishGesture()
                        onCanceled:WindowMode.finishGesture()
                        onDoubleClicked:frame.maximize()
                    }
                    Row {
                        anchors.right:parent.right;anchors.verticalCenter:parent.verticalCenter;spacing:2
                        Repeater {
                            model:[{label:"−",name:"Minimize"},{label:"□",name:"Maximize or restore"},{label:"×",name:"Close"}]
                            delegate:Rectangle {
                                required property var modelData
                                required property int index
                                width:34;height:30;radius:Theme.upper ? 0 : 6
                                color:hit.containsMouse ? Theme.a(index===2 ? Theme.neg : Theme.accent,0.2) : "transparent"
                                Text { anchors.centerIn:parent;text:modelData.label;color:Theme.ink;font.pixelSize:Theme.font(20) }
                                MouseArea {
                                    id:hit;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                                    onClicked: { if(parent.index===0)WindowMode.minimize(frame.modelData);else if(parent.index===1)frame.maximize();else Hyprland.dispatch("closewindow "+Missions.address(frame.modelData)) }
                                }
                                Accessible.role:Accessible.Button;Accessible.name:modelData.name
                                Accessible.onPressAction:hit.clicked(null)
                            }
                        }
                    }
                }
            }
            PanelWindow {
                id:resizeHandle
                visible:frame.shown && !frame.client.fullscreen
                screen:frame.targetScreen
                anchors { top:true;left:true }
                margins {
                    left:frame.client ? Math.max(0,frame.client.at[0]-screen.x+frame.client.size[0]-24) : 0
                    top:frame.client ? Math.max(0,frame.client.at[1]-screen.y+frame.client.size[1]-24) : 0
                }
                implicitWidth:24;implicitHeight:24;exclusionMode:ExclusionMode.Ignore
                WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-window-resize"
                color:"transparent"
                Rectangle { anchors.fill:parent;radius:4;color:Theme.surface;border.width:1;border.color:Theme.accent
                    Text { anchors.centerIn:parent;text:"◢";color:Theme.accent;font.pixelSize:Theme.font(15) }
                    MouseArea {
                        anchors.fill:parent;cursorShape:Qt.SizeFDiagCursor
                        onPressed:mouse=>WindowMode.beginGesture(frame.modelData,"resize",{x:resizeHandle.screen.x+resizeHandle.margins.left+mouse.x,y:resizeHandle.screen.y+resizeHandle.margins.top+mouse.y})
                        onReleased:WindowMode.finishGesture()
                        onCanceled:WindowMode.finishGesture()
                    }
                }
            }
        }
    }
}
