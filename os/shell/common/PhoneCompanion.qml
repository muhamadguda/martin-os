pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:phone
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var devices:[]
    property string state:"unknown"
    property string token:""
    property var review:null
    property string url:""
    property string qr:""
    property real expires:0
    property real clock:Date.now()/1000
    property string message:""
    property string payload:""
    property var testGeometry:({})
    readonly property bool busy:worker.running
    readonly property bool linkValid:!!url && expires>clock
    onOpenChanged:if(!open){url="";qr="";token="";review=null}
    function show(){if(shell.screenLocked)return;open=true;token="";review=null;url="";qr="";testGeometry={};request({action:"list"});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(busy)return;token="";review=null;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,Quickshell.env("MARTIN_PYTHON") || Quickshell.env("HOME")+"/.local/share/martin/venv/bin/python","-m","martin.phone_companion"]
        onStarted:{write(phone.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);phone.message=r.text || "";phone.token=r.token || "";phone.review=r.review || null;if(r.state){phone.state=r.state;if(r.state!=="active"){phone.url="";phone.qr=""}}if(r.devices)phone.devices=r.devices;if(r.url && phone.open && !phone.shell.screenLocked){phone.url=r.url;phone.qr=r.qr || "";phone.expires=r.expires}if(phone.payload.indexOf('cancelPairs')>=0){phone.url="";phone.qr=""}}catch(e){phone.token="";phone.message="Companion response unavailable. Refresh to inspect it."}}}
        onExited:(code,status)=>{if(code!==0){phone.token="";phone.message="Companion worker stopped. Check that Martin's Python environment is installed."}}
    }
    Timer {interval:1000;repeat:true;running:phone.open;onTriggered:{phone.clock=Date.now()/1000;if(phone.url && !phone.linkValid){phone.url="";phone.qr=""}}}
    PanelWindow {screen:phone.screenModel;visible:phone.open && !phone.shell.screenLocked;anchors {top:true;bottom:true;left:true;right:true}exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-phone-companion";WlrLayershell.keyboardFocus:phone.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:phone.open=false
            Row {id:heading;width:parent.width;spacing:16
                Text {width:parent.width-back.width-16;text:"Phone companion";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                ActionButton {id:back;text:"Return";onClicked:phone.open=false}
            }
            Flickable {id:list;y:heading.height+20;width:parent.width;height:Math.max(0,pane.height-y);contentHeight:content.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:content;width:list.width-14;spacing:18
                    Text {width:parent.width;text:phone.message || "Reading the companion…";textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                    Text {width:parent.width;text:"HTTPS companion · "+phone.state;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.accent}
                    Flow {width:parent.width;spacing:10
                        ActionButton {id:refresh;text:"Refresh";enabled:!phone.busy;onClicked:phone.request({action:"list"})}
                        ActionButton {id:service;text:phone.state==="active" ? "Review stop" : "Review start";enabled:!phone.busy;onClicked:phone.request({action:"preview",mode:phone.state==="active" ? "stop" : "start"})}
                        ActionButton {id:pair;text:"Create pairing link";primary:true;enabled:phone.state==="active" && !phone.busy;onClicked:phone.request({action:"pair"})}
                        ActionButton {id:apply;text:"Apply reviewed change";enabled:!!phone.token && !phone.busy;onClicked:{const token=phone.token;phone.request({action:"apply",token:token})}}
                    }
                    Column {width:parent.width;spacing:12;visible:phone.linkValid
                        Text {width:parent.width;text:"One use · expires in "+Math.max(0,Math.ceil(phone.expires-phone.clock))+" seconds";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.accent}
                        Image {width:180;height:180;source:phone.qr;visible:!!phone.qr;fillMode:Image.PreserveAspectFit}
                        Controls.TextArea {id:link;width:parent.width;text:phone.url;readOnly:true;selectByMouse:true;wrapMode:TextEdit.WrapAnywhere;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);background:Rectangle {color:Theme.surface;radius:Theme.corner("item",12)} Accessible.name:"One-use pairing link"}
                        Flow {width:parent.width;spacing:10
                            ActionButton {id:copy;text:"Copy pairing link";enabled:!phone.busy;onClicked:phone.request({action:"copyLink",url:phone.url})}
                            ActionButton {id:cancel;text:"Cancel unused links";enabled:!phone.busy;onClicked:phone.request({action:"cancelPairs"})}
                        }
                    }
                    Text {width:parent.width;text:phone.devices.length ? "Paired devices" : "No paired devices. Start the companion and create a link to add your phone.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.ink}
                    Repeater {id:paired;model:phone.devices
                        delegate:Row {id:row;required property var modelData;width:content.width;spacing:16
                            Text {width:parent.width-revoke.width-16;text:row.modelData.name;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(16);color:Theme.ink}
                            ActionButton {id:revoke;text:"Review revoke";enabled:!phone.busy;onClicked:phone.request({action:"preview",mode:"revoke",name:row.modelData.name})}
                            function point(){const p=revoke.mapToItem(null,revoke.width/2,revoke.height/2);return {name:modelData.name,x:p.x,y:p.y}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:phone.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};phone.testGeometry={open:phone.open,busy:phone.busy,state:phone.state,message:phone.message,token:phone.token,linkValid:phone.linkValid,devices:phone.devices,back:point(back),pane:{width:pane.width,height:pane.height},service:point(service),pair:point(pair),apply:point(apply),cancel:point(cancel),refresh:point(refresh),revoke:Array.from({length:paired.count},(_,i)=>paired.itemAt(i).point())}}}
    }
}
