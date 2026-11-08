import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:bar
    required property var shell
    property var testGeometry:({})
    property double now:Date.now()/1000
    Timer {interval:250;repeat:true;running:!!DisplaySetups.pending.active;onTriggered:bar.now=Date.now()/1000}
    PanelWindow {
        screen:bar.shell.focusedScreen;visible:!!DisplaySetups.pending.active && !bar.shell.screenLocked
        anchors {top:true;right:true}
        margins {top:12;right:16}
        implicitWidth:controls.implicitWidth+24;implicitHeight:62;color:"transparent";exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-display-trial"
        WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;radius:Theme.corner("dialog",14);color:Theme.bg;border.width:1;border.color:Theme.accent}
        Timer {interval:100;repeat:true;running:!!DisplaySetups.pending.active && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const p=keep.mapToItem(null,keep.width/2,keep.height/2);bar.testGeometry={keep:{x:p.x,y:p.y}}}}
        Row {id:controls;anchors.centerIn:parent;spacing:10
            Text {anchors.verticalCenter:parent.verticalCenter;text:"Reverting in "+Math.max(0,Math.ceil((DisplaySetups.pending.deadline || 0)-bar.now))+"s";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink}
            ActionButton {id:keep;text:"Keep setup";primary:true;enabled:!DisplaySetups.busy;onClicked:DisplaySetups.request({action:"keep",trial:DisplaySetups.pending.id})}
            ActionButton {id:revert;text:"Revert";enabled:!DisplaySetups.busy;onClicked:DisplaySetups.request({action:"revert",trial:DisplaySetups.pending.id})}
        }
    }
}
