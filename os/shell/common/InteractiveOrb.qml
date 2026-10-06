import QtQuick
import ".."
import "../services"

MouseArea {
    id:presence
    required property var shell
    property real sphereScale:0.58
    implicitWidth:150;implicitHeight:150
    hoverEnabled:true;cursorShape:Qt.PointingHandCursor
    acceptedButtons:Qt.LeftButton|Qt.MiddleButton
    function activate() { const p=mapToItem(null,width/2,height/2);shell.openIntent({x:p.x,y:p.y,size:width}) }
    onClicked:event=>event.button===Qt.MiddleButton ? Brain.listen() : activate()
    Accessible.role:Accessible.Button
    Accessible.name:"Martin: ask, open apps, or arrange your space"
    Accessible.onPressAction:activate()
    Orb {
        anchors.fill:parent;themeColors:Theme.c;showHud:false;sphereScale:presence.sphereScale
        mode:Brain.live ? Brain.state : "idle";level:Brain.link.level
        scale:presence.pressed ? 0.96 : presence.containsMouse ? 1.04 : 1
        Behavior on scale { NumberAnimation { duration:Theme.fast } }
    }
}
