pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:sheet
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string group:"inbox"
    property string search:""
    property var selected:[]
    property var draggedArea:null
    property var testGeometry:({})
    readonly property var shown:StagingShelf.items.filter(i=>i.group===group && (!search || (i.name+" "+i.path).toLowerCase().includes(search.toLowerCase())))
    readonly property var chosen:StagingShelf.items.filter(i=>selected.includes(i.id))
    function show(){open=true;search="";name.text="";selected=[];testGeometry={};StagingShelf.refresh();Qt.callLater(()=>content.forceActiveFocus())}
    function pick(id){selected=selected.includes(id) ? selected.filter(i=>i!==id) : selected.concat([id])}
    function request(action,extra){StagingShelf.request(Object.assign({action:action,group:group,ids:selected},extra || {}))}
    onOpenChanged:StagingShelf.watching=open
    onGroupChanged:selected=[]
    Connections {target:StagingShelf;function onItemsChanged(){sheet.selected=sheet.selected.filter(id=>StagingShelf.items.some(i=>i.id===id && i.group===sheet.group))}function onGroupsChanged(){if(!StagingShelf.groups.some(g=>g.id===sheet.group))sheet.group="inbox"}}
    PanelWindow {
        id:scene;screen:sheet.screenModel;visible:sheet.open;color:"transparent"
        anchors {top:true;bottom:true;right:true}
        implicitWidth:screen ? Math.min(screen.width,980) : 980
        exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-staging-shelf"
        WlrLayershell.keyboardFocus:sheet.open ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.15}
        Item {
            id:content;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:sheet.open=false
            Keys.priority:Keys.BeforeItem
            Keys.onSpacePressed:event=>{if(sheet.chosen.length===1 && !find.activeFocus && !name.activeFocus){sheet.shell.openPeek(sheet.chosen[0].uri);event.accepted=true}}
            Row {id:heading;width:parent.width;spacing:12
                Column {width:parent.width-searchBox.width-back.width-24;spacing:6
                    Text {width:parent.width;wrapMode:Text.WordWrap;text:"Staging shelf";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Drop files here, keep them in collections, then drag or copy them into another app.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                }
                Rectangle {id:searchBox;width:260;height:42;color:Theme.surface;radius:Theme.corner("field",8);border.width:1;border.color:Theme.a(Theme.line,.3)
                    TextInput {id:find;anchors.fill:parent;anchors.margins:10;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);clip:true;activeFocusOnTab:true;Accessible.name:"Search staged files";text:sheet.search;onTextEdited:sheet.search=text;Keys.onEscapePressed:sheet.open=false
                        Text {visible:!find.text;text:"Find a staged file…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                    }
                }
                ActionButton {id:back;text:"Return";onClicked:sheet.open=false}
            }
            Flickable {
                id:scroll;anchors {top:heading.bottom;topMargin:18;bottom:parent.bottom;left:parent.left;right:parent.right} contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:body;width:scroll.width-12;spacing:14
                    Flow {width:parent.width;spacing:8
                        Repeater {id:groups;model:StagingShelf.groups;delegate:ActionButton {required property var modelData;text:modelData.name+" ("+StagingShelf.items.filter(i=>i.group===modelData.id).length+")";primary:sheet.group===modelData.id;onClicked:sheet.group=modelData.id}}
                    }
                    Flow {width:parent.width;spacing:8
                        Rectangle {width:260;height:40;color:Theme.surface;radius:Theme.corner("field",8);border.width:1;border.color:Theme.a(Theme.line,.3)
                            TextInput {id:name;anchors.fill:parent;anchors.margins:10;maximumLength:60;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;clip:true;activeFocusOnTab:true;Accessible.name:"Collection name";Keys.onEscapePressed:sheet.open=false
                                Text {visible:!name.text;text:"Name a collection…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                            }
                        }
                        ActionButton {id:create;text:"Create collection";enabled:!StagingShelf.busy && !!name.text.trim();onClicked:sheet.request("create",{name:name.text})}
                        ActionButton {text:"Rename current";enabled:!StagingShelf.busy && !!name.text.trim();onClicked:sheet.request("rename",{name:name.text})}
                        ActionButton {text:"Return collection to Inbox";enabled:!StagingShelf.busy && sheet.group!=="inbox";onClicked:sheet.request("deleteGroup")}
                    }
                    Rectangle {id:dropZone;width:parent.width;height:88;color:drop.containsDrag ? Theme.a(Theme.accent,.2) : Theme.surface;radius:Theme.corner("dialog",14);border.width:2;border.color:drop.containsDrag ? Theme.accent : Theme.a(Theme.line,.3)
                        Column {anchors.centerIn:parent;spacing:6
                            Text {anchors.horizontalCenter:parent.horizontalCenter;text:drop.containsDrag ? "Release to stage these files" : "Drop local files or folders here";font.family:Theme.ui;font.pixelSize:Theme.font(16);color:Theme.ink}
                            Text {anchors.horizontalCenter:parent.horizontalCenter;text:"The shelf stores references. Originals stay in their folders.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                        }
                        DropArea {id:drop;anchors.fill:parent;onEntered:drag=>{drag.accepted=drag.hasUrls && drag.urls.length>0};onDropped:drop=>{if(drop.hasUrls && drop.urls.length){StagingShelf.stage(drop.urls,sheet.group);drop.accept(Qt.CopyAction)}else drop.accepted=false}}
                    }
                    Flow {width:parent.width;spacing:8
                        ActionButton {id:paste;text:"Add clipboard files";enabled:!StagingShelf.busy;onClicked:sheet.request("paste")}
                        ActionButton {id:copy;text:"Copy selected files";primary:true;enabled:!StagingShelf.busy && sheet.chosen.length>0 && sheet.chosen.every(i=>i.available);onClicked:sheet.request("copy")}
                        ActionButton {id:reviewChanges;text:"Review file changes";enabled:sheet.chosen.length>0 && sheet.chosen.every(i=>i.available);onClicked:sheet.shell.openFileReview(sheet.chosen.map(i=>i.path))}
                        ActionButton {text:"Peek selected";enabled:sheet.chosen.length===1 && sheet.chosen[0].available;onClicked:sheet.shell.openPeek(sheet.chosen[0].uri)}
                        ActionButton {id:openItem;text:"Open selected";enabled:!StagingShelf.busy && sheet.chosen.length===1 && sheet.chosen[0].available;onClicked:sheet.request("open")}
                        ActionButton {id:remove;text:"Remove selected references";enabled:!StagingShelf.busy && sheet.selected.length>0;onClicked:sheet.request("remove")}
                        ActionButton {text:"Select shown";onClicked:sheet.selected=sheet.shown.map(i=>i.id)}
                        ActionButton {text:StagingShelf.rail ? "Shelf control: shown" : "Shelf control: hidden";onClicked:sheet.request("rail",{enabled:!StagingShelf.rail})}
                    }
                    Flow {width:parent.width;spacing:8;visible:sheet.selected.length>0
                        Text {height:40;verticalAlignment:Text.AlignVCenter;text:"Move selected references to:";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                        Repeater {model:StagingShelf.groups.filter(g=>g.id!==sheet.group);delegate:ActionButton {required property var modelData;text:modelData.name;enabled:!StagingShelf.busy;onClicked:sheet.request("move",{group:modelData.id})}}
                    }
                    Text {width:parent.width;visible:text!=="";text:StagingShelf.message;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent}
                    Text {visible:sheet.shown.length===0;text:sheet.search ? "No staged files match this search." : "This collection is empty.";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    Repeater {id:files;model:sheet.shown
                        delegate:Rectangle {id:card;required property var modelData;width:body.width;height:84;radius:Theme.corner("item",12);color:Theme.surface;border.width:sheet.selected.includes(modelData.id) ? 2 : 1;border.color:sheet.selected.includes(modelData.id) ? Theme.accent : Theme.a(Theme.line,.25)
                            ActionButton {id:select;x:12;y:22;width:78;text:sheet.selected.includes(card.modelData.id) ? "Selected" : "Select";primary:sheet.selected.includes(card.modelData.id);accessibleName:"Select "+card.modelData.name;onClicked:sheet.pick(card.modelData.id)}
                            Column {x:104;y:12;width:handle.x-x-12;spacing:6
                                Text {width:parent.width;text:card.modelData.name;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.ink}
                                Text {width:parent.width;text:card.modelData.path;elide:Text.ElideMiddle;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim}
                                Text {width:parent.width;elide:Text.ElideRight;text:card.modelData.available ? (card.modelData.kind==="folder" ? "Folder" : (card.modelData.size<1024 ? card.modelData.size+" B" : Math.round(card.modelData.size/1024)+" KB")) : "Missing · reconnect its storage or remove this reference";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:card.modelData.available ? Theme.soft : Theme.accent}
                            }
                            Rectangle {id:handle;x:parent.width-width-14;y:22;width:Math.max(116,dragLabel.implicitWidth+24);height:40;color:Theme.a(Theme.accent,.12);radius:Theme.corner("field",8);border.width:1;border.color:Theme.a(Theme.accent,.4)
                                Text {id:dragLabel;anchors.centerIn:parent;text:"Drag to app";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.ink}
                                MouseArea {id:dragHandle;anchors.fill:parent;enabled:card.modelData.available;cursorShape:Qt.OpenHandCursor;drag.target:ghost;drag.threshold:8
                                    onPressed:mouse=>{if(!sheet.selected.includes(card.modelData.id))sheet.selected=[card.modelData.id];sheet.draggedArea=dragHandle;const p=mapToItem(content,mouse.x,mouse.y);ghost.x=p.x-60;ghost.y=p.y-20}
                                    onCanceled:sheet.draggedArea=null
                                    onReleased:sheet.draggedArea=null
                                }
                            }
                            function points(){const a=select.mapToItem(null,select.width/2,select.height/2),b=handle.mapToItem(null,handle.width/2,handle.height/2);return {id:modelData.id,select:{x:a.x,y:a.y},drag:{x:b.x,y:b.y}}}
                        }
                    }
                }
            }
            Rectangle {id:ghost;width:120;height:40;visible:!!sheet.draggedArea && sheet.draggedArea.drag.active;color:Theme.surface;radius:Theme.corner("field",8);border.width:2;border.color:Theme.accent;z:100
                Drag.active:!!sheet.draggedArea && sheet.draggedArea.drag.active
                Drag.dragType:Drag.Automatic;Drag.supportedActions:Qt.CopyAction;Drag.proposedAction:Qt.CopyAction
                Drag.mimeData:({"text/uri-list":sheet.chosen.filter(i=>i.available).map(i=>i.uri).join("\r\n")+"\r\n"})
                Text {anchors.centerIn:parent;text:sheet.chosen.length+" files";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.ink}
            }
        }
        Timer {interval:150;repeat:true;running:sheet.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}},rows=[];for(let i=0;i<files.count;i++)rows.push(files.itemAt(i).points());sheet.testGeometry={drop:point(dropZone),name:point(name),create:point(create),copy:point(copy),review:point(reviewChanges),remove:point(remove),paste:point(paste),files:rows}}}
    }
}
