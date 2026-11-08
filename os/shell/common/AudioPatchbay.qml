pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:bay
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var ports:[]
    property var links:[]
    property string outputSerial:""
    property string inputSerial:""
    property string token:""
    property var review:null
    property string message:""
    property string payload:""
    property var testGeometry:({})
    readonly property bool busy:worker.running
    function show(){if(shell.screenLocked)return;open=true;token="";review=null;testGeometry={};request({action:"list"});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(busy)return;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    function select(p){token="";review=null;if(p.direction==="out")outputSerial=p.serial;else inputSerial=p.serial}
    function label(id){const p=ports.find(p=>p.id===id);return p ? p.device+" / "+p.name+" ("+p.channel+")" : "Unavailable port"}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.audio_patchbay"]
        onStarted:{write(bay.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);bay.message=r.text || "";bay.token=r.token || "";bay.review=r.review || null;if(r.ports){bay.ports=r.ports;bay.links=r.links;if(!r.ports.some(p=>p.serial===bay.outputSerial))bay.outputSerial="";if(!r.ports.some(p=>p.serial===bay.inputSerial))bay.inputSerial=""}}catch(e){bay.token="";bay.review=null;bay.message="Audio response unavailable. Refresh to inspect the current graph."}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0){bay.token="";bay.message="Audio worker stopped. Refresh to inspect the current graph."}}
    }
    component PortList: Flickable {
        id:column
        required property string direction
        contentHeight:rows.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
        Controls.ScrollBar.vertical:SurfaceScrollBar {}
        Column {id:rows;width:column.width-12;spacing:10
            Text {text:column.direction==="out" ? "Outputs · sound comes from here" : "Inputs · sound goes here";font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.accent}
            Repeater {id:portRows;model:bay.ports.filter(p=>p.direction===column.direction)
                delegate:Rectangle {id:card;required property var modelData;width:rows.width;height:76;radius:Theme.corner("item",10);color:Theme.surface;border.width:1;border.color:(modelData.serial===bay.outputSerial || modelData.serial===bay.inputSerial) ? Theme.accent : Theme.a(Theme.line,.2)
                    Column {x:12;y:12;width:parent.width-pick.width-36;spacing:6
                        Text {width:parent.width;text:card.modelData.device;textFormat:Text.PlainText;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink}
                        Text {width:parent.width;text:card.modelData.name+" · "+card.modelData.channel;textFormat:Text.PlainText;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    }
                    ActionButton {id:pick;anchors.right:parent.right;anchors.rightMargin:12;anchors.verticalCenter:parent.verticalCenter;text:card.modelData.serial===bay.outputSerial || card.modelData.serial===bay.inputSerial ? "Selected" : "Select";primary:text==="Selected";enabled:!bay.busy;onClicked:bay.select(card.modelData)}
                    function point(){const p=pick.mapToItem(null,pick.width/2,pick.height/2);return {serial:modelData.serial,device:modelData.device,id:modelData.id,x:p.x,y:p.y}}
                }
            }
        }
        function points(){return Array.from({length:portRows.count},(_,i)=>portRows.itemAt(i).point())}
    }
    PanelWindow {id:scene;screen:bay.screenModel;visible:bay.open && !bay.shell.screenLocked;color:"transparent";anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-audio-patchbay";WlrLayershell.keyboardFocus:bay.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:bay.open=false
            Column {id:header;width:parent.width;spacing:14
                Row {width:parent.width;spacing:16
                    Text {width:parent.width-back.width-16;text:"Audio patchbay";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:bay.open=false}
                }
                Text {width:parent.width;text:bay.message || "Loading the current audio graph…";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                Flow {width:parent.width;spacing:10
                    ActionButton {id:refresh;text:"Refresh";enabled:!bay.busy;onClicked:{bay.token="";bay.review=null;bay.request({action:"list"})}}
                    ActionButton {id:preview;text:"Review connection";primary:true;enabled:!!bay.outputSerial && !!bay.inputSerial && !bay.busy;onClicked:{bay.token="";bay.request({action:"preview",mode:"connect",output:bay.outputSerial,input:bay.inputSerial})}}
                    ActionButton {id:apply;text:bay.review && bay.review.mode==="disconnect" ? "Disconnect reviewed link" : "Connect reviewed ports";enabled:!!bay.token && !bay.busy;onClicked:{const token=bay.token;bay.token="";bay.request({action:"apply",token:token})}}
                }
                Text {width:parent.width;visible:!!bay.review;text:bay.review ? (bay.review.mode==="connect" ? "Connect: " : "Disconnect: ")+bay.label(bay.review.output.id)+" → "+bay.label(bay.review.input.id) : "";textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent}
            }
            Row {id:choices;y:header.height+20;width:parent.width;height:Math.max(100,pane.height-y-184);spacing:24
                PortList {id:outputs;width:(parent.width-24)/2;height:parent.height;direction:"out"}
                PortList {id:inputs;width:(parent.width-24)/2;height:parent.height;direction:"in"}
            }
            Flickable {id:connections;anchors {left:parent.left;right:parent.right;bottom:parent.bottom}height:164;contentHeight:linkRows.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:linkRows;width:connections.width-12;spacing:10
                    Text {text:"Current connections · "+bay.links.length;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.accent}
                    Repeater {id:connectionRows;model:bay.links
                        delegate:Row {id:connection;required property var modelData;width:linkRows.width;spacing:12
                            Text {width:parent.width-disconnect.width-12;height:Math.max(40,implicitHeight);text:bay.label(connection.modelData.output)+" → "+bay.label(connection.modelData.input)+" · "+connection.modelData.state;textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.ink}
                            ActionButton {id:disconnect;text:"Review disconnect";enabled:!bay.busy;onClicked:{bay.token="";bay.request({action:"preview",mode:"disconnect",link:connection.modelData.serial})}}
                            function point(){const p=disconnect.mapToItem(null,disconnect.width/2,disconnect.height/2);return {serial:modelData.serial,x:p.x,y:p.y}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:bay.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};bay.testGeometry={open:bay.open,busy:bay.busy,message:bay.message,token:bay.token,ports:bay.ports,links:bay.links,outputSerial:bay.outputSerial,inputSerial:bay.inputSerial,outputs:outputs.points(),inputs:inputs.points(),disconnect:Array.from({length:connectionRows.count},(_,i)=>connectionRows.itemAt(i).point()),preview:point(preview),apply:point(apply),refresh:point(refresh)}}}
    }
}
