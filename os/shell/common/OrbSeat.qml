// The same gestures in every realm: click search, right/double click voice, middle stop.
import QtQuick
import QtQuick.Window
import Quickshell
import ".."
import "../services"

MouseArea {
    id: seat
    property int size: 44
    property real originX:0
    property real originY:0
    Timer { interval:100;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered: {const p=seat.mapToItem(null,seat.width/2,seat.height/2);Brain.testOrb={x:seat.originX+p.x,y:seat.originY+p.y,localX:p.x,localY:p.y,hint:orbHint.shown,clock:visualOrb.clock,reduced:visualOrb.reducedMotion}} }
    signal activated()
    signal talk()
    signal stopped()
    width: size; height: size
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    activeFocusOnTab:true
    Accessible.role: Accessible.Button
    Accessible.name: "Martin: click to search; right-click or double-click to speak; middle-click to stop; drop a local file to review it"
    Accessible.onPressAction: activated()
    OrbHint { id: orbHint; target: seat }
    Keys.onReturnPressed:activated()
    Keys.onSpacePressed:activated()
    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
    Timer { id: clickDelay; interval: Math.max(400,Qt.styleHints.mouseDoubleClickInterval); onTriggered: { Brain.testGesture="search";seat.activated() } }
    onClicked: m => { Brain.testGesture="click:"+m.button; if (m.button === Qt.RightButton) { clickDelay.stop(); seat.talk() } else if (m.button === Qt.MiddleButton) { clickDelay.stop(); Brain.cancel(); seat.stopped() } else clickDelay.restart() }
    onDoubleClicked: m => { Brain.testGesture="double"; if (m.button === Qt.LeftButton) { clickDelay.stop(); seat.talk() } }
    Keys.onPressed: event => { if (event.key === Qt.Key_V) { seat.talk(); event.accepted=true } else if (event.key === Qt.Key_Escape) { Brain.cancel(); event.accepted=true } }
    property bool fileOver:false
    DropArea {
        id:fileDrop;parent:seat.Window.window ? seat.Window.window.contentItem : seat;anchors.fill:parent
        function over(x,y){const p=seat.mapFromItem(fileDrop,x,y);return p.x>=0 && p.y>=0 && p.x<seat.width && p.y<seat.height}
        onEntered:drag=>{drag.accepted=drag.hasUrls && drag.urls.length===1;seat.fileOver=drag.accepted && over(drag.x,drag.y)}
        onPositionChanged:drag=>seat.fileOver=over(drag.x,drag.y)
        onExited:seat.fileOver=false
        onDropped:drop=>{seat.fileOver=false;if(drop.hasUrls && drop.urls.length===1){drop.acceptProposedAction();clickDelay.stop();Brain.fileDropped(String(drop.urls[0]))}else drop.accepted=false}
    }
    Rectangle {anchors.fill:parent;radius:width/2;color:Theme.a(Theme.accent,.18);border.width:2;border.color:Theme.accent;visible:seat.fileOver}
    readonly property color tint: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
    readonly property real voice: Brain.live && !Theme.reducedMotion ? Math.min(1, Brain.link.level * 2.4) : 0
    Rectangle {
        anchors.centerIn: parent
        width: seat.size + 6 + seat.voice * 12; height: width; radius: width / 2
        color: "transparent"; border.width: 2; border.color: Theme.a(seat.tint, 0.45)
        opacity: Brain.live ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.base } }
        Behavior on width { NumberAnimation { duration: Theme.motion(80) } }
    }
    Rectangle {
        anchors.fill: parent
        radius: Theme.id === "vanguard" ? 3 : width / 2
        color: Theme.view
        border.width: 1
        border.color: Brain.live ? seat.tint : seat.containsMouse ? Theme.a(Theme.accent, 0.7) : Theme.a(Theme.line, 0.14)
        Behavior on border.color { ColorAnimation { duration: Theme.base } }
    }
    Orb {id:visualOrb;reducedMotion:Theme.reducedMotion;
        themeColors: Theme.c
        anchors.centerIn: parent
        width: seat.size * 1.16; height: width
        mode: Brain.online ? Brain.link.state : "idle"
        level: Brain.link.level
        showHud: Theme.id === "halo" || Theme.id === "vanguard"
        sphereScale: 0.54
        scale: seat.pressed ? 0.92 : seat.containsMouse ? 1.06 : 1
        Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
        opacity: !Brain.link.docked && Brain.link.morphKind === "panel" ? 0 : 1
    }
}
