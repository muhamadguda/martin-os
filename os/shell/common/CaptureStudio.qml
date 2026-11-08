pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:studio
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    readonly property bool locked:shell.screenLocked
    onLockedChanged:if(locked){open=false;shutter.stop();selected=null;items=[];message=""}
    property var items:[]
    property var selected:null
    property string message:""
    property string payload:""
    property string action:"history"
    property var testGeometry:({})
    readonly property bool busy:worker.running || shutter.running
    function show(){if(locked)return;open=true;testGeometry={};message="Capture this screen or choose a region. Images stay on this computer.";request({action:"history"});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(worker.running)return;action=value.action;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    function capture(mode){if(busy || locked)return;payload=JSON.stringify({action:"capture",mode:mode,output:screenModel.name});action="capture";open=false;shutter.restart()}
    Timer {id:shutter;interval:350;onTriggered:{if(studio.locked)return;worker.stdinEnabled=true;worker.running=true}}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.capture_studio"]
        onStarted:{write(studio.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{if(studio.locked)return;try{const r=JSON.parse(text);studio.message=r.text || "";if(r.items){studio.items=r.items;if(!studio.selected && r.items.length)studio.selected=r.items[0]}if(r.item){studio.selected=r.item;studio.items=[r.item].concat(studio.items).slice(0,50)}if(studio.action==="capture"){studio.open=true;Qt.callLater(()=>pane.forceActiveFocus())}}catch(e){studio.message="No capture result received.";if(studio.action==="capture")studio.open=true}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0 && !studio.locked){studio.message="The capture worker stopped. Existing captures remain available.";if(studio.action==="capture")studio.open=true}}
    }
    PanelWindow {id:scene;screen:studio.screenModel;visible:studio.open;color:"transparent";anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-capture-studio";WlrLayershell.keyboardFocus:studio.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:studio.open=false
            Row {id:heading;width:parent.width;spacing:16
                Text {width:parent.width-back.width-16;text:"Capture studio";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                ActionButton {id:back;text:"Return";onClicked:studio.open=false}
            }
            Flickable {id:composer;x:0;y:heading.height+24;width:Math.min(360,pane.width*.32);height:pane.height-y;contentHeight:actions.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:actions;width:composer.width-12;spacing:16
                    Text {width:parent.width;text:studio.message;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                    ActionButton {id:screenCapture;text:"Capture this screen";primary:true;enabled:!studio.busy;onClicked:studio.capture("screen")}
                    ActionButton {id:region;text:"Choose a region";enabled:!studio.busy;onClicked:studio.capture("region")}
                    Text {width:parent.width;text:"The studio hides before capture. Press Escape to cancel region selection.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    Rectangle {width:parent.width;height:1;color:Theme.a(Theme.line,.2)}
                    ActionButton {id:copy;text:"Copy PNG";enabled:!!studio.selected && !studio.busy;onClicked:studio.request({action:"copy",path:studio.selected.path})}
                    Text {width:parent.width;text:"Export a copy";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                    Rectangle {width:parent.width;height:44;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:destination.activeFocus ? Theme.accent : Theme.a(Theme.line,.25)
                        TextInput {id:destination;anchors.fill:parent;anchors.margins:12;clip:true;enabled:!studio.busy;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;activeFocusOnTab:true;maximumLength:4096;Accessible.name:"PNG export destination"}
                        Text {anchors.fill:parent;anchors.margins:12;visible:!destination.text;text:"Absolute destination path.png";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                    }
                    ActionButton {id:exportImage;text:"Export PNG";enabled:!!studio.selected && !!destination.text && !studio.busy;onClicked:studio.request({action:"export",path:studio.selected.path,destination:destination.text})}
                    Text {width:parent.width;text:"Existing files are never overwritten. Captures remain in your private local history.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    Text {text:"Recent captures";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                    ActionButton {text:"Refresh history";enabled:!studio.busy;onClicked:studio.request({action:"history"})}
                    Repeater {id:history;model:studio.items
                        delegate:ActionButton {required property var modelData;width:actions.width;text:Qt.formatDateTime(new Date(modelData.created*1000),"d MMM hh:mm:ss")+" · "+modelData.width+" × "+modelData.height;primary:studio.selected && studio.selected.path===modelData.path;onClicked:studio.selected=modelData}
                    }
                }
            }
            Item {x:composer.width+24;y:composer.y;width:pane.width-x;height:pane.height-y
                Text {id:caption;width:parent.width;text:studio.selected ? studio.selected.width+" × "+studio.selected.height+" pixels · "+Math.round(studio.selected.size/1024)+" KB" : "Your next capture appears here";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.accent}
                Rectangle {anchors {left:parent.left;right:parent.right;top:caption.bottom;topMargin:16;bottom:parent.bottom;bottomMargin:pathLabel.height+16}radius:Theme.corner("item",12);color:Theme.view;border.width:1;border.color:Theme.a(Theme.line,.2)
                    Image {id:preview;anchors.fill:parent;anchors.margins:12;source:studio.selected ? studio.selected.uri : "";fillMode:Image.PreserveAspectFit;asynchronous:true;cache:false}
                }
                Text {id:pathLabel;anchors.bottom:parent.bottom;width:parent.width;text:studio.selected ? studio.selected.path : "";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.dim}
            }
        }
        Timer {interval:150;repeat:true;running:studio.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};studio.testGeometry={open:studio.open,busy:studio.busy,message:studio.message,selected:studio.selected,items:studio.items,imageStatus:preview.status,screen:point(screenCapture),region:point(region),copy:point(copy),destination:point(destination),exportImage:point(exportImage)}}}
    }
}
