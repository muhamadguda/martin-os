// The same gestures in every realm: click search, right/double click voice, middle stop.
import QtQuick
import QtQuick.Window
import Quickshell
import Quickshell.Io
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
    property var shelfTarget:null
    property bool fileOver:false
    // Qt's native Wayland drag events can report the layer surface's centre.
    // Query the compositor while dragging and once on release to route accurately.
    property var droppedFiles:[]
    property bool nativeDragging:false
    function clearFileHover(){fileOver=false;if(shelfTarget)shelfTarget.fileOver=false}
    function queryFilePointer(){if(!filePointer.running){filePointer.delivering=droppedFiles.length>0;filePointer.running=true}}
    function routeFilePointer(point){
        const window=seat.Window.window, screen=window ? window.screen : null
        const x=point.x-(screen ? screen.x : 0)-originX, y=point.y-(screen ? screen.y : 0)-originY
        function over(item){if(!item || !item.visible)return false;const p=item.mapFromItem(fileDrop,x,y);return p.x>=0 && p.y>=0 && p.x<item.width && p.y<item.height}
        const shelf=over(shelfTarget), orb=over(seat)
        if(filePointer.delivering){
            const urls=droppedFiles;droppedFiles=[];clearFileHover()
            if(shelf)shelfTarget.stage(urls)
            else if(orb && urls.length===1){clickDelay.stop();Brain.fileDropped(urls[0])}
        }else if(nativeDragging){fileOver=orb;if(shelfTarget)shelfTarget.fileOver=shelf}
    }
    Process {
        id:filePointer;property bool delivering:false;command:["hyprctl","cursorpos","-j"]
        stdout:StdioCollector {onStreamFinished:{try{seat.routeFilePointer(JSON.parse(text))}catch(e){seat.droppedFiles=[];seat.clearFileHover()}}}
        onExited:if(seat.droppedFiles.length)Qt.callLater(()=>seat.queryFilePointer())
    }
    Timer {interval:80;repeat:true;running:seat.nativeDragging;onTriggered:seat.queryFilePointer()}
    DropArea {
        id:fileDrop;parent:seat.Window.window ? seat.Window.window.contentItem : seat;anchors.fill:parent
        onEntered:drag=>{drag.accepted=drag.hasUrls && drag.urls.length>0;if(drag.accepted){seat.nativeDragging=true;seat.queryFilePointer()}}
        onExited:{seat.nativeDragging=false;seat.clearFileHover()}
        onDropped:drop=>{
            seat.nativeDragging=false;seat.clearFileHover()
            if(drop.hasUrls && drop.urls.length){seat.droppedFiles=drop.urls.map(url=>String(url));drop.accept(Qt.CopyAction);seat.queryFilePointer()}
            else drop.accepted=false
        }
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
