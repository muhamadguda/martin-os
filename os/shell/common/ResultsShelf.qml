import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:shelf
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var items:[]
    property string filter:"mission"
    property string receipt:""
    property string savedReceipt:""
    property string action:"list"
    property string payload:""
    property bool refreshQueued:false
    property var selected:null
    property var testGeometry:({})
    readonly property var shown:items.filter(item=>filter==="all" || filter==="mission" && item.mission===Missions.currentName || filter==="unassigned" && !item.mission)
    function show(){open=true;savedReceipt="";receipt="Reading saved results…";refresh()}
    function refresh(){if(worker.running){refreshQueued=true;return};action="list";worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.result_shelf","list"];worker.stdinEnabled=false;worker.running=true}
    function fileSelected(unassign){if(!selected || worker.running)return;action="file";payload=JSON.stringify(Object.assign({},selected,{mission:unassign ? "" : Missions.currentName,unassign:!!unassign}));worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.result_shelf","file"];worker.stdinEnabled=true;worker.running=true}
    Process {id:worker
        onStarted:if(shelf.action==="file"){write(shelf.payload);stdinEnabled=false}
        onExited:Qt.callLater(()=>{if(shelf.refreshQueued){shelf.refreshQueued=false;shelf.refresh()}})
        stdout:StdioCollector {onStreamFinished:{try{const reply=JSON.parse(text);if(shelf.action==="list" && reply.ok){shelf.items=reply.items;shelf.selected=shelf.selected ? shelf.items.find(item=>item.id===shelf.selected.id) || null : null;shelf.receipt=shelf.savedReceipt || reply.status}else{shelf.receipt=reply.text || "Could not save this result.";if(reply.ok){shelf.savedReceipt=shelf.receipt;shelf.refreshQueued=true}}}catch(e){shelf.receipt="Saved results could not be read."}}}
    }
    PanelWindow {
        id:window;screen:shelf.screenModel;visible:shelf.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-results"
        WlrLayershell.keyboardFocus:shelf.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>closeButton.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.68)}
        MouseArea {anchors.fill:parent;onClicked:shelf.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(1040,parent.width-48);height:parent.height-48
            color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.line,.25)
            SurfaceDetail {anchors.fill:parent;radius:pane.radius}
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:shelf.open=false
            Column {
                id:header;x:24;y:24;width:parent.width-48;spacing:12
                Row {width:parent.width
                    Text {width:parent.width-closeButton.width;text:"Mission results";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:closeButton;text:"Close";onClicked:shelf.open=false}
                }
                Text {width:parent.width;text:"Keep the outcome, return to the source.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                Flow {width:parent.width;spacing:8
                    ActionButton {id:missionFilter;text:Missions.currentName;primary:shelf.filter==="mission";onClicked:shelf.filter="mission"}
                    ActionButton {id:allFilter;text:"All results";primary:shelf.filter==="all";onClicked:shelf.filter="all"}
                    ActionButton {id:unassignedFilter;text:"Unassigned";primary:shelf.filter==="unassigned";onClicked:shelf.filter="unassigned"}
                    ActionButton {id:refreshButton;text:"Refresh";enabled:!worker.running;onClicked:shelf.refresh()}
                }
            }
            ListView {
                id:list;x:24;y:header.y+header.height+20;width:parent.width-48;height:footer.y-y-16
                model:shelf.shown;spacing:10;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Text {anchors.centerIn:parent;visible:!shelf.shown.length;text:worker.running ? "Reading saved results…" : shelf.filter==="mission" ? "No saved results in this mission yet.\nBrowse All results to file an existing outcome here." : "No saved results here yet.";horizontalAlignment:Text.AlignHCenter;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.dim}
                delegate:Rectangle {
                    id:row;required property var modelData
                    width:list.width;height:rowContent.implicitHeight+30;radius:Theme.upper ? 2 : 16
                    color:shelf.selected && shelf.selected.id===modelData.id ? Theme.a(Theme.accent,.13) : Theme.surface
                    border.width:1;border.color:Theme.a(Theme.line,.14)
                    Column {id:rowContent;x:16;y:15;width:parent.width-32;spacing:8
                        Text {width:parent.width;text:row.modelData.title;textFormat:Text.PlainText;font.family:Theme.display;font.pixelSize:Theme.font(19);color:Theme.ink;maximumLineCount:2;elide:Text.ElideRight;wrapMode:Text.WordWrap}
                        Text {width:parent.width;visible:!!text;text:row.modelData.sub;textFormat:Text.PlainText;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft;maximumLineCount:2;elide:Text.ElideRight;wrapMode:Text.WordWrap}
                        Text {width:parent.width;text:(row.modelData.mission || "Unassigned")+" · "+(row.modelData.created || new Date(row.modelData.modified*1000).toLocaleString());textFormat:Text.PlainText;font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.dim}
                        Row {spacing:8
                            ActionButton {id:readButton;text:"Read result";primary:true;onClicked:{shelf.selected=row.modelData;shelf.shell.inspectResource(row.modelData)}}
                            ActionButton {id:fileButton;text:row.modelData.mission===Missions.currentName ? "Saved here" : "Keep in "+Missions.currentName;enabled:!worker.running && row.modelData.mission!==Missions.currentName;onClicked:{shelf.selected=row.modelData;shelf.fileSelected(false)}}
                            ActionButton {id:unassignButton;text:"Unassign";visible:!!row.modelData.mission;enabled:!worker.running;onClicked:{shelf.selected=row.modelData;shelf.fileSelected(true)}}
                        }
                    }
                    property alias unassignAction:unassignButton
                    property alias readAction:readButton
                    property alias fileAction:fileButton
                }
            }
            Column {id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:8
                Text {width:parent.width;text:shelf.receipt;textFormat:Text.PlainText;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;wrapMode:Text.WordWrap}
                Text {width:parent.width;text:"Older results stay Unassigned until you choose a mission.";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.faint;wrapMode:Text.WordWrap}
            }
        }
    }
    Timer {interval:120;repeat:true;running:shelf.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};const rows=[];for(let i=0;i<list.count;i++){const row=list.itemAtIndex(i);if(row)rows.push({id:row.modelData.id,read:point(row.readAction),file:point(row.fileAction),unassign:point(row.unassignAction)})}shelf.testGeometry={open:shelf.open,ready:!worker.running,filter:shelf.filter,mission:Missions.currentName,items:shelf.shown,rows:rows,all:point(allFilter),unassigned:point(unassignedFilter),current:point(missionFilter),refresh:point(refreshButton),receipt:shelf.receipt}}}
}
