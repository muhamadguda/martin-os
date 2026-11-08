pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import QtMultimedia
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:peek
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string uri:""
    property var data:({})
    property string message:""
    property string payload:""
    property string requestedUri:""
    property var queued:null
    property var testGeometry:({})
    readonly property bool busy:worker.running || queued!==null
    function show(value){uri=value || "";data={};message="";path.text=uri;open=true;testGeometry={};if(uri)request(1);Qt.callLater(()=>pane.forceActiveFocus())}
    function localUri(value){value=value.trim();if(value.startsWith("~/"))value=Quickshell.env("HOME")+value.slice(1);return value.startsWith("/") ? "file://"+value.split("/").map(part=>encodeURIComponent(part)).join("/") : value}
    function inspectPath(){uri=localUri(path.text);data={};request(1)}
    function request(page){const value={uri:uri,page:page || 1};if(worker.running){queued=value;return}requestedUri=value.uri;payload=JSON.stringify(value);message="";worker.stdinEnabled=true;worker.running=true}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.file_peek"]
        onStarted:{write(peek.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{if(peek.requestedUri!==peek.uri)return;try {const reply=JSON.parse(text);if(reply.ok)peek.data=reply;else peek.message=reply.text || "This file could not be previewed."}catch(e){peek.message="This file could not be previewed."}}}
        onExited:{if(peek.queued!==null){const next=peek.queued;peek.queued=null;peek.uri=next.uri;Qt.callLater(()=>peek.request(next.page))}}
    }
    Timer {interval:12000;running:worker.running;onTriggered:{worker.running=false;peek.queued=null;peek.message="Preview took too long. Open this file in its default app."}}
    Process {id:opener;command:["xdg-open",peek.data.uri || ""]}
    MediaPlayer {id:player;source:peek.open && peek.data.media ? peek.data.media : "";audioOutput:AudioOutput {id:audio;volume:.6} videoOutput:video;autoPlay:false;onErrorOccurred:(error,errorString)=>{peek.message="Media playback is unavailable: "+errorString}}
    onOpenChanged:if(!open){player.stop();queued=null}
    function stamp(ms){const s=Math.floor(ms/1000);return Math.floor(s/60)+":"+String(s%60).padStart(2,"0")}
    PanelWindow {
        id:scene;screen:peek.screenModel;visible:peek.open;color:"transparent"
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-file-peek"
        WlrLayershell.keyboardFocus:peek.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.72)}
        MouseArea {anchors.fill:parent;onClicked:peek.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(1100,parent.width-48);height:parent.height-48;color:Theme.bg;radius:Theme.corner("dialog",20);border.width:1;border.color:Theme.a(Theme.line,.35);focus:true
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:peek.open=false
            Keys.onSpacePressed:event=>{if(peek.data.media && !path.activeFocus){player.playbackState===MediaPlayer.PlayingState ? player.pause() : player.play();event.accepted=true}}
            Column {id:header;x:24;y:24;width:parent.width-48;spacing:10
                Row {width:parent.width;spacing:12
                    Text {width:parent.width-back.width-12;text:peek.data.name || "File peek";textFormat:Text.PlainText;elide:Text.ElideRight;font.family:Theme.display;font.pixelSize:Theme.font(28);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:peek.open=false}
                }
                Row {width:parent.width;spacing:8
                    Rectangle {width:parent.width-inspect.width-8;height:42;color:Theme.view;radius:Theme.corner("field",8);border.width:1;border.color:Theme.a(Theme.line,.3)
                        TextInput {id:path;anchors.fill:parent;anchors.margins:10;maximumLength:4096;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;clip:true;activeFocusOnTab:true;Accessible.name:"Local file path";Keys.onReturnPressed:peek.inspectPath();Keys.onEscapePressed:peek.open=false
                            Text {visible:!path.text;text:"Drop a file, or enter its absolute path…";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                        }
                    }
                    ActionButton {id:inspect;text:"Peek";primary:true;enabled:!!path.text.trim() && !peek.busy;onClicked:peek.inspectPath()}
                }
                Text {width:parent.width;visible:!!peek.data.name;text:(peek.data.kind || "")+" · "+(peek.data.bytes || 0).toLocaleString()+" bytes · "+(peek.data.mime || "");font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim;elide:Text.ElideRight}
                Text {width:parent.width;visible:peek.message!=="" || peek.busy || !!peek.data.truncated;text:peek.busy ? "Preparing preview…" : peek.message || "This preview is limited. Open the default app for all content.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.accent}
            }
            Rectangle {id:view;x:24;y:header.y+header.height+16;width:parent.width-48;height:footer.y-y-16;color:Theme.view;radius:Theme.corner("field",8);clip:true
                Image {id:image;anchors.fill:parent;anchors.margins:8;source:peek.open ? peek.data.image || "" : "";sourceSize:Qt.size(1600,1600);fillMode:Image.PreserveAspectFit;asynchronous:true;cache:false;visible:!!peek.data.image;onStatusChanged:if(status===Image.Error)peek.message="The image preview could not be decoded."}
                Flickable {id:scroll;anchors.fill:parent;anchors.margins:16;visible:!!peek.data.body;contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds;Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    TextEdit {id:body;width:scroll.width-12;text:peek.data.body || "";textFormat:TextEdit.PlainText;font.family:Theme.mono;font.pixelSize:Theme.font(13);color:Theme.ink;readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;Keys.onEscapePressed:peek.open=false}
                }
                VideoOutput {id:video;anchors.fill:parent;visible:peek.data.kind==="video";fillMode:VideoOutput.PreserveAspectFit}
                Text {anchors.centerIn:parent;visible:peek.data.kind==="audio";text:"Audio preview\n"+peek.stamp(player.duration);font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.ink;horizontalAlignment:Text.AlignHCenter}
                Text {anchors.centerIn:parent;visible:!peek.data.name && !peek.busy;enabled:false;text:"Drop one local file here to peek.";font.family:Theme.ui;font.pixelSize:Theme.font(16);color:Theme.soft}
                DropArea {anchors.fill:parent;onEntered:drag=>drag.accepted=drag.hasUrls && drag.urls.length===1;onDropped:drop=>{if(drop.hasUrls && drop.urls.length===1){peek.uri=String(drop.urls[0]);path.text=peek.uri;peek.data={};peek.request(1);drop.accept(Qt.CopyAction)}else drop.accepted=false}}
            }
            Flow {id:footer;x:24;y:parent.height-height-20;width:parent.width-48;spacing:8
                ActionButton {id:defaultApp;text:"Open default app";enabled:!!peek.data.uri && !opener.running;onClicked:opener.running=true}
                ActionButton {id:previous;text:"Previous page";visible:peek.data.kind==="pdf";enabled:!peek.busy && peek.data.page>1;onClicked:peek.request(peek.data.page-1)}
                Text {height:40;verticalAlignment:Text.AlignVCenter;visible:peek.data.kind==="pdf";text:"Page "+(peek.data.page || 1)+" of "+(peek.data.pages || 1);font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                ActionButton {id:next;text:"Next page";visible:peek.data.kind==="pdf";enabled:!peek.busy && peek.data.page<peek.data.pages;onClicked:peek.request(peek.data.page+1)}
                ActionButton {id:play;text:player.playbackState===MediaPlayer.PlayingState ? "Pause" : "Play";visible:!!peek.data.media;enabled:!peek.busy;onClicked:player.playbackState===MediaPlayer.PlayingState ? player.pause() : player.play()}
                Controls.Slider {visible:!!peek.data.media;width:220;from:0;to:Math.max(1,player.duration);value:player.position;onMoved:player.position=value;Accessible.name:"Media position"}
                Text {height:40;verticalAlignment:Text.AlignVCenter;visible:!!peek.data.media;text:peek.stamp(player.position)+" / "+peek.stamp(player.duration);font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                ActionButton {text:audio.muted ? "Unmute" : "Mute";visible:!!peek.data.media;onClicked:audio.muted=!audio.muted}
            }
        }
        Timer {interval:150;repeat:true;running:peek.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};peek.testGeometry={path:point(path),inspect:point(inspect),back:point(back),play:point(play),previous:point(previous),next:point(next),imageStatus:image.status,duration:player.duration}}}
    }
}
