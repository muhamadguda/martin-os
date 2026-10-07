pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Scope {
    id: atlas
    required property var screenModel
    required property var shell
    function openIntent() { intent.toggle() }
    function closeIntent() { intent.open=false }
    property var positions: ({})
    FileView { id:saved; path:Theme.home+"/.config/martin/os/atlas-map.json"; onLoaded: { try { atlas.positions=JSON.parse(text()) } catch(e) {} } }
    function place(name,x,y) { const map=Object.assign({},positions); map[name]={x:x,y:y}; positions=map; saved.setText(JSON.stringify(map)) }
    AtlasSheet { screenModel:atlas.screenModel;shell:atlas.shell;desktop:atlas }
    RealmSeat { screenModel:atlas.screenModel; shell:atlas.shell; onActivated:origin=>atlas.shell.openIntent(origin) }
    RealmIntent { id:intent; screenModel:atlas.screenModel; shell:atlas.shell }
    PanelWindow {
        id:map
        screen:atlas.screenModel
        anchors { top:true; bottom:true; left:true; right:true }
        exclusionMode:ExclusionMode.Ignore; color:"transparent"
        WlrLayershell.layer:WlrLayer.Bottom; WlrLayershell.namespace:"martin-atlas"
        Column {
            x:56; y:44; spacing:8
            Text { text:"A T L A S  /  YOUR WORK, MAPPED"; font.family:Theme.mono; font.pixelSize:Theme.font(11); font.letterSpacing:2; color:Theme.accent }
            Text { text:"Your work has a geography."; font.family:Theme.display; font.pixelSize:Theme.font(38); font.weight:Font.Medium; color:Theme.ink }
            Text { text:"Click a place to enter. Drag it to reshape your map."; font.family:Theme.ui; font.pixelSize:Theme.font(13); color:Theme.soft }
        }
        Text { anchors.top:parent.top; anchors.right:parent.right; anchors.margins:44; text:Now.hhmm+"  /  "+Qt.formatDate(Now.now,"ddd dd MMM"); font.family:Theme.mono; font.pixelSize:Theme.font(12); color:Theme.dim; MouseArea { anchors.fill:parent; onClicked:atlas.shell.openControls() } }
        Item {
            id:landscape
            x:48; y:map.height*0.22; width:map.width-96; height:map.height*0.59
            Canvas {
                id:routes; anchors.fill:parent
                onWidthChanged:requestPaint(); onHeightChanged:requestPaint()
                Connections { target:atlas; function onPositionsChanged() { routes.requestPaint() } }
                Connections { target:Missions; function onListChanged() { routes.requestPaint() } }
                onPaint: {
                    const g=getContext("2d"); g.reset(); g.strokeStyle=Theme.accent; g.lineWidth=1; g.globalAlpha=0.22
                    // Survey marks give the map a scale without turning it into a grid.
                    g.globalAlpha=0.09
                    for(let x=24;x<width;x+=96)for(let y=24;y<height;y+=96){g.beginPath();g.moveTo(x-3,y);g.lineTo(x+3,y);g.moveTo(x,y-3);g.lineTo(x,y+3);g.stroke()}
                    g.globalAlpha=0.22
                    for(let i=1;i<places.count;i++) {
                        const a=places.itemAt(i-1), b=places.itemAt(i); if(!a || !b) continue
                        g.beginPath(); g.moveTo(a.x+a.width/2,a.y+a.height/2)
                        g.bezierCurveTo(a.x+a.width/2+100,a.y+a.height/2,b.x+b.width/2-100,b.y+b.height/2,b.x+b.width/2,b.y+b.height/2); g.stroke()
                    }
                }
            }
            Repeater {
                id:places
                model:Missions.list.slice(0,8)
                delegate:Rectangle {
                    id:place
                    required property var modelData
                    required property int index
                    readonly property string name:Missions.label(modelData)
                    readonly property var located:atlas.positions[name]
                    readonly property bool current:Missions.currentName===name
                    x:Math.max(0,Math.min(landscape.width-width,located ? located.x*landscape.width : [0.10,0.38,0.68,0.53,0.02,0.78,0.23,0.55][index]*landscape.width))
                    y:Math.max(0,Math.min(landscape.height-height,located ? located.y*landscape.height : [0.25,0.02,0.32,0.67,0.66,0.02,0.70,0.36][index]*landscape.height))
                    width:Math.min(240,landscape.width*0.235); height:160; radius:12
                    scale:drag.pressed ? 1.025 : drag.containsMouse ? 1.012 : 1
                    z:drag.pressed ? 2 : current ? 1 : 0
                    Behavior on scale { NumberAnimation { duration:Theme.base;easing.type:Easing.OutCubic } }
                    color:current ? Theme.a(Theme.surface,0.90) : Theme.a(Theme.surface,0.35); border.width:1; border.color:current ? Theme.accent : "transparent"
                    Behavior on color { ColorAnimation { duration:Theme.base } }
                    Rectangle { x:16;y:0;width:parent.width-32;height:1;color:Theme.a(Theme.accent,place.current ? 0.55 : drag.containsMouse ? 0.32 : 0.10) }
                    Rectangle { x:0;y:16;width:2;height:parent.height-32;color:Theme.accent;opacity:place.current ? 0.65 : 0 }
                    onXChanged:routes.requestPaint(); onYChanged:routes.requestPaint()
                    MouseArea {
                        id:drag; anchors.fill:parent; hoverEnabled:true; cursorShape:pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        drag.target:place; drag.minimumX:0; drag.maximumX:landscape.width-place.width; drag.minimumY:0; drag.maximumY:landscape.height-place.height
                        property real startX:0; property real startY:0
                        onPressed: { startX=place.x; startY=place.y }
                        onReleased: {
                            if(Math.abs(place.x-startX)+Math.abs(place.y-startY)>5) atlas.place(place.name,place.x/landscape.width,place.y/landscape.height)
                            else Missions.go(place.modelData)
                        }
                    }
                    Column {
                        x:20; y:16; width:parent.width-40; spacing:9
                        Text { text:(place.current ? "● YOU ARE HERE" : "○ DESTINATION")+"  /  "+String(place.index+1).padStart(2,"0"); font.family:Theme.mono; font.pixelSize:Theme.font(9); color:Theme.accent }
                        Text { width:parent.width; text:place.name; font.family:Theme.display; font.pixelSize:Theme.font(24); font.weight:Font.Medium; elide:Text.ElideRight; color:Theme.ink }
                        Text { width:parent.width; text:Missions.goalOf(place.modelData) || "A place for what matters."; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.soft; elide:Text.ElideRight }
                        Row {
                            spacing:8
                            Repeater { model:Missions.windowsOf(place.modelData).slice(0,5); IconImage { implicitSize:22; source:Apps.iconFor(modelData.wayland ? modelData.wayland.appId : ""); MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onClicked: { Missions.go(place.modelData); Hyprland.dispatch("focuswindow "+Missions.address(modelData)) } } } }
                        }
                        Text { text:Missions.windowsOf(place.modelData).length+" apps inside"; font.family:Theme.mono; font.pixelSize:Theme.font(10); color:Theme.dim }
                    }
                }
            }
        }
        Row {
            x:56; y:map.height-124; spacing:32
            Repeater {
                model:[{title:"+ Create a place",run:()=>atlas.shell.createMission()},{title:"Connections & controls ↗",run:()=>atlas.shell.openControls()},{title:"Change your world ↗",run:()=>atlas.shell.openPicker()}]
                DetailLink { required property var modelData; text:modelData.title; baseColor:Theme.accent; font.family:Theme.ui; font.pixelSize:Theme.font(13); onClicked:modelData.run() }
            }
        }
        Text { anchors.right:parent.right; anchors.bottom:parent.bottom; anchors.margins:32; text:Missions.list.length+" PLACES  /  "+Brain.jobs.length+" AGENTS WORKING"; color:Theme.dim; font.family:Theme.mono; font.pixelSize:Theme.font(10) }
        AgentPresence { anchors.right:parent.right;anchors.bottom:parent.bottom;anchors.rightMargin:32;anchors.bottomMargin:56;shell:atlas.shell;maximumWidth:300 }
    }
}
