pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    required property var shell
    id:seats
    Variants {model:Quickshell.screens
        delegate:PanelWindow {id:seat;required property var modelData;screen:modelData;anchors {right:true;bottom:true}margins {right:14;bottom:90}implicitWidth:Math.min(360,modelData.width-28);implicitHeight:46;color:"transparent";exclusionMode:ExclusionMode.Ignore
            visible:Presentation.active && !seats.shell.screenLocked
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-presentation-return"
            IdleInhibitor {window:seat;enabled:Presentation.active && !seats.shell.screenLocked}
            ActionButton {anchors.fill:parent;text:"Presentation · "+Math.ceil(Presentation.seconds/60)+" min · End";primary:true;onClicked:Presentation.stop()}
        }
    }
}
