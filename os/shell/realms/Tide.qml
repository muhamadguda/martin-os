pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Scope {
    id:tide
    required property var screenModel
    required property var shell
    property int remaining:25*60
    property bool focusing:false
    function openIntent() { intent.toggle() }
    function closeIntent() { intent.open=false }
    Timer { interval:1000; repeat:true; running:tide.focusing && tide.remaining>0; onTriggered: { tide.remaining--; if(tide.remaining===0) tide.focusing=false } }
    RealmSeat { screenModel:tide.screenModel; shell:tide.shell; onActivated:origin=>tide.shell.openIntent(origin) }
    RealmIntent { id:intent; screenModel:tide.screenModel; shell:tide.shell }
    TideSheet { screenModel:tide.screenModel; shell:tide.shell }
    PanelWindow {
        id:shore
        screen:tide.screenModel
        anchors { top:true; bottom:true; left:true; right:true }
        exclusionMode:ExclusionMode.Ignore; color:"transparent"
        WlrLayershell.layer:WlrLayer.Bottom; WlrLayershell.namespace:"martin-tide"
        Row {
            x:48; y:38; spacing:24
            Text { text:"T I D E"; color:Theme.accent; font.family:Theme.ui; font.pixelSize:Theme.font(12); font.letterSpacing:4 }
            Text { text:Qt.formatDate(Now.now,"dddd, d MMMM"); color:Theme.dim; font.family:Theme.ui; font.pixelSize:Theme.font(12) }
        }
        Text { anchors.top:parent.top; anchors.right:parent.right; anchors.margins:40; text:Now.hhmm; font.family:Theme.display; font.pixelSize:Theme.font(22); color:Theme.dim; MouseArea { anchors.fill:parent; onClicked:tide.shell.openControls() } }
        Column {
            width:Math.min(780,shore.width-120); x:(shore.width-width)/2; y:shore.height*0.22; spacing:18
            Text { width:parent.width; horizontalAlignment:Text.AlignHCenter; text:tide.focusing ? "THIS IS YOUR TIME" : "LET THE REST WAIT"; font.family:Theme.ui; font.pixelSize:Theme.font(11); font.letterSpacing:3; color:Theme.accent }
            Text {
                width:parent.width; text:Missions.currentName==="Home" ? "Room to\nbegin again." : Missions.currentName+"."
                font.family:Theme.display; font.pixelSize:Theme.font(Math.min(92,shore.width*0.075)); font.weight:Font.Light; lineHeight:0.95; color:Theme.ink
                wrapMode:Text.WordWrap; maximumLineCount:2; elide:Text.ElideRight
                horizontalAlignment:Text.AlignHCenter
                MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onClicked:tide.shell.openMissions() }
            }
            Text { width:parent.width; horizontalAlignment:Text.AlignHCenter; text:Missions.goalOf(Missions.current) || "One intention. All the space it needs."; font.family:Theme.ui; font.pixelSize:Theme.font(18); color:Theme.soft; wrapMode:Text.WordWrap }
            Row {
                anchors.horizontalCenter:parent.horizontalCenter
                spacing:24
                Text {
                    text:tide.focusing ? "Pause · "+Now.pad(Math.floor(tide.remaining/60))+":"+Now.pad(tide.remaining%60) : tide.remaining<1500 ? "Continue your quiet interval ↗" : "Take 25 quiet minutes ↗"
                    font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.accent
                    MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onClicked:tide.focusing=!tide.focusing }
                }
                DetailLink { visible:tide.remaining<1500; text:"Begin again"; font.family:Theme.ui; font.pixelSize:Theme.font(14); baseColor:Theme.dim; onClicked: { tide.remaining=1500; tide.focusing=false } }
            }
            Text { width:parent.width; horizontalAlignment:Text.AlignHCenter; visible:tide.focusing; text:"A gentle timer. Your apps and notifications stay available."; font.family:Theme.ui; font.pixelSize:Theme.font(11); color:Theme.dim }
            Rectangle {
                anchors.horizontalCenter:parent.horizontalCenter;width:180;height:2;radius:1
                visible:tide.remaining<1500;color:Theme.a(Theme.accent,0.12)
                Rectangle { width:parent.width*(1-tide.remaining/1500);height:2;radius:1;color:Theme.accent;Behavior on width { NumberAnimation { duration:Theme.motion(600);easing.type:Easing.OutCubic } } }
            }
        }
        Column {
            x:shore.width*0.10; y:shore.height*0.73; spacing:14
            AgentPresence { shell:tide.shell;quiet:true;maximumWidth:Math.min(420,shore.width*0.6) }
            Row {
                spacing:24
                Repeater {
                    model:Apps.frequent.slice(0,4)
                    MouseArea {
                        id:app; required property var modelData
                        width:appName.implicitWidth+34; height:32; hoverEnabled:true; cursorShape:Qt.PointingHandCursor
                        onClicked:Apps.launch(modelData)
                        IconImage { implicitSize:22; anchors.verticalCenter:parent.verticalCenter; source:Apps.iconFor(app.modelData.id) }
                        Text { id:appName; x:32; anchors.verticalCenter:parent.verticalCenter; text:app.modelData.name; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:app.containsMouse ? Theme.accent : Theme.soft }
                    }
                }
            }
        }
        Column {
            anchors.right:parent.right; anchors.bottom:parent.bottom; anchors.margins:40; spacing:12
            DetailLink { text:"Connections & controls ↗"; baseColor:Theme.accent; font.family:Theme.ui; font.pixelSize:Theme.font(13); onClicked:tide.shell.openControls() }
            DetailLink { text:"Another place ↗"; baseColor:Theme.dim; font.family:Theme.ui; font.pixelSize:Theme.font(13); onClicked:tide.shell.openMissions() }
        }
        Canvas {
            id:tideWaves
            anchors.fill:parent; z:-1
            onWidthChanged:requestPaint(); onHeightChanged:requestPaint()
            Connections { target:Theme;function onCChanged() { tideWaves.requestPaint() } }
            onPaint: {
                const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.lineWidth=1
                for(let n=0;n<6;n++) { g.globalAlpha=0.025+n*0.01;g.beginPath();for(let x=0;x<=width;x+=8) { const y=height*(0.60+n*0.06)+Math.sin(x/220+n*0.45)*18; x===0 ? g.moveTo(x,y) : g.lineTo(x,y) } g.stroke() }
            }
        }
    }
}
