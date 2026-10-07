// Honest, actionable agent state. No synthetic progress or idle animation.
import QtQuick
import ".."
import "../services"

MouseArea {
    id: presence
    required property var shell
    property bool quiet: false
    property real maximumWidth: 420
    readonly property bool waiting: Brain.waiting.length>0
    readonly property bool working: Brain.jobs.length>0 || Brain.live
    readonly property color tone: waiting ? Theme.neu : working ? Theme.accent : Theme.dim
    readonly property string status: waiting ? Brain.decisions.length + (Brain.decisions.length===1 ? " decision needs you" : " decisions need you")
        : !Brain.online ? "Martin is reconnecting"
        : Brain.jobs.length ? Brain.jobs.length + (Brain.jobs.length===1 ? " agent working" : " agents working")
        : Brain.live ? Brain.state=== "listening" ? "Listening to you" : Brain.state=== "speaking" ? "Martin is speaking" : "Martin is working"
        : quiet ? "Nothing needs your attention" : "Martin is ready"
    width: Math.min(maximumWidth,content.implicitWidth+24); height: 34
    hoverEnabled:true; cursorShape:Qt.PointingHandCursor; activeFocusOnTab:true
    onClicked:shell.openWork()
    Accessible.role:Accessible.Button; Accessible.name:status + ". Open agent activity"
    Accessible.onPressAction:shell.openWork()
    Keys.onReturnPressed:shell.openWork()
    Keys.onSpacePressed:shell.openWork()
    Rectangle {
        anchors.fill:parent; radius:Theme.upper ? 2 : 17
        color:Theme.a(presence.tone,presence.containsMouse ? 0.10 : 0.035)
        border.width:1; border.color:Theme.a(presence.tone,presence.activeFocus ? 0.7 : 0.16)
        Behavior on color { ColorAnimation { duration:Theme.fast } }
    }
    Row {
        id:content; x:12; anchors.verticalCenter:parent.verticalCenter; spacing:8
        Rectangle {
            anchors.verticalCenter:parent.verticalCenter; width:5;height:5;radius:2.5;color:presence.tone
            SequentialAnimation on opacity {
                running:(presence.working && !presence.waiting) && !Theme.reducedMotion; loops:Animation.Infinite
                NumberAnimation { from:0.45;to:1;duration:Theme.motion(1400);easing.type:Easing.InOutSine }
                NumberAnimation { from:1;to:0.45;duration:Theme.motion(1400);easing.type:Easing.InOutSine }
            }
        }
        Text { text:presence.status; width:Math.min(implicitWidth,presence.maximumWidth-37); elide:Text.ElideRight; font.family:Theme.upper ? Theme.mono : Theme.ui; font.pixelSize:Theme.font(11); color:presence.tone }
    }
}
