pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Scope {
    id:nav
    required property var shell
    required property var screenModel
    property bool enabled:true
    property string hoverTitle:""
    readonly property var windows:Hyprland.toplevels.values
    // tucked into its corner: point at the corner (or Super+W) and it slides out
    readonly property bool right:Theme.id==="observatory" || Theme.id==="vanguard"
    readonly property int lift:Theme.id==="atlas" || Theme.id==="observatory" || Theme.id==="monolith" ? 94 : 18
    readonly property bool shown:cornerHover.hovered || capsuleHover.hovered || stay.running || !!hoverTitle
    onShownChanged:if(!shown)hoverTitle=""
    Timer { id:stay;interval:900 }
    Connections { target:capsuleHover;function onHoveredChanged() { if(!capsuleHover.hovered)stay.restart() } }
    Connections { target:cornerHover;function onHoveredChanged() { if(!cornerHover.hovered)stay.restart() } }
    PanelWindow {      // the true screen corner, beneath any reserved strip
        screen:nav.screenModel;visible:nav.enabled && nav.windows.length>0
        anchors { bottom:true;left:!nav.right;right:nav.right }
        exclusionMode:ExclusionMode.Ignore;implicitWidth:30;implicitHeight:30;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-window-corner"
        Item {
            id:corner;anchors.fill:parent
            HoverHandler { id:cornerHover }
            Rectangle { x:nav.right ? parent.width-9 : -9;y:parent.height-9;width:18;height:18;radius:9;color:Theme.accent;opacity:nav.shown ? 0 : 0.5;Behavior on opacity { NumberAnimation { duration:Theme.base } } }
        }
    }
    PanelWindow {
        id:seat;screen:nav.screenModel;visible:nav.enabled && nav.windows.length>0
        anchors { bottom:true;left:!nav.right;right:nav.right }
        margins { bottom:nav.lift }
        implicitWidth:stage.width+48;implicitHeight:76;exclusiveZone:0;color:"transparent"
        WlrLayershell.layer:WlrLayer.Top;WlrLayershell.namespace:"martin-window-navigation"
        mask:Region { item:nav.shown ? stage : nothing }
        Item { id:nothing;width:0;height:0 }
        Item {
            id:stage;width:content.implicitWidth+24;height:76;y:0
            readonly property real off:nav.shown ? 0 : width+48
            x:nav.right ? seat.width-24-width+off : 24-off
            opacity:nav.shown ? 1 : 0
            Behavior on x { NumberAnimation { duration:Theme.slow;easing.type:Easing.OutQuint } }
            Behavior on opacity { NumberAnimation { duration:Theme.base } }
            HoverHandler { id:capsuleHover }
        Text { x:6;y:2;width:parent.width-12;height:22;visible:!!nav.hoverTitle;text:nav.hoverTitle;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.ink }
        Rectangle {
            id:capsule;anchors.bottom:parent.bottom;width:parent.width;height:48;radius:Theme.upper ? 2 : 16;color:Theme.a(Theme.surface,0.96);border.width:1;border.color:Theme.a(Theme.accent,0.28)
            Row {
                id:content;anchors.centerIn:parent;spacing:8
                MouseArea {
                    width:label.implicitWidth+8;height:36;cursorShape:Qt.PointingHandCursor
                    onClicked:nav.shell.openWindows("all")
                    Accessible.role:Accessible.Button;Accessible.name:"See every open window and mission"
                    Accessible.onPressAction:nav.shell.openWindows("all")
                    Text { id:label;anchors.centerIn:parent;text:Theme.id==="atlas" ? "Places" : Theme.id==="observatory" ? "Signals" : Theme.id==="tide" ? "Within reach" : Theme.id==="monolith" ? "Threads" : Theme.id==="vanguard" ? "Active" : "Your threads";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.accent }
                }
                Rectangle { width:1;height:22;anchors.verticalCenter:parent.verticalCenter;color:Theme.a(Theme.line,0.2) }
                Repeater {
                    model:nav.windows.slice(0,5)
                    delegate:Rectangle {
                        id:thread;required property var modelData
                        width:34;height:36;radius:Theme.upper ? 2 : 8
                        readonly property bool minimized:modelData.workspace && modelData.workspace.name==="special:martin-hidden"
                        color:hit.containsMouse || modelData.activated ? Theme.a(Theme.accent,0.16) : "transparent"
                        Image { anchors.centerIn:parent;width:22;height:22;source:Apps.iconFor(thread.modelData.wayland ? thread.modelData.wayland.appId : "");opacity:thread.minimized ? 0.5 : 1 }
                        Rectangle { anchors.bottom:parent.bottom;anchors.horizontalCenter:parent.horizontalCenter;anchors.bottomMargin:1;width:thread.minimized ? 12 : 4;height:3;radius:2;color:thread.minimized ? Theme.dim : Theme.accent }
                        MouseArea { id:hit;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onContainsMouseChanged:nav.hoverTitle=containsMouse ? (thread.modelData.title || "App")+" · "+(thread.minimized ? "Minimized" : Missions.label(thread.modelData.workspace)) : "";onClicked: {nav.shell.dismiss();WindowMode.focus(thread.modelData)} }
                        Accessible.role:Accessible.Button;Accessible.name:(minimized ? "Restore " : "Return to ")+(modelData.title || "app")
                        Accessible.onPressAction: {nav.shell.dismiss();WindowMode.focus(modelData)}
                    }
                }
                MouseArea { width:28;height:36;cursorShape:Qt.PointingHandCursor;onClicked:nav.shell.openWindows("all")
                    Text { anchors.centerIn:parent;text:nav.windows.length>5 ? "+"+(nav.windows.length-5) : "↗";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.accent }
                }
            }
        }
        }
    }
}
