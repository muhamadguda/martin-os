pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:sky
    required property var screenModel
    required property var shell
    property int selected:0
    function openIntent() { intent.toggle() }
    function closeIntent() { intent.open=false }
    RealmSeat { id:edgeSeat;screenModel:sky.screenModel; shell:sky.shell; visible:!intent.open; onActivated:origin=>sky.shell.openIntent(origin) }
    RealmIntent { id:intent; screenModel:sky.screenModel; shell:sky.shell }
    Sky { screenModel:sky.screenModel; shell:sky.shell }
    Timer { interval:200;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:sky.shell.orbTestGeometry={desktop:{x:chart.x+chart.width/2,y:chart.y+chart.height/2},edge:edgeSeat.orbPoint(),portal:intent.testGeometry,open:intent.open} }
    PanelWindow {
        id:window
        screen:sky.screenModel
        anchors { top:true; bottom:true; left:true; right:true }
        exclusionMode:ExclusionMode.Ignore; color:"transparent"
        WlrLayershell.layer:WlrLayer.Bottom; WlrLayershell.namespace:"martin-observatory"
        Column {
            x:44; y:40; spacing:12
            Text { text:"O B S E R V A T O R Y"; font.family:Theme.mono; font.pixelSize:Theme.font(11); font.letterSpacing:2; color:Theme.accent }
            Text { text:"A sky of possibilities."; font.family:Theme.display; font.pixelSize:Theme.font(38); color:Theme.ink }
            Text { text:"Each star is a mission. Click to travel."; font.family:Theme.ui; font.pixelSize:Theme.font(13); color:Theme.dim }
            Rectangle { width:56;height:1;color:Theme.a(Theme.accent,0.35) }
        }
        Text { anchors.top:parent.top; anchors.right:parent.right; anchors.margins:44; text:Now.hhmm+"  ·  "+Qt.formatDate(Now.now,"d MMM"); font.family:Theme.mono; font.pixelSize:Theme.font(12); color:Theme.dim; MouseArea { anchors.fill:parent; onClicked:sky.shell.openControls() } }
        Item {
            id:chart
            width:Math.min(window.width*0.56,700); height:Math.min(window.height*0.68,600)
            x:window.width*0.10; y:window.height*0.20
            readonly property real r:Math.min(width,height)*0.35
            Canvas {
                id:orbits; anchors.fill:parent
                onWidthChanged:requestPaint(); onHeightChanged:requestPaint()
                Connections { target:Missions; function onListChanged() { orbits.requestPaint() } }
                onPaint: {
                    const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.lineWidth=1;g.globalAlpha=0.13
                    for(let n=0;n<3;n++) {const r=chart.r+n*25;g.beginPath();g.ellipse(width/2-r,height/2-r,r*2,r*2);g.stroke()}
                    g.globalAlpha=0.25;g.beginPath()
                    for(let i=0;i<stars.count;i++) { const s=stars.itemAt(i); if(!s)continue; i===0 ? g.moveTo(s.x+s.width/2,s.y+16) : g.lineTo(s.x+s.width/2,s.y+16) }g.stroke()
                    g.globalAlpha=0.16
                    for(let n=0;n<60;n++) { const a=n*Math.PI/30,r=chart.r+56;g.beginPath();g.moveTo(width/2+Math.cos(a)*r,height/2+Math.sin(a)*r);g.lineTo(width/2+Math.cos(a)*(r+(n%5===0?9:4)),height/2+Math.sin(a)*(r+(n%5===0?9:4)));g.stroke() }
                    g.globalAlpha=0.35;g.font="9px sans-serif";g.textAlign="center"
                    for(let n=0;n<4;n++){const a=n*Math.PI/2-Math.PI/2,r=chart.r+82;g.fillStyle=Theme.accent;g.fillText(String(n*90).padStart(3,"0")+"°",width/2+Math.cos(a)*r,height/2+Math.sin(a)*r+3)}
                }
            }
            Item {
                anchors.centerIn:parent;width:150;height:150;visible:!intent.open
                Text { anchors.horizontalCenter:parent.horizontalCenter;y:-24; text:"YOUR SKY"; font.family:Theme.mono; font.pixelSize:Theme.font(9); font.letterSpacing:2; color:Theme.dim }
                InteractiveOrb { anchors.fill:parent;shell:sky.shell }

                Text { anchors.horizontalCenter:parent.horizontalCenter;y:parent.height+12; text:Missions.currentName; font.family:Theme.display; font.pixelSize:Theme.font(24); color:Theme.ink }
            }
            Repeater {
                id:stars; model:Missions.list.slice(0,9)
                SelectionHover {
                    id:star; required property var modelData; required property int index
                    readonly property real angle:index*2*Math.PI/Math.max(5,stars.count)-Math.PI/2
                    x:chart.width/2+Math.cos(angle)*chart.r-width/2; y:chart.height/2+Math.sin(angle)*chart.r-16
                    width:130; height:68; hoverEnabled:true; cursorShape:Qt.PointingHandCursor
                    onPointerMoved:sky.selected=index
                    onClicked:Missions.go(modelData)
                    Rectangle { x:parent.width/2-5; y:11; width:10; height:10; radius:5; color:Missions.currentName===Missions.label(star.modelData) ? Theme.accent2 : Theme.accent; scale:star.containsMouse ? 1.6 : 1; Behavior on scale { NumberAnimation { duration:Theme.fast } } }
                    Rectangle { x:parent.width/2-13; y:3; width:26; height:26; radius:13; color:"transparent"; border.width:1; border.color:Theme.a(Theme.accent,star.containsMouse ? 0.7 : 0.20) }
                    Rectangle { x:parent.width/2-20;y:-4;width:40;height:40;radius:20;color:"transparent";border.width:1;border.color:Theme.a(Theme.accent2,0.18);opacity:Missions.currentName===Missions.label(star.modelData) ? 1 : 0;Behavior on opacity { NumberAnimation { duration:Theme.base } } }
                    Text { y:38; width:parent.width; horizontalAlignment:Text.AlignHCenter; text:Missions.label(star.modelData); elide:Text.ElideRight; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.ink }
                }
            }
        }
        Column {
            width:window.width*0.24; x:window.width*0.70; y:window.height*0.30; spacing:20
            Text { text:"IN THE LIGHT"; color:Theme.accent2; font.family:Theme.mono; font.pixelSize:Theme.font(10); font.letterSpacing:2 }
            Text { width:parent.width; text:Missions.list[sky.selected] ? Missions.label(Missions.list[sky.selected]) : "Home"; color:Theme.ink; font.family:Theme.display; font.pixelSize:Theme.font(38); wrapMode:Text.WordWrap }
            Text { width:parent.width; text:Missions.list[sky.selected] ? Missions.goalOf(Missions.list[sky.selected]) || "An open possibility. Give it a purpose." : "An open possibility."; color:Theme.soft; font.family:Theme.ui; font.pixelSize:Theme.font(14); wrapMode:Text.WordWrap }
            Rectangle { width:parent.width; height:1; color:Theme.a(Theme.line,0.25) }
            AgentPresence { shell:sky.shell;quiet:true;maximumWidth:parent.width }
            DetailLink { text:"✦  Begin a mission"; baseColor:Theme.accent; font.family:Theme.ui; font.pixelSize:Theme.font(13); onClicked:sky.shell.createMission() }
            DetailLink { text:"Connections & controls ↗"; baseColor:Theme.accent; font.family:Theme.ui; font.pixelSize:Theme.font(13); onClicked:sky.shell.openControls() }
        }
    }
}
