pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id:review
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string operation:"copy"
    property var paths:[]
    property bool syncingSources:false
    function setPaths(values){syncingSources=true;paths=values;sources.text=paths.join("\n");syncingSources=false}
    property var rows:[]
    property var receipts:[]
    property var latest:null
    property string token:""
    property string message:""
    property string payload:""
    property string action:"history"
    property int generation:0
    property int requestedGeneration:0
    property var testGeometry:({})
    readonly property bool busy:worker.running
    function invalidate(){generation++;token="";rows=[];message="Preview again to review your edited choices."}
    function show(values){operation="copy";prefix.text="";destination.text="";latest=null;composer.contentY=0;setPaths(values || []);open=true;token="";rows=[];message="";testGeometry={};request({action:"history"});Qt.callLater(()=>pane.forceActiveFocus())}
    function showUndo(id){operation="copy";prefix.text="";destination.text="";latest=null;composer.contentY=0;setPaths([]);open=true;token="";rows=[];message="";testGeometry={};request({action:"undoPreview",receipt:id});Qt.callLater(()=>pane.forceActiveFocus())}
    function request(value){if(busy)return;action=value.action;requestedGeneration=generation;payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    function preview(){request({action:"preview",paths:paths,operation:operation,destination:destination.text,prefix:prefix.text})}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.file_operations"]
        onStarted:{write(review.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);if(r.receipts)review.receipts=r.receipts;if(r.paths)review.setPaths(r.paths);if(review.requestedGeneration!==review.generation && review.action!=="apply")return;review.message=r.text || "";review.token=r.token || "";if(r.rows)review.rows=r.rows;if(r.receipt){review.rows=r.receipt.rows;review.latest=r.receipt.undoOf ? null : r.receipt}}catch(e){review.token="";review.message="No result received. Inspect recent changes before trying again."}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0){review.token="";review.message="The worker stopped. Inspect recent changes before trying again."}}
    }
    component Field: Rectangle {
        property alias text:input.text
        property string hint:""
        signal edited()
        height:44;radius:Theme.corner("field",8);color:Theme.view
        border.width:1;border.color:input.activeFocus ? Theme.accent : Theme.a(Theme.line,.25)
        TextInput {id:input;anchors.fill:parent;anchors.margins:12;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;clip:true;activeFocusOnTab:true;Accessible.name:parent.hint;maximumLength:4096;onTextEdited:parent.edited();Keys.onEscapePressed:review.open=false}
        Text {x:12;anchors.verticalCenter:parent.verticalCenter;visible:!input.text;text:parent.hint;color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
    }
    PanelWindow {
        id:scene;screen:review.screenModel;visible:review.open;color:"transparent"
        anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-file-review"
        WlrLayershell.keyboardFocus:review.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {
            id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:review.open=false
            Row {id:heading;width:parent.width;spacing:16
                Column {width:parent.width-back.width-16;spacing:8
                    Text {width:parent.width;text:"Review file changes";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Choose files, preview every destination, then apply. Existing files are never overwritten.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                }
                ActionButton {id:back;text:"Return";onClicked:review.open=false}
            }
            Flickable {
                id:composer;x:0;y:heading.height+24;width:Math.min(360,pane.width*.34);height:pane.height-y
                contentHeight:fields.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:fields;width:composer.width-12;spacing:14;enabled:!review.busy
                    Text {text:"1. Choose files";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                    Rectangle {width:parent.width;height:152;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:sources.activeFocus ? Theme.accent : Theme.a(Theme.line,.25)
                        Flickable {anchors.fill:parent;anchors.margins:12;contentHeight:sources.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                            TextEdit {id:sources;width:parent.width;textFormat:TextEdit.PlainText;wrapMode:TextEdit.Wrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;activeFocusOnTab:true;Accessible.name:"Source file paths, one per line";onTextChanged:if(activeFocus && !review.syncingSources){review.paths=text.split("\n").filter(s=>s.trim()).map(s=>s.trim());review.invalidate()}Keys.onEscapePressed:review.open=false}
                        }
                        Text {anchors.fill:parent;anchors.margins:12;visible:!sources.text;text:"Paste one absolute file path per line, or add copied files from another app.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                    }
                    ActionButton {id:clipboard;text:"Add clipboard files";onClicked:{review.invalidate();review.request({action:"clipboard"})}}
                    Text {width:parent.width;text:review.paths.length+" files selected. Regular files only, up to 100 files / 200 MB.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    Text {text:"2. Choose a change";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                    Flow {width:parent.width;spacing:8
                        ActionButton {id:copy;text:"Copy";primary:review.operation==="copy";onClicked:{review.operation="copy";review.invalidate()}}
                        ActionButton {id:move;text:"Move";primary:review.operation==="move";onClicked:{review.operation="move";review.invalidate()}}
                        ActionButton {id:rename;text:"Add a prefix";primary:review.operation==="rename";onClicked:{review.operation="rename";review.invalidate()}}
                    }
                    Field {id:destination;width:parent.width;visible:review.operation!=="rename";hint:"Destination folder";onEdited:review.invalidate()}
                    Field {id:prefix;width:parent.width;visible:review.operation==="rename";hint:"Filename prefix";onEdited:review.invalidate()}
                    ActionButton {id:preview;text:review.busy ? "Reviewing…" : "Preview changes";primary:true;enabled:review.paths.length>0 && !review.busy;onClicked:review.preview()}
                    Text {width:parent.width;text:"Moves stay on the same filesystem. Copy files to another drive, then review them there.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    Rectangle {width:parent.width;height:1;color:Theme.a(Theme.line,.2)}
                    Text {text:"Recent changes";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                    ActionButton {text:"Refresh receipts";onClicked:review.request({action:"history"})}
                    Repeater {id:history;model:review.receipts
                        delegate:Column {id:receipt;required property var modelData;width:fields.width;spacing:8
                            Text {width:parent.width;text:Qt.formatDateTime(new Date(receipt.modelData.created*1000),"d MMM, hh:mm")+" · "+receipt.modelData.state+"\n"+receipt.modelData.text;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                            ActionButton {text:"View receipt";onClicked:{review.token="";review.rows=receipt.modelData.rows;review.message=receipt.modelData.text;review.latest=null}}
                            ActionButton {id:undo;text:"Review undo";visible:!receipt.modelData.undoOf && !receipt.modelData.undone && receipt.modelData.count>0;onClicked:review.request({action:"undoPreview",receipt:receipt.modelData.id})}
                            function undoPoint(){const p=undo.mapToItem(null,undo.width/2,undo.height/2);return {id:modelData.id,x:p.x,y:p.y}}
                        }
                    }
                }
            }
            Item {id:comparison;x:composer.width+24;y:composer.y;width:pane.width-x;height:pane.height-y
                Column {id:reviewHeader;width:parent.width;spacing:12
                    Text {width:parent.width;text:review.token ? "3. Confirm these exact changes" : "Preview";font.family:Theme.display;font.pixelSize:Theme.font(23);color:Theme.ink}
                    Text {width:parent.width;text:review.message || "Source and destination paths will appear here. Preview does not modify your files.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                    ActionButton {id:apply;text:review.rows.some(r=>r.operation==="remove-copy") ? "Apply reviewed undo" : "Apply reviewed changes";primary:true;enabled:!!review.token && !review.busy;onClicked:{const token=review.token;review.token="";review.request({action:"apply",token:token})}}
                    Row {width:parent.width;spacing:20;visible:review.rows.length>0
                        Text {width:(parent.width-20)/2;text:"From";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                        Text {width:(parent.width-20)/2;text:"To";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                    }
                    ActionButton {id:undoLatest;text:"Review last change for undo";visible:!!review.latest && !review.token;enabled:!review.busy;onClicked:review.request({action:"undoPreview",receipt:review.latest.id})}
                }
                Flickable {id:comparisons;anchors {left:parent.left;right:parent.right;top:reviewHeader.bottom;topMargin:20;bottom:parent.bottom} contentHeight:changes.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                    Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    Column {id:changes;width:comparisons.width-12;spacing:16
                        Repeater {model:review.rows
                            delegate:Column {id:change;required property var modelData;width:changes.width;spacing:8
                                Text {width:parent.width;text:change.modelData.operation==="remove-copy" ? "Remove the unchanged copy" : change.modelData.operation==="move" ? "Move" : "Copy";font.family:Theme.ui;font.pixelSize:Theme.font(15);color:change.modelData.error ? Theme.neg : Theme.accent}
                                Row {width:parent.width;spacing:20
                                    Text {width:(parent.width-20)/2;text:change.modelData.source;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink}
                                    Text {width:(parent.width-20)/2;text:change.modelData.target || "This copied file will be removed.";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink}
                                }
                                Text {width:parent.width;visible:!!change.modelData.error || !!change.modelData.phase;text:change.modelData.error || (change.modelData.phase==="running" || change.modelData.phase==="uncertain" ? "Unconfirmed — inspect this path before another operation." : change.modelData.phase==="done" ? "Completed" : "");wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:change.modelData.error ? Theme.neg : Theme.dim}
                                Rectangle {width:parent.width;height:1;color:Theme.a(Theme.line,.2)}
                            }
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:review.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};review.testGeometry={open:review.open,busy:review.busy,token:review.token,message:review.message,rows:review.rows,paths:review.paths,receipts:review.receipts,undo:Array.from({length:history.count},(_,i)=>history.itemAt(i).undoPoint()),sources:point(sources),clipboard:point(clipboard),destination:point(destination),prefix:point(prefix),copy:point(copy),move:point(move),rename:point(rename),preview:point(preview),apply:point(apply),undoLatest:point(undoLatest),generation:review.generation}}}
    }
}
