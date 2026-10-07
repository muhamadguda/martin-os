import QtQuick
import ".."
import "../services"

MouseArea {
    id:presence
    required property var shell
    property real sphereScale:0.58
    implicitWidth:150;implicitHeight:150
    hoverEnabled:true;cursorShape:Qt.PointingHandCursor
    acceptedButtons:Qt.LeftButton|Qt.RightButton|Qt.MiddleButton
    activeFocusOnTab:true
    function activate() { const p=mapToItem(null,width/2,height/2);shell.openIntent({x:p.x,y:p.y,size:width}) }
    Timer { id: clickDelay; interval: Math.max(400,Qt.styleHints.mouseDoubleClickInterval); onTriggered: presence.activate() }
    function speak() { shell.dismiss(); Brain.listen() }
    onClicked:event=> { if(event.button===Qt.RightButton) { clickDelay.stop(); speak() } else if(event.button===Qt.MiddleButton) { clickDelay.stop(); Brain.cancel() } else clickDelay.restart() }
    onDoubleClicked:event=> { if(event.button===Qt.LeftButton) { clickDelay.stop(); speak() } }
    Keys.onPressed:event=> { if(event.key===Qt.Key_V) { speak(); event.accepted=true } else if(event.key===Qt.Key_Escape) { Brain.cancel(); event.accepted=true } }
    Accessible.role:Accessible.Button
    Accessible.name:"Martin: click to search; right-click or double-click to speak; middle-click to stop"
    OrbHint { target: presence }
    Accessible.onPressAction:activate()
    Keys.onReturnPressed:activate()
    Keys.onSpacePressed:activate()
    Rectangle {
        anchors.centerIn:parent;width:parent.width*0.65;height:width;radius:width/2
        color:"transparent";border.width:1;border.color:Theme.a(Theme.accent,presence.activeFocus ? 0.7 : 0.25)
        opacity:presence.containsMouse || presence.activeFocus ? 1 : 0
        Behavior on opacity { NumberAnimation { duration:Theme.base } }
        scale:presence.pressed ? 0.94 : 1
        Behavior on scale { NumberAnimation { duration:Theme.fast } }
    }
    Orb {reducedMotion:Theme.reducedMotion;
        anchors.fill:parent;themeColors:Theme.c;showHud:false;sphereScale:presence.sphereScale
        mode:Brain.live ? Brain.state : "idle";level:Brain.link.level
        scale:presence.pressed ? 0.96 : presence.containsMouse ? 1.04 : 1
        Behavior on scale { NumberAnimation { duration:Theme.fast } }
    }
}
