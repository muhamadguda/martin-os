import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:library
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var items:[]
    property var selected:null
    property string filter:"active"
    property string receipt:""
    property string savedReceipt:""
    property string action:""
    property string payload:""
    property bool queryPending:false
    property bool loaded:false
    property bool truncated:false
    property bool confirming:false
    property bool refreshQueued:false
    property var drafts:({})
    property var testGeometry:({})
    readonly property var shown:queryPending ? [] : items.filter(item=>filter==="forgotten" ? item.forgotten : !item.forgotten && (filter!=="pinned" || item.pinned))
    onOpenChanged:if(!open)keepDraft()
    function keepDraft(){if(selected && loaded){const next=Object.assign({},drafts);next[selected.id]={text:editor.text,version:selected.version};const keys=Object.keys(next);while(keys.length>20)delete next[keys.shift()];drafts=next}}
    function show(){open=true;savedReceipt="";receipt="Reading local memory…";request("list")}
    function choose(item,discard){if(worker.running)return;if(discard){const next=Object.assign({},drafts);delete next[item.id];drafts=next}else keepDraft();selected=item;loaded=false;truncated=false;confirming=false;editor.text="";request("inspect")}
    function request(verb){if(worker.running){if(verb==="list")refreshQueued=true;return};action=verb;payload=JSON.stringify(verb==="list" ? {query:search.text} : Object.assign({},selected,{body:editor.text}));worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.memory_control",verb];worker.stdinEnabled=true;worker.running=true}
    Process {
        id:worker
        onStarted:{write(library.payload);stdinEnabled=false}
        onExited:Qt.callLater(()=>{if(library.refreshQueued){library.refreshQueued=false;library.request("list")}})
        stdout:StdioCollector {onStreamFinished:{try{const reply=JSON.parse(text);
            if(reply.ok && library.action==="list"){if(reply.query!==search.text){library.refreshQueued=true;return};library.queryPending=false;library.items=reply.items;if(library.selected){const current=reply.items.find(item=>item.id===library.selected.id);if(current && (!library.loaded || current.version===library.selected.version))library.selected=current;else if(current && current.version!==library.selected.version)library.savedReceipt="Source changed. Reload source to replace this draft."}library.receipt=library.savedReceipt || reply.text}
            else if(reply.ok && library.action==="inspect"){library.selected=reply.item;library.loaded=true;library.truncated=!!reply.truncated;const draft=library.drafts[library.selected.id];editor.text=draft ? draft.text : reply.body;library.receipt=reply.text;if(draft && draft.version!==library.selected.version){library.selected=Object.assign({},library.selected,{version:draft.version});library.receipt="Source changed. Reload source to replace this draft."}}
            else {library.receipt=reply.text || "Memory action could not be completed.";if(reply.ok){library.savedReceipt=library.receipt;library.confirming=false;if(library.action==="save"){const next=Object.assign({},library.drafts);delete next[library.selected.id];library.drafts=next;if(reply.item)library.selected=reply.item}library.refreshQueued=true}}
        }catch(e){library.receipt="Local memory could not be read."}}}
    }
    Timer {id:searchDelay;interval:220;onTriggered:library.request("list")}
    PanelWindow {
        id:window;screen:library.screenModel;visible:library.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-memory"
        WlrLayershell.keyboardFocus:library.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>search.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.68)}
        MouseArea {anchors.fill:parent;onClicked:library.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(1100,parent.width-48);height:parent.height-48
            color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.line,.25)
            SurfaceDetail {anchors.fill:parent;radius:pane.radius}
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:library.open=false
            Column {id:header;x:24;y:24;width:parent.width-48;spacing:12
                Row {width:parent.width
                    Text {width:parent.width-closeButton.width;text:"Your memory";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:closeButton;text:"Close";onClicked:library.open=false}
                }
                Text {width:parent.width;text:"Inspect the source. Keep what matters. Correct what changed.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim;wrapMode:Text.WordWrap}
                Rectangle {width:parent.width;height:44;color:Theme.surface;radius:10;border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                    TextInput {id:search;anchors.fill:parent;anchors.margins:12;clip:true;maximumLength:300;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink;selectByMouse:true;Accessible.name:"Search local notes and exchanges";onTextChanged:{library.queryPending=true;searchDelay.restart()}}
                    Text {anchors.fill:search;visible:!search.text;text:"Search notes and recorded exchanges";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                }
                Flow {width:parent.width;spacing:8
                    ActionButton {id:activeFilter;text:"Remembered";primary:library.filter==="active";enabled:!worker.running;onClicked:library.filter="active"}
                    ActionButton {id:pinnedFilter;text:"Pinned";primary:library.filter==="pinned";enabled:!worker.running;onClicked:library.filter="pinned"}
                    ActionButton {id:forgottenFilter;text:"Excluded";primary:library.filter==="forgotten";enabled:!worker.running;onClicked:library.filter="forgotten"}
                    ActionButton {id:refreshButton;text:"Refresh";enabled:!worker.running;onClicked:library.request("list")}
                }
            }
            Row {id:body;x:24;y:header.y+header.height+18;width:parent.width-48;height:footer.y-y-18;spacing:20
                ListView {id:list;width:Math.min(300,body.width*.32);height:parent.height;model:library.shown;clip:true;spacing:8;boundsBehavior:Flickable.StopAtBounds
                    Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    Text {anchors.centerIn:parent;visible:!list.count;width:parent.width;text:worker.running || library.queryPending ? "Reading memory…" : "No memories in this view.";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim;wrapMode:Text.WordWrap;horizontalAlignment:Text.AlignHCenter}
                    delegate:Rectangle {id:row;required property var modelData;width:list.width;height:labels.implicitHeight+24;radius:Theme.upper ? 2 : 14;color:library.selected && library.selected.id===modelData.id ? Theme.a(Theme.accent,.13) : Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.16)
                        Column {id:labels;x:12;y:12;width:parent.width-24;spacing:8
                            Text {width:parent.width;text:row.modelData.title;textFormat:Text.PlainText;maximumLineCount:2;elide:Text.ElideRight;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink}
                            Text {width:parent.width;text:(row.modelData.kind==="note" ? "Saved note" : "Recorded exchange")+(row.modelData.pinned ? " · pinned" : "")+(row.modelData.forgotten ? " · excluded" : "");font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim;wrapMode:Text.WordWrap}
                        }
                        MouseArea {anchors.fill:parent;enabled:!worker.running;onClicked:library.choose(row.modelData)}
                        activeFocusOnTab:true;Accessible.role:Accessible.Button;Accessible.name:row.modelData.title
                        Keys.onReturnPressed:library.choose(row.modelData)
                        Keys.onSpacePressed:library.choose(row.modelData)
                    }
                }
                Rectangle {width:1;height:parent.height;color:Theme.a(Theme.line,.14)}
                Column {width:body.width-list.width-body.spacing*2-1;height:parent.height;spacing:12
                    Text {width:parent.width;text:library.selected ? library.selected.kind==="note" ? "Saved note" : "Recorded exchange" : "Select a memory";font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.ink}
                    Text {width:parent.width;visible:!!library.selected;text:library.selected ? library.selected.path : "";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;maximumLineCount:2;elide:Text.ElideMiddle;font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim}
                    Text {width:parent.width;visible:!!library.selected;text:library.selected && library.selected.kind==="exchange" ? "Save a correction as a new note. The original exchange stays in history and is excluded from recall." : "Edits update the source note and local word search.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                    Rectangle {id:editPane;width:parent.width;height:Math.max(80,parent.height-y-actions.height-14);radius:12;color:Theme.surface;border.width:1;border.color:editor.activeFocus ? Theme.accent : Theme.a(Theme.line,.18)
                        Flickable {id:textScroll;anchors.fill:parent;anchors.margins:12;contentHeight:editor.height;clip:true;boundsBehavior:Flickable.StopAtBounds
                            Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            TextEdit {id:editor;width:parent.width-12;height:Math.max(textScroll.height,contentHeight);wrapMode:TextEdit.Wrap;selectByMouse:true;readOnly:!library.loaded || library.truncated || !!library.selected && library.selected.forgotten;textFormat:TextEdit.PlainText;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink;Accessible.name:"Memory content or correction";onCursorRectangleChanged:{if(cursorRectangle.y<textScroll.contentY)textScroll.contentY=cursorRectangle.y;else if(cursorRectangle.y+cursorRectangle.height>textScroll.contentY+textScroll.height)textScroll.contentY=cursorRectangle.y+cursorRectangle.height-textScroll.height}}
                        }
                    }
                    Flow {id:actions;width:parent.width;spacing:8;visible:!!library.selected && library.loaded
                        ActionButton {id:saveButton;text:library.selected && library.selected.kind==="exchange" ? "Save correction" : "Save note";primary:true;enabled:!worker.running && !library.truncated && !!library.selected && !library.selected.forgotten && !!editor.text.trim() && editor.text.length<=50000;onClicked:library.request("save")}
                        ActionButton {id:reloadButton;text:"Reload source";enabled:!worker.running;onClicked:library.choose(library.items.find(item=>item.id===library.selected.id) || library.selected,true)}
                        ActionButton {id:pinButton;text:library.selected && library.selected.pinned ? "Unpin" : "Pin";enabled:!worker.running && !!library.selected && !library.selected.forgotten;onClicked:library.request("pin")}
                        ActionButton {id:forgetButton;text:library.selected && library.selected.forgotten ? "Restore to recall" : library.confirming ? "Exclude this memory" : "Forget from recall";enabled:!worker.running;onClicked:{if(library.selected.forgotten)library.request("restore");else if(library.confirming)library.request("forget");else library.confirming=true}}
                    }
                }
            }
            Column {id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:8
                Text {width:parent.width;visible:library.confirming;text:"Exclusion removes this content from future recall. The original source and existing conversation context remain.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.neu}
                Text {width:parent.width;text:library.receipt;textFormat:Text.PlainText;wrapMode:Text.WordWrap;maximumLineCount:3;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
            }
        }
    }
    Timer {interval:120;repeat:true;running:library.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};const rows=[];for(let i=0;i<list.count;i++){const row=list.itemAtIndex(i);if(row)rows.push({id:row.modelData.id,point:point(row)})}library.testGeometry={open:library.open,busy:worker.running,loaded:library.loaded,filter:library.filter,items:library.shown,rows:rows,selected:library.selected,body:editor.text,editor:point(editPane),reload:point(reloadButton),save:point(saveButton),pin:point(pinButton),forget:point(forgetButton),active:point(activeFilter),refresh:point(refreshButton),pinned:point(pinnedFilter),excluded:point(forgottenFilter),search:point(search),receipt:library.receipt,confirming:library.confirming}}}
}
