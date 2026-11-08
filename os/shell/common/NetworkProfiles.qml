pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:net
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var rows:[]
    property string token:""
    property var review:null
    property var trial:null
    property string message:""
    property string payload:""
    property var testGeometry:({})
    readonly property bool busy:worker.running
    property real clock:Date.now()/1000
    readonly property int seconds:trial ? Math.max(0,Math.ceil(trial.expires-clock)) : 0
    function show(){if(shell.screenLocked)return;open=true;token="";review=null;testGeometry={};request({action:"list"});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(busy)return;token="";review=null;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.network_profiles"]
        onStarted:{write(net.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);net.message=r.text || "";net.token=r.token || "";net.review=r.review || null;if(r.rows)net.rows=r.rows;if(r.trial!==undefined)net.trial=r.trial}catch(e){net.token="";net.message="Network response unavailable. Refresh to inspect the connection."}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0){net.token="";net.message="Network worker stopped. Refresh; an unconfirmed trial still returns automatically."}}
    }
    Timer {interval:1000;repeat:true;running:net.open && !!net.trial;onTriggered:net.clock=Date.now()/1000}
    Timer {interval:2000;repeat:true;running:net.open && !!net.trial;onTriggered:if(!net.busy)net.request({action:"list"})}
    PanelWindow {id:scene;screen:net.screenModel;visible:net.open && !net.shell.screenLocked;color:"transparent";anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-network-profiles";WlrLayershell.keyboardFocus:net.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:net.open=false
            Column {id:header;width:parent.width;spacing:14
                Row {width:parent.width;spacing:16
                    Text {width:parent.width-back.width-16;text:"Network profiles";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:net.open=false}
                }
                Text {width:parent.width;textFormat:Text.PlainText;text:net.message || "Reading saved connections…";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                Flow {width:parent.width;spacing:10
                    ActionButton {id:refresh;text:"Refresh profiles";enabled:!net.busy;onClicked:net.request({action:"list"})}
                    ActionButton {id:apply;text:"Try reviewed profile";visible:!net.trial;primary:true;enabled:!!net.token && !net.busy;onClicked:{const token=net.token;net.request({action:"apply",token:token})}}
                    ActionButton {id:keep;text:"Keep connection · "+net.seconds+"s";visible:!!net.trial;primary:true;enabled:!!net.trial && !net.busy && net.seconds>0;onClicked:net.request({action:"keep",checkpoint:net.trial.checkpoint})}
                    ActionButton {id:rollback;text:"Return to previous connection";visible:!!net.trial;enabled:!!net.trial && !net.busy;onClicked:net.request({action:"rollback",checkpoint:net.trial.checkpoint})}
                }
                Text {width:parent.width;visible:!!net.review || !!net.trial;text:net.review ? net.review.profile.name+" · "+net.review.profile.interface+" · "+net.review.profile.uuid : net.trial ? "Trying "+net.trial.profile.name+". Check that your apps can connect before keeping it." : "";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent}
            }
            Flickable {id:list;y:header.height+24;width:parent.width;height:Math.max(0,pane.height-y);contentHeight:cards.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:cards;width:list.width-14;spacing:16
                    Text {width:parent.width;visible:!net.rows.length;text:net.busy ? "Checking connections…" : "No compatible saved connections are available. Add a wired or Wi-Fi profile in network settings, then refresh.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.dim}
                    Repeater {id:profiles;model:net.rows
                        delegate:Rectangle {id:card;required property var modelData;width:cards.width;height:content.implicitHeight+32;radius:Theme.corner("item",12);color:Theme.surface;border.width:1;border.color:card.modelData.active ? Theme.accent : Theme.a(Theme.line,.2)
                            Column {id:content;x:16;y:16;width:parent.width-32;spacing:12
                                Text {width:parent.width;text:card.modelData.name;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.display;font.pixelSize:Theme.font(21);color:Theme.ink}
                                Text {width:parent.width;text:(card.modelData.kind==="802-11-wireless" ? "Wi-Fi" : "Wired")+" · "+card.modelData.interface+(card.modelData.active ? " · Active" : " · Saved");textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                                ActionButton {id:choose;text:card.modelData.active ? "Current connection" : "Review trial";enabled:!card.modelData.active && !net.busy && !net.trial;onClicked:net.request({action:"preview",id:card.modelData.id})}
                            }
                            function point(){const p=choose.mapToItem(null,choose.width/2,choose.height/2);return {id:modelData.id,active:modelData.active,x:p.x,y:p.y}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:net.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};net.testGeometry={open:net.open,busy:net.busy,message:net.message,token:net.token,trial:net.trial,rows:net.rows,profiles:Array.from({length:profiles.count},(_,i)=>profiles.itemAt(i).point()),apply:point(apply),keep:point(keep),rollback:point(rollback)}}}
    }
}
