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
    readonly property bool busy:worker.running
    function show(item){resource=item;detail=null;receipt="Reading the source…";testGeometry=({});open=true;if(busy)queuedInspect=true;else request("inspect")}
    function request(verb){if(busy || !resource)return;action=verb;pendingId=resource.id;payload=JSON.stringify(resource);worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.resource_search",verb];worker.stdinEnabled=true;worker.running=true}
    Process {
        id:worker
        onExited:Qt.callLater(()=>{if(preview.queuedInspect){preview.queuedInspect=false;if(preview.open)preview.request("inspect")}})
        onStarted:{write(preview.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{
            if(!preview.open || !preview.resource || preview.resource.id!==preview.pendingId)return
            try{const reply=JSON.parse(text);if(preview.action==="inspect")preview.detail=reply;preview.receipt=reply.text || (reply.ok ? reply.truncated ? "Showing the first 50,000 characters. Open the source to read the rest." : reply.previewOnly ? "Indexed excerpt. Open the source for the complete file." : "Source read from disk." : "This source is unavailable.")}catch(e){preview.receipt="The source could not be read."}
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
            Column {
                id:header;x:24;y:24;width:parent.width-48;spacing:10
                Text {width:parent.width;text:preview.resource ? preview.resource.title : "Source";textFormat:Text.PlainText;font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight}
                Text {width:parent.width;text:preview.resource ? preview.resource.sub : "";textFormat:Text.PlainText;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.accent;wrapMode:Text.WordWrap}
                Text {width:parent.width;text:preview.resource ? preview.resource.path : "";textFormat:Text.PlainText;font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim;wrapMode:Text.WrapAnywhere;maximumLineCount:2;elide:Text.ElideMiddle}
                Text {width:parent.width;visible:!!preview.resource && !!preview.resource.stale;text:"This indexed excerpt predates the file’s latest change. The preview below reads the current source.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.neu;wrapMode:Text.WordWrap}
            }
            Flickable {
                id:content;x:24;y:header.y+header.height+18;width:parent.width-48;height:footer.y-y-18
                contentHeight:document.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {
                    id:document;width:parent.width;spacing:16
                    Image {width:parent.width;height:visible ? Math.min(240,implicitHeight) : 0;visible:preview.detail && preview.detail.ok && preview.resource && /\.(png|jpe?g|webp|avif)$/i.test(preview.resource.path);source:visible ? "file://"+preview.resource.path.split("/").map(part=>encodeURIComponent(part)).join("/") : "";sourceSize.width:768;asynchronous:true;fillMode:Image.PreserveAspectFit}
                    TextEdit {id:body;width:parent.width;readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;text:preview.detail && preview.detail.ok ? preview.detail.body || "This result has structured content. Choose Show saved result to view it." : preview.resource ? preview.resource.preview || "No excerpt is available." : "";font.family:preview.resource && preview.resource.kind==="file" ? Theme.mono : Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft;Accessible.name:"Source preview"}
                }
            }
            Column {
                id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:12
                Text {width:parent.width;text:preview.receipt;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight;Accessible.role:Accessible.StaticText}
                Flow {width:parent.width;spacing:8
                    ActionButton {id:openSource;text:preview.resource && preview.resource.kind==="output" ? "Show saved result" : "Open source";primary:true;enabled:!preview.busy && !!preview.detail && !!preview.detail.ok && (!preview.resource || preview.resource.kind!=="output" || Brain.online);onClicked:{if(preview.resource.kind==="output"){Brain.showArtifact(preview.resource.artifactId);preview.open=false}else preview.request("open")}}
                    ActionButton {id:reveal;text:"Reveal folder";enabled:!preview.busy && !!preview.detail && !!preview.detail.ok;onClicked:preview.request("reveal")}
                    ActionButton {id:back;text:"Return";onClicked:preview.open=false}
                }
            }
        }
    }
    Timer {interval:120;repeat:true;running:preview.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};preview.testGeometry={ready:!!preview.detail,resource:preview.resource,detail:preview.detail,receipt:preview.receipt,busy:preview.busy,open:preview.open,source:point(openSource),reveal:point(reveal),back:point(back),body:body.text,pane:{x:pane.x,y:pane.y,width:pane.width,height:pane.height}}}}
}
