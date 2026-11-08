pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:dock
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var rows:[]
    property string token:""
    property var review:null
    property string message:""
    property string payload:""
    property var testGeometry:({})
    readonly property bool busy:worker.running
    function show(){if(shell.screenLocked)return;open=true;token="";review=null;testGeometry={};request({action:"list"});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(busy)return;token="";review=null;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    function amount(n){return n===null ? "Space unavailable" : n>=1073741824 ? (n/1073741824).toFixed(1)+" GB" : (n/1048576).toFixed(0)+" MB"}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.device_dock"]
        onStarted:{write(dock.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);dock.message=r.text || "";dock.token=r.token || "";dock.review=r.review || null;if(r.rows)dock.rows=r.rows;else if(!r.ok)dock.rows=[]}catch(e){dock.rows=[];dock.token="";dock.message="Device response unavailable. Refresh to inspect storage."}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0){dock.token="";dock.message="Device worker stopped. Refresh to inspect storage."}}
    }
    PanelWindow {id:scene;screen:dock.screenModel;visible:dock.open && !dock.shell.screenLocked;color:"transparent";anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-device-dock";WlrLayershell.keyboardFocus:dock.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:dock.open=false
            Column {id:header;width:parent.width;spacing:14
                Row {width:parent.width;spacing:16
                    Text {width:parent.width-back.width-16;text:"Device dock";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:dock.open=false}
                }
                Text {width:parent.width;textFormat:Text.PlainText;text:dock.message || "Reading connected storage…";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                Flow {width:parent.width;spacing:10
                    ActionButton {id:refresh;text:"Refresh devices";enabled:!dock.busy;onClicked:dock.request({action:"list"})}
                    ActionButton {id:apply;text:dock.review && dock.review.mode==="unmount" ? "Unmount reviewed volume" : "Mount reviewed volume";primary:true;enabled:!!dock.token && !dock.busy;onClicked:{const token=dock.token;dock.request({action:"apply",token:token})}}
                }
                Text {width:parent.width;visible:!!dock.review;text:dock.review ? dock.review.volume.label+" · "+dock.review.volume.device+" · "+dock.review.volume.uuid : "";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent}
            }
            Flickable {id:list;y:header.height+24;width:parent.width;height:Math.max(0,pane.height-y);contentHeight:cards.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:cards;width:list.width-14;spacing:18
                    Text {width:parent.width;visible:!dock.rows.length;text:dock.busy ? "Checking devices…" : "No removable volumes are available. Internal system storage stays outside this view.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.dim}
                    Repeater {id:volumes;model:dock.rows
                        delegate:Rectangle {id:card;required property var modelData;width:cards.width;height:content.implicitHeight+32;radius:Theme.corner("item",12);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.2)
                            Column {id:content;x:16;y:16;width:parent.width-32;spacing:12
                                Text {width:parent.width;text:card.modelData.label;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.display;font.pixelSize:Theme.font(21);color:Theme.ink}
                                Text {width:parent.width;text:dock.amount(card.modelData.size)+" · "+card.modelData.filesystem+(card.modelData.readOnly ? " · Read only" : "")+"\n"+card.modelData.device;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                                Text {width:parent.width;visible:card.modelData.mounts.length>0;text:card.modelData.mounts.join("\n")+"\n"+dock.amount(card.modelData.free)+" available";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                                Flow {width:parent.width;spacing:10
                                    ActionButton {id:change;text:card.modelData.mounts.length ? "Review unmount" : "Review mount";enabled:!dock.busy;onClicked:dock.request({action:"preview",id:card.modelData.id,mode:card.modelData.mounts.length ? "unmount" : "mount"})}
                                    ActionButton {id:folder;text:"Open folder";visible:card.modelData.mounts.length>0;enabled:!dock.busy;onClicked:dock.request({action:"open",id:card.modelData.id})}
                                }
                            }
                            function points(){const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};return {id:modelData.id,mounted:modelData.mounts.length>0,change:point(change),folder:point(folder)}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:dock.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const p=apply.mapToItem(null,apply.width/2,apply.height/2);const r=refresh.mapToItem(null,refresh.width/2,refresh.height/2);dock.testGeometry={open:dock.open,busy:dock.busy,message:dock.message,token:dock.token,review:dock.review,rows:dock.rows,volumes:Array.from({length:volumes.count},(_,i)=>volumes.itemAt(i).points()),apply:{x:p.x,y:p.y},refresh:{x:r.x,y:r.y}}}}
    }
}
