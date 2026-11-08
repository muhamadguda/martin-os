import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:bar
    required property var shell
    PanelWindow {
        screen:Quickshell.screens.find(s=>s.name===ClearDesk.screen) || Quickshell.screens[0]
        id:scene;visible:(ClearDesk.active || ClearDesk.message!=="") && !bar.shell.screenLocked
        anchors {top:true;right:true}
        margins {top:12;right:16}
        implicitWidth:Math.min(screen ? screen.width-32 : 800,controls.implicitWidth+24);implicitHeight:62
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-clear-desk"
        WlrLayershell.keyboardFocus:WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;radius:Theme.corner("dialog",14);color:Theme.bg;border.width:1;border.color:Theme.accent}
        Row {
            id:controls;anchors.centerIn:parent;spacing:10
            Column {
                anchors.verticalCenter:parent.verticalCenter;width:Math.min(240,Math.max(100,(bar.shell.surfaceScreen ? bar.shell.surfaceScreen.width : 1280)-460));spacing:3
                Text {text:"Clear desk";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.accent}
                Text {width:parent.width;text:ClearDesk.active ? ClearDesk.currentTitle : ClearDesk.message;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;elide:Text.ElideRight}
            }
            ActionButton {text:"Previous";visible:ClearDesk.members.length>1;enabled:!ClearDesk.busy;onClicked:ClearDesk.request({action:"previous"})}
            ActionButton {text:"Next";visible:ClearDesk.members.length>1;enabled:!ClearDesk.busy;onClicked:ClearDesk.request({action:"next"})}
            ActionButton {id:returnButton;text:ClearDesk.active ? "Return to desk" : "Dismiss";primary:true;enabled:!ClearDesk.busy;onClicked:ClearDesk.active ? ClearDesk.request({action:"return"}) : ClearDesk.message=""}
        }
        Timer {interval:150;repeat:true;running:scene.visible && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const p=returnButton.mapToItem(null,returnButton.width/2,returnButton.height/2);ClearDesk.testPoints={returnPoint:{x:p.x+scene.screen.x,y:p.y+scene.screen.y}}}}
    }
}
