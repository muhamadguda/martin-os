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
    property string selected:""
    property var testGeometry:({})
    function show(){editingId="";selected="";name.text="";testGeometry={};Pockets.message="";open=true;Pockets.refresh();Qt.callLater(()=>name.forceActiveFocus())}
    function edit(item){editingId=item.id;selected=Pockets.key(item.member);name.text=item.name;name.forceActiveFocus()}
    onOpenChanged:Pockets.watching=open
    Connections {target:Pockets;function onSaved(id){sheet.editingId=id}}
    PanelWindow {
        id:scene;screen:sheet.screenModel;visible:sheet.open;color:"transparent"
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-pockets"
        WlrLayershell.keyboardFocus:sheet.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.22}
        Item {
            anchors.fill:parent;anchors.margins:32
            Keys.onEscapePressed:sheet.open=false
            Row {
                id:heading;width:parent.width;spacing:12
                Column {width:parent.width-back.width-12;spacing:6
                    Text {text:"App pockets";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Pull an app over any mission. Put it away without closing it.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                }
                ActionButton {id:back;text:"Return";onClicked:sheet.open=false}
            }
            Flickable {
                id:scroll;anchors {top:heading.bottom;topMargin:20;bottom:parent.bottom;left:parent.left;right:parent.right}
                contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {
                    id:body;width:scroll.width-12;spacing:16
                    Text {width:parent.width;visible:text!=="";text:Pockets.message;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent;wrapMode:Text.WordWrap}
                    Rectangle {
                        width:parent.width;height:editor.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                        Column {
                            id:editor;x:16;y:16;width:parent.width-32;spacing:12
                            Text {text:sheet.editingId ? "Edit pocket" : "Create a pocket";font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink}
                            Rectangle {width:parent.width;height:48;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:name.activeFocus ? Theme.accent : Theme.a(Theme.line,.3)
                                TextInput {id:name;anchors.fill:parent;anchors.margins:12;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink;maximumLength:40;clip:true;activeFocusOnTab:true;enabled:!Pockets.busy;Accessible.name:"Pocket name"
                                    Text {anchors.verticalCenter:parent.verticalCenter;visible:!name.text;text:"Name, e.g. Terminal or Notes";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                                    Keys.onEscapePressed:sheet.open=false
                                }
                            }
                            Text {width:parent.width;text:"Choose one open window. Pocket names and sizes persist; app membership lasts until the window closes.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft;wrapMode:Text.WordWrap}
                            Repeater {id:choices;model:Pockets.clients
                                delegate:ActionButton {required property var modelData;readonly property var owned:Pockets.owner(modelData);width:editor.width;primary:sheet.selected===Pockets.key(modelData);text:(primary ? "✓  " : "+  ")+(modelData.title || modelData.initialClass).slice(0,60)+(owned ? " · "+owned.name : "");enabled:!Pockets.busy && (!owned || owned.id===sheet.editingId);onClicked:sheet.selected=Pockets.key(modelData)}
                            }
                            Text {visible:Pockets.clients.length===0;text:"Open an app to create a pocket.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                            Flow {width:parent.width;spacing:8
                                ActionButton {id:save;text:sheet.editingId ? "Save changes" : "Create pocket";primary:true;enabled:!Pockets.busy && name.text.trim()!=="" && Pockets.clients.some(c=>Pockets.key(c)===sheet.selected);onClicked:{const c=Pockets.clients.find(c=>Pockets.key(c)===sheet.selected);Pockets.request({action:"save",id:sheet.editingId,name:name.text,member:{address:c.address,pid:c.pid,initialClass:c.initialClass}})}}
                                ActionButton {text:"New pocket";visible:sheet.editingId!=="";enabled:!Pockets.busy;onClicked:{sheet.editingId="";sheet.selected="";name.text="";name.forceActiveFocus()}}
                            }
                        }
                    }
                    Repeater {model:Pockets.items
                        delegate:Rectangle {id:card;required property var modelData;width:body.width;height:actions.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                            Column {id:actions;x:16;y:16;width:parent.width-32;spacing:10
                                Text {width:parent.width;text:card.modelData.name;font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink;wrapMode:Text.WordWrap}
                                Text {width:parent.width;text:card.modelData.title+(card.modelData.available ? (card.modelData.shown ? " · On your desk" : " · Put away") : "");font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft;wrapMode:Text.WordWrap}
                                Flow {width:parent.width;spacing:8
                                    ActionButton {text:"Edit";enabled:!Pockets.busy;onClicked:sheet.edit(card.modelData)}
                                    ActionButton {text:card.modelData.here ? "Put away" : "Pull out here";enabled:!Pockets.busy && card.modelData.available;onClicked:{sheet.shell.dismiss();Pockets.request({action:"toggle",id:card.modelData.id})}}
                                    ActionButton {text:"Put away";enabled:!Pockets.busy && card.modelData.available && card.modelData.shown;onClicked:Pockets.request({action:"hide",id:card.modelData.id})}
                                    ActionButton {text:card.modelData.available ? "Release here" : "Remove empty pocket";enabled:!Pockets.busy;onClicked:{Pockets.request({action:"release",id:card.modelData.id});if(sheet.editingId===card.modelData.id){sheet.editingId="";sheet.selected="";name.text=""}}}
                                }
                            }
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:sheet.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}},rows=[];for(let i=0;i<choices.count;i++){const c=choices.itemAt(i);rows.push(Object.assign({address:c.modelData.address},point(c)))}sheet.testGeometry={name:point(name),save:point(save),choices:rows}}}
    }
}
