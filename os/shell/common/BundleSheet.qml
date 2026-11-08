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
    property string editingId:""
    property var selected:[]
    property var testGeometry:({})
    function show(){testGeometry={};editingId="";selected=[];name.text="";WindowBundles.message="";open=true;WindowBundles.refresh();Qt.callLater(()=>name.forceActiveFocus())}
    function edit(bundle){editingId=bundle.id;selected=bundle.members.map(c=>WindowBundles.memberKey(c));name.text=bundle.name;name.forceActiveFocus()}
    function selectedClient(c){return selected.includes(WindowBundles.memberKey(c))}
    function owner(c){return WindowBundles.items.find(b=>b.members.some(m=>WindowBundles.memberKey(m)===WindowBundles.memberKey(c)))}
    function toggle(c){const key=WindowBundles.memberKey(c);selected=selected.includes(key) ? selected.filter(k=>k!==key) : selected.concat([key])}
    onOpenChanged:WindowBundles.watching=open
    Connections {target:WindowBundles;function onSaved(id){sheet.editingId=id}}
    PanelWindow {
        id:scene;screen:sheet.screenModel;visible:sheet.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-bundles"
        WlrLayershell.keyboardFocus:sheet.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.22}
        Item {
            id:pane;anchors.fill:parent;anchors.margins:32
            Keys.onEscapePressed:sheet.open=false
            Row {
                id:heading;width:parent.width;spacing:12
                Column {
                    width:parent.width-back.implicitWidth-12;spacing:6
                    Text {text:"Window bundles";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Keep related windows together. Put them away, restore them, or move the whole group.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                }
                ActionButton {id:back;text:"Return";onClicked:sheet.open=false}
            }
            Flickable {
                id:scroll;anchors {top:heading.bottom;topMargin:20;bottom:parent.bottom;left:parent.left;right:parent.right}
                contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {
                    id:body;width:scroll.width-12;spacing:18
                    Text {width:parent.width;text:WindowBundles.busy ? "Checking windows…" : WindowBundles.message;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent;wrapMode:Text.WordWrap;visible:text!==""}
                    Rectangle {
                        width:parent.width;height:editor.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                        Column {
                            id:editor;x:16;y:16;width:parent.width-32;spacing:12
                            Text {text:sheet.editingId ? "Edit bundle" : "Create a bundle";font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink}
                            Rectangle {
                                width:parent.width;height:48;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:name.activeFocus ? Theme.accent : Theme.a(Theme.line,.3)
                                TextInput {id:name;anchors.fill:parent;anchors.margins:12;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);maximumLength:60;clip:true;activeFocusOnTab:true;Accessible.name:"Bundle name";enabled:!WindowBundles.busy
                                    Text {anchors.verticalCenter:parent.verticalCenter;visible:!name.text;text:"Name, e.g. Website build";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                                    Keys.onEscapePressed:sheet.open=false
                                }
                            }
                            Text {width:parent.width;text:"Select open windows. Each window belongs to one bundle. Membership lasts while that window stays open.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                            Repeater {
                                id:choices
                                model:WindowBundles.clients
                                delegate:ActionButton {
                                    id:choice;required property var modelData
                                    readonly property var owned:sheet.owner(modelData)
                                    width:editor.width
                                    primary:sheet.selectedClient(modelData)
                                    text:(primary ? "✓  " : "+  ")+(modelData.title || modelData.initialClass || "Untitled app").slice(0,60)+" · "+(modelData.hidden ? "Put away" : Missions.label(modelData.workspace))+(owned && owned.id!==sheet.editingId ? " · "+owned.name : "")
                                    accessibleName:(primary ? "Remove " : "Select ")+(modelData.title || "window")
                                    enabled:!WindowBundles.busy && (!owned || owned.id===sheet.editingId)
                                    onClicked:sheet.toggle(modelData)
                                }
                            }
                            Text {visible:!WindowBundles.clients.length;text:"Open an app first to create a bundle.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                            Flow {
                                width:parent.width;spacing:10
                                ActionButton {id:save;text:sheet.editingId ? "Save changes" : "Create bundle";primary:true;enabled:!WindowBundles.busy && name.text.trim()!=="" && WindowBundles.clients.some(c=>sheet.selectedClient(c));onClicked:WindowBundles.request({action:"save",id:sheet.editingId,name:name.text,members:WindowBundles.clients.filter(c=>sheet.selectedClient(c)).map(c=>({address:c.address,pid:c.pid,initialClass:c.initialClass}))})}
                                ActionButton {text:"New bundle";visible:sheet.editingId!=="";enabled:!WindowBundles.busy;onClicked:{sheet.editingId="";sheet.selected=[];name.text="";name.forceActiveFocus()}}
                            }
                        }
                    }
                    Repeater {
                        id:bundles;model:WindowBundles.items
                        delegate:Rectangle {
                            id:bundleCard;required property var modelData
                            width:body.width;height:actions.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                            Column {
                                id:actions;x:16;y:16;width:parent.width-32;spacing:12
                                Text {width:parent.width;text:bundleCard.modelData.name;font.family:Theme.display;font.pixelSize:Theme.font(23);color:Theme.ink;wrapMode:Text.WordWrap}
                                Text {text:bundleCard.modelData.count+" live windows · "+bundleCard.modelData.hiddenCount+" put away";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                                Flow {
                                    id:mainActions;width:parent.width;spacing:8
                                    ActionButton {text:"Edit";enabled:!WindowBundles.busy;onClicked:sheet.edit(bundleCard.modelData)}
                                    ActionButton {text:"Clear desk";enabled:!WindowBundles.busy && !ClearDesk.active && bundleCard.modelData.count>0 && bundleCard.modelData.hiddenCount===0;onClicked:{sheet.shell.dismiss();ClearDesk.request({action:"start",bundle:bundleCard.modelData.id})}}
                                    ActionButton {id:hideButton;text:"Hide bundle";enabled:!WindowBundles.busy && bundleCard.modelData.count>bundleCard.modelData.hiddenCount;onClicked:WindowBundles.request({action:"hide",id:bundleCard.modelData.id})}
                                    ActionButton {id:restoreButton;text:"Restore bundle";enabled:!WindowBundles.busy && bundleCard.modelData.hiddenCount>0;onClicked:WindowBundles.request({action:"restore",id:bundleCard.modelData.id})}
                                    ActionButton {text:"Dissolve";enabled:!WindowBundles.busy;onClicked:{WindowBundles.request({action:"delete",id:bundleCard.modelData.id});if(sheet.editingId===bundleCard.modelData.id){sheet.editingId="";sheet.selected=[];name.text=""}}}
                                }
                                Text {text:"Move to mission · preserves placement using free windows";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                                Flow {
                                    width:parent.width;spacing:8
                                    Repeater {model:Missions.list;delegate:ActionButton {required property var modelData;text:Missions.label(modelData);enabled:!WindowBundles.busy && bundleCard.modelData.count>0 && bundleCard.modelData.hiddenCount===0;onClicked:WindowBundles.request({action:"move",id:bundleCard.modelData.id,mission:modelData.name})}}
                                }
                                Flow {
                                    width:parent.width;spacing:8;visible:WindowBundles.monitors.length>1
                                    Repeater {model:WindowBundles.monitors;delegate:ActionButton {required property var modelData;text:"Display: "+modelData.name;enabled:!WindowBundles.busy && bundleCard.modelData.count>0 && bundleCard.modelData.hiddenCount===0;onClicked:WindowBundles.request({action:"monitor",id:bundleCard.modelData.id,monitor:modelData.name})}}
                                }
                            }
                            function points(){const h=hideButton.mapToItem(null,hideButton.width/2,hideButton.height/2),r=restoreButton.mapToItem(null,restoreButton.width/2,restoreButton.height/2);return {id:modelData.id,hide:{x:h.x,y:h.y},restore:{x:r.x,y:r.y}}}
                        }
                    }
                    Text {visible:!WindowBundles.items.length;text:"Your bundles will appear here. Start by selecting related windows above.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                }
            }
        }
        Timer {
            interval:200;repeat:true;running:sheet.open && Quickshell.env("MARTIN_OS_TEST")==="1"
            onTriggered:{const p=name.mapToItem(null,name.width/2,name.height/2),s=save.mapToItem(null,save.width/2,save.height/2),rows=[],cards=[];for(let i=0;i<choices.count;i++){const c=choices.itemAt(i),p=c.mapToItem(null,c.width/2,c.height/2);rows.push({address:c.modelData.address,x:p.x,y:p.y})}for(let i=0;i<bundles.count;i++)cards.push(bundles.itemAt(i).points());sheet.testGeometry={open:sheet.open,busy:WindowBundles.busy,message:WindowBundles.message,items:WindowBundles.items,clients:WindowBundles.clients,name:{x:p.x,y:p.y},save:{x:s.x,y:s.y},selected:sheet.selected,version:WindowBundles.version,choices:rows,cards:cards}}
        }
    }
}
