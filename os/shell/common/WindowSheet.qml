pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."

WindowState {
    id:world
    LazyLoader {
        active:world.open
        PanelWindow {
            id:scene
            anchors { top:true;bottom:true;left:true;right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-windows"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive;color:"transparent"
            Rectangle { anchors.fill:parent;color:Theme.a(Theme.bg,0.96) }
            RealmBackdrop { anchors.fill:parent;opacity:0.28 }
            WindowBody { anchors.fill:parent;anchors.margins:32;world:world }

        }
    }
}
