import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:preview
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var resource:null
    property var detail:null
    property string receipt:""
    property var testGeometry:({})
    property string pendingId:""
    property string action:""
    property string payload:""
    property bool queuedInspect:false
    property bool composing:false
    property var drafts:({})
    onOpenChanged:if(!open && resource && resource.kind!=="pending"){const next=Object.assign({},drafts);next[resource.id]={text:instruction.text,composing:composing};const keys=Object.keys(next);while(keys.length>20)delete next[keys.shift()];drafts=next}
    function restoreDraft(){const saved=resource && drafts[resource.id];if(saved){instruction.text=saved.text;composing=saved.composing}}
    property string submittedInstruction:""
    readonly property bool busy:worker.running
    function show(item){composing=false;instruction.text="";resource=item;restoreDraft();detail=null;receipt="Reading the source…";testGeometry=({});open=true;if(busy)queuedInspect=true;else request("inspect")}
    function showDrop(url){show({id:"pending-drop:"+Date.now()+Math.random(),kind:"pending",title:"Selected file",sub:"Reading dropped source",path:"",url:url})}
    function request(verb){if(busy || !resource)return;action=verb;pendingId=resource.id;if(verb==="inspect" && resource.kind==="pending")verb="drop";action=verb;submittedInstruction=instruction.text;payload=JSON.stringify(Object.assign({},resource,{instruction:submittedInstruction}));worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.resource_search",verb];worker.stdinEnabled=true;worker.running=true}
    Process {
        id:worker
        onExited:Qt.callLater(()=>{if(preview.queuedInspect){preview.queuedInspect=false;if(preview.open)preview.request("inspect")}})
        onStarted:{write(preview.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{
            if(!preview.open || !preview.resource || preview.resource.id!==preview.pendingId)return
            try{const reply=JSON.parse(text);if(preview.action==="inspect" || preview.action==="drop"){preview.detail=reply;if(reply.resource){preview.resource=reply.resource;preview.restoreDraft()}}if(preview.action==="context" && reply.ok){if(Brain.online){Brain.ask(reply.request);reply.text="Request sent to Martin.";if(instruction.text===preview.submittedInstruction){instruction.text="";preview.composing=false}}else reply.text="Martin is reconnecting. Your request has not been sent."}preview.receipt=reply.text || (reply.ok ? reply.truncated ? preview.resource && preview.resource.kind==="output" ? "Large result preview is limited. Open its source for all content." : "Showing the first 50,000 characters. Open the source to read the rest." : reply.previewOnly ? "Indexed excerpt. Open the source for the complete file." : "Source read from disk." : "This source is unavailable.")}catch(e){preview.receipt="The source could not be read."}
        }}
    }
    PanelWindow {
        id:window;screen:preview.screenModel;visible:preview.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-resource"
        WlrLayershell.keyboardFocus:preview.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>back.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.68)}
        MouseArea {anchors.fill:parent;onClicked:preview.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(940,parent.width-48);height:parent.height-48
            color:Theme.bg;radius:Theme.upper ? 2 : 22;border.width:1;border.color:Theme.a(Theme.line,.25)
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:preview.open=false
            Keys.onPressed:event=>{if(rich.visible && [Qt.Key_PageDown,Qt.Key_PageUp,Qt.Key_Down,Qt.Key_Up].includes(event.key)){rich.scrollBy(event.key===Qt.Key_PageDown ? 1 : event.key===Qt.Key_PageUp ? -1 : event.key===Qt.Key_Down ? .15 : -.15);event.accepted=true}}
            SurfaceDetail {anchors.fill:parent;radius:pane.radius}
            Column {
                id:header;visible:!rich.visible;x:24;y:24;width:parent.width-48;spacing:10
                Text {width:parent.width;text:preview.resource ? preview.resource.title : "Source";textFormat:Text.PlainText;font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight}
                Text {width:parent.width;text:preview.resource ? preview.resource.sub : "";textFormat:Text.PlainText;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.accent;wrapMode:Text.WordWrap}
                Text {width:parent.width;text:preview.resource ? preview.resource.path : "";textFormat:Text.PlainText;font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim;wrapMode:Text.WrapAnywhere;maximumLineCount:2;elide:Text.ElideMiddle}
                Text {width:parent.width;visible:!!preview.resource && !!preview.resource.stale;text:"This indexed excerpt predates the file’s latest change. The preview below reads the current source.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.neu;wrapMode:Text.WordWrap}
            }
            Flickable {
                id:content;visible:!rich.visible;x:24;y:header.y+header.height+18;width:parent.width-48;height:footer.y-y-18
                contentHeight:document.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {
                    id:document;width:parent.width;spacing:16
                    Image {width:parent.width;height:visible ? Math.min(240,implicitHeight) : 0;visible:preview.detail && preview.detail.ok && preview.resource && /\.(png|jpe?g|webp|avif)$/i.test(preview.resource.path);source:visible ? "file://"+preview.resource.path.split("/").map(part=>encodeURIComponent(part)).join("/") : "";sourceSize.width:768;asynchronous:true;fillMode:Image.PreserveAspectFit}
                    TextEdit {id:body;width:parent.width;readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;text:preview.detail && preview.detail.ok ? preview.detail.body || "This result has structured content. Choose Show saved result to view it." : preview.resource ? preview.resource.preview || "No excerpt is available." : "";font.family:preview.resource && preview.resource.kind==="file" ? Theme.mono : Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft;Accessible.name:"Source preview"}
                }
            }
            ArtifactView {
                id:rich;x:24;y:24;width:parent.width-48;height:footer.y-y-18
                visible:!!preview.detail && !!preview.detail.ok && !!preview.detail.artifact
                artifact:visible ? preview.detail.artifact : null
                embedded:true;interactive:false;palette:Theme.c
                accent:Theme.accent;accent2:Theme.accent2;display:Theme.display;mono:Theme.mono
                textScale:Theme.textScale;reducedMotion:Theme.reducedMotion
            }
            Column {
                id:footer;x:24;
                Rectangle {
                    visible:preview.composing;width:parent.width;height:96;radius:12;color:Theme.surface;border.width:1;border.color:instruction.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                    TextEdit {id:instruction;anchors.fill:parent;anchors.margins:12;wrapMode:TextEdit.Wrap;selectByMouse:true;textFormat:TextEdit.PlainText;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);Accessible.name:"Request about the selected source"}
                    Text {visible:!instruction.text;anchors.top:parent.top;anchors.left:parent.left;anchors.margins:12;text:"What should Martin do with this source?";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(14)}
                }
                y:parent.height-height-24;width:parent.width-48;spacing:12
                Text {width:parent.width;text:preview.receipt;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight;Accessible.role:Accessible.StaticText}
                Flow {width:parent.width;spacing:8
                    ActionButton {id:openSource;text:"Open source file";primary:true;enabled:!preview.busy && !!preview.detail && !!preview.detail.ok;onClicked:preview.request("open")}
                    ActionButton {id:reveal;text:"Reveal folder";enabled:!preview.busy && !!preview.detail && !!preview.detail.ok;onClicked:preview.request("reveal")}
                    ActionButton {id:copyPath;text:"Copy path";enabled:!preview.busy && !!preview.detail && !!preview.detail.ok;onClicked:preview.request("copy")}
                    ActionButton {id:useSource;text:preview.composing ? "Send request" : "Use with Martin";enabled:!preview.busy && !!preview.detail && !!preview.detail.ok && (!preview.composing || Brain.online && instruction.text.trim().length>0 && instruction.text.length<=4000);onClicked:{if(preview.composing)preview.request("context");else{preview.composing=true;instruction.forceActiveFocus()}}}
                    ActionButton {id:back;text:"Return";onClicked:preview.open=false}
                }
            }
        }
    }
    Timer {interval:120;repeat:true;running:preview.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};preview.testGeometry={ready:!!preview.detail,resource:preview.resource,detail:preview.detail,receipt:preview.receipt,busy:preview.busy,open:preview.open,instruction:point(instruction),requestText:instruction.text,copy:point(copyPath),use:point(useSource),source:point(openSource),reveal:point(reveal),back:point(back),body:body.text,rich:rich.visible,types:rich.renderedTypes(),scroll:rich.scrollPosition,scrollMaximum:rich.scrollMaximum,pane:{x:pane.x,y:pane.y,width:pane.width,height:pane.height}}}}
}
