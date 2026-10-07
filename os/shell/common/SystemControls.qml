pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id:controls
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var shell
    onOpenChanged:SystemState.watching=open
    function toggle() { open=!open }
    LazyLoader {
        active:controls.open
        PanelWindow {
            screen:controls.screenModel
            id:window
            anchors { top:true; bottom:true; left:true; right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay; WlrLayershell.namespace:"martin-controls"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive; color:"transparent"
            Rectangle { anchors.fill:parent; color:Theme.a(Theme.bg,0.86) }
            MouseArea { anchors.fill:parent; onClicked:controls.open=false }
            SurfaceDetail { anchors.fill:room;radius:room.radius }
            Rectangle {
                id:room
                SurfaceDetail { anchors.fill:parent;radius:room.radius;raised:false }
                anchors.centerIn:parent; width:Math.min(900,parent.width-48); height:Math.min(700,parent.height-48)
                radius:Theme.upper ? 2 : Theme.id==="tide" ? 36 : 24; color:Theme.surface
                border.width:1; border.color:Theme.a(Theme.accent,0.3)
                focus:true; Component.onCompleted:forceActiveFocus(); Keys.onEscapePressed:controls.open=false
                MouseArea { anchors.fill:parent }
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    anchors.fill:parent; anchors.margins:30; contentHeight:content.implicitHeight; clip:true
                    Column {
                        id:content; width:parent.width; spacing:24
                        Row {
                            width:parent.width
                            Column {
                                width:parent.width-100; spacing:5
                                Text { text:Theme.id==="atlas" ? "Connections / base camp" : Theme.id==="tide" ? "Keep your world connected." : Theme.id==="observatory" ? "Signals & atmosphere" : "Connections & controls"; font.family:Theme.display; font.pixelSize:Theme.font(28); color:Theme.ink }
                                Text { text:SystemState.connection; font.family:Theme.ui; font.pixelSize:Theme.font(13); color:Theme.dim }
                            }
                            ActionButton { text:"Return"; onClicked:controls.open=false }
                        }
                        ControlsBody { width:parent.width }
                        Flow {
                            width:parent.width; spacing:12
                            ActionButton { text:"Your space & power actions"; onClicked: { controls.open=false; controls.shell.openExplore() } }
                            ActionButton { text:"Getting started"; onClicked: { controls.open=false; controls.shell.openGuide() } }
                            ActionButton { text:"Change realm"; onClicked: { controls.open=false; controls.shell.openPicker() } }
                            ActionButton { text:"Windows · free or tiled"; onClicked: { controls.open=false; controls.shell.openWindows() } }
                        }
                    }
                }
            }
        }
    }
}
