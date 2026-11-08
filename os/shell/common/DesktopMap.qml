pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"
Scope {
    id:map
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string search:""
    property string selected:""
    property string message:""
    property var dragged:null
    property bool dragging:false
    property var testGeometry:({})
    readonly property var screens:DisplaySetups.monitors
    readonly property var places:Missions.list.filter(w=>!search || (Missions.label(w)+" "+Missions.goalOf(w)+" "+Missions.windowsOf(w).map(t=>t.title+" "+(t.wayland ? t.wayland.appId : "")).join(" ")).toLowerCase().includes(search.toLowerCase()))
    function client(t){return WindowMode.clients.find(c=>c.address===Missions.address(t).slice(8))}
    function toplevel(address){return Hyprland.toplevels.values.find(t=>Missions.address(t).slice(8)===address)}
    function selectedWindow(){return toplevel(selected)}
    function show(){search="";selected="";message="";testGeometry={};open=true;WindowMode.refresh();DisplaySetups.refresh();Qt.callLater(()=>content.forceActiveFocus())}
    function enter(t){if(!t)return;open=false;pending=t;focusReturn.restart()}
    property var pending:null
    Timer {id:focusReturn;interval:100;onTriggered:{WindowMode.focus(map.pending);map.pending=null}}
    function move(t,w){if(!t || !w)return;if(ClearDesk.active || ClearDesk.busy){message="Return from clear desk before moving windows.";return}if(Pockets.isPocket(Missions.address(t))){message="Release this app from its pocket before moving it.";return}WindowMode.moveTo(t,w);message="Moved to "+Missions.label(w)+".";selected=Missions.address(t).slice(8)}
    function monitorFor(w){const t=Missions.windowsOf(w)[0],c=t ? client(t) : null;return screens.find(m=>c && m.id===c.monitor) || screens.find(m=>m.activeWorkspace.name===w.name) || screens[0] || {x:0,y:0,width:1536,height:864,scale:1,transform:0,name:"Unassigned"}}
    function logical(m){return {width:(m.transform%2 ? m.height : m.width)/m.scale,height:(m.transform%2 ? m.width : m.height)/m.scale}}
    Timer {interval:1200;repeat:true;running:map.open;onTriggered:{WindowMode.refresh();DisplaySetups.refresh()}}
    PanelWindow {
        id:scene;screen:map.screenModel;visible:map.open;color:"transparent"
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-desktop-map"
        WlrLayershell.keyboardFocus:map.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.15}
        Item {
            id:content;anchors.fill:parent;anchors.margins:28;focus:true
            Keys.onEscapePressed:map.open=false
            Row {id:heading;width:parent.width;spacing:12
                Column {width:parent.width-searchBox.width-back.width-24;spacing:6
                    Text {text:"Desktop map";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Your displays, missions and window positions. Select an app or drag it to another mission.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                }
                Rectangle {id:searchBox;width:260;height:42;color:Theme.surface;radius:Theme.corner("field",8);border.width:1;border.color:Theme.a(Theme.line,.3)
                    TextInput {id:find;anchors.fill:parent;anchors.margins:10;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);clip:true;activeFocusOnTab:true;Accessible.name:"Find a mission or window";text:map.search;onTextEdited:map.search=text;Keys.onEscapePressed:map.open=false
                        Text {visible:!find.text;text:"Find a place or app…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                    }
                }
                ActionButton {id:back;text:"Return";onClicked:map.open=false}
            }
            Flickable {
                id:scroll;anchors {top:heading.bottom;topMargin:18;bottom:parent.bottom;left:parent.left;right:parent.right}
                contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:body;width:scroll.width-12;spacing:16
                    Rectangle {width:parent.width;height:146;radius:Theme.corner("dialog",14);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                        Text {x:16;y:12;text:"Connected displays";color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        Item {id:physical;x:16;y:38;width:parent.width-32;height:92
                            readonly property real minX:map.screens.length ? Math.min(...map.screens.map(m=>m.x)) : 0
                            readonly property real minY:map.screens.length ? Math.min(...map.screens.map(m=>m.y)) : 0
                            readonly property real extentX:map.screens.length ? Math.max(...map.screens.map(m=>m.x+map.logical(m).width))-minX : 1536
                            readonly property real extentY:map.screens.length ? Math.max(...map.screens.map(m=>m.y+map.logical(m).height))-minY : 864
                            readonly property real fit:Math.min(width/Math.max(1,extentX),height/Math.max(1,extentY))
                            Repeater {model:map.screens;delegate:Rectangle {required property var modelData
                                x:(modelData.x-physical.minX)*physical.fit;y:(modelData.y-physical.minY)*physical.fit;width:map.logical(modelData).width*physical.fit;height:map.logical(modelData).height*physical.fit
                                radius:3;color:Theme.a(Theme.accent,.12);border.width:modelData.focused ? 2 : 1;border.color:Theme.accent
                                Text {anchors.centerIn:parent;width:parent.width-8;text:parent.modelData.name+"\n"+parent.modelData.activeWorkspace.name;font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.ink;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight}
                            }}
                        }
                    }
                    Flow {width:parent.width;spacing:8
                        Text {height:40;verticalAlignment:Text.AlignVCenter;text:map.selectedWindow() ? "Selected: "+map.selectedWindow().title : "Select a window in a mission below";width:Math.min(560,parent.width-200);elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                        ActionButton {text:"Return to selected app";enabled:!!map.selectedWindow();onClicked:map.enter(map.selectedWindow())}
                    }
                    Text {width:parent.width;visible:text!=="";text:map.message;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent;wrapMode:Text.WordWrap}
                    Text {visible:map.places.length===0;text:"No missions match this search.";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    Grid {id:cards;width:parent.width;columns:Math.max(1,Math.floor(width/350));spacing:14
                        Repeater {id:missions;model:map.places
                            delegate:Rectangle {id:card;required property var modelData;required property int index
                                readonly property var monitor:map.monitorFor(modelData)
                                readonly property var wins:Missions.windowsOf(modelData).filter(t=>!String(t.workspace.name).startsWith("special:"))
                                width:(cards.width-(cards.columns-1)*cards.spacing)/cards.columns;height:310;radius:Theme.corner("dialog",14);color:drop.containsDrag ? Theme.a(Theme.accent,.15) : Theme.surface;border.width:Missions.current && Missions.current.name===modelData.name ? 2 : 1;border.color:drop.containsDrag ? Theme.accent : Theme.a(Theme.line,.35)
                                Text {x:14;y:12;width:parent.width-28;text:Missions.label(card.modelData);font.family:Theme.display;font.pixelSize:Theme.font(20);color:Theme.ink;elide:Text.ElideRight}
                                Text {x:14;y:40;width:parent.width-28;text:card.monitor.name+" · "+card.wins.length+" apps";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim;elide:Text.ElideRight}
                                Rectangle {id:desk;x:14;y:66;width:parent.width-28;height:174;color:Theme.view;radius:6;clip:true
                                    readonly property var dimensions:map.logical(card.monitor)
                                    readonly property real fit:Math.min(width/dimensions.width,height/dimensions.height)
                                    Repeater {id:windows;model:card.wins
                                        delegate:Rectangle {id:window;required property var modelData;required property int index
                                            readonly property var c:map.client(modelData)
                                            readonly property string address:Missions.address(modelData).slice(8)
                                            x:c ? Math.max(0,Math.min(desk.width-24,(c.at[0]-card.monitor.x)*desk.fit)) : index*20;y:c ? Math.max(0,Math.min(desk.height-24,(c.at[1]-card.monitor.y)*desk.fit)) : index*18
                                            width:c ? Math.min(desk.width-x,Math.max(24,c.size[0]*desk.fit)) : 100;height:c ? Math.min(desk.height-y,Math.max(24,c.size[1]*desk.fit)) : 70
                                            activeFocusOnTab:true;Accessible.role:Accessible.Button;Accessible.name:modelData.title;Accessible.onPressAction:map.enter(modelData)
                                            Keys.onReturnPressed:map.enter(modelData)
                                            Keys.onSpacePressed:map.selected=address
                                            color:Theme.surface;radius:3;border.width:map.selected===address ? 2 : 1;border.color:map.selected===address ? Theme.accent : Theme.a(Theme.line,.5);clip:true
                                            ScreencopyView {id:preview;anchors.fill:parent;anchors.margins:2;captureSource:map.open && Hyprland.toplevels.values.includes(window.modelData) ? window.modelData.wayland : null;live:map.open && card.y+card.height+cards.y>scroll.contentY && card.y+cards.y<scroll.contentY+scroll.height;paintCursor:false;constraintSize:Qt.size(window.width,window.height)}
                                            Text {anchors.centerIn:parent;width:parent.width-8;visible:!preview.hasContent;text:window.modelData.title;elide:Text.ElideRight;horizontalAlignment:Text.AlignHCenter;font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.ink}
                                            Rectangle {anchors {bottom:parent.bottom;left:parent.left;right:parent.right} height:18;color:Theme.a(Theme.bg,.9)
                                                Text {anchors.fill:parent;anchors.margins:2;text:window.modelData.title;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(9);color:Theme.ink}
                                            }
                                            MouseArea {anchors.fill:parent;cursorShape:Qt.PointingHandCursor;drag.target:ghost;drag.threshold:10
                                                onPressed:mouse=>{window.forceActiveFocus();map.selected=window.address;map.dragged=window.modelData;const p=mapToItem(content,mouse.x,mouse.y);ghost.x=p.x-70;ghost.y=p.y-30}
                                                onPositionChanged:if(drag.active)map.dragging=true
                                                onReleased:{if(map.dragging)ghost.Drag.drop();map.dragging=false}
                                                onCanceled:map.dragging=false
                                                onDoubleClicked:map.enter(window.modelData)
                                            }
                                            function point(){const p=mapToItem(null,width/2,height/2);return {address:address,x:p.x,y:p.y}}
                                        }
                                    }
                                }
                                Text {x:14;y:246;width:parent.width-28;text:Missions.goalOf(card.modelData) || "No intention saved";elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.soft}
                                Row {x:14;y:270;spacing:8
                                    ActionButton {id:go;text:"Enter mission";onClicked:{Missions.resume(card.modelData);map.open=false}}
                                    ActionButton {id:move;text:"Move selected here";enabled:!!map.selectedWindow() && !ClearDesk.active;onClicked:map.move(map.selectedWindow(),card.modelData)}
                                }
                                DropArea {id:drop;anchors.fill:parent;keys:["desktop-map-window"];onDropped:drop=>{map.move(map.dragged,card.modelData);drop.acceptProposedAction()}}
                                function points(){const target=move.mapToItem(null,move.width/2,move.height/2),enter=go.mapToItem(null,go.width/2,go.height/2),items=[];for(let i=0;i<windows.count;i++)items.push(windows.itemAt(i).point());return {name:modelData.name,move:{x:target.x,y:target.y},enter:{x:enter.x,y:enter.y},windows:items}}
                            }
                        }
                    }
                }
            }
            Rectangle {id:ghost;width:140;height:60;visible:map.dragging;z:100;color:Theme.surface;radius:Theme.corner("field",8);border.width:2;border.color:Theme.accent;opacity:.95
                Drag.active:map.dragging;Drag.source:map;Drag.keys:["desktop-map-window"];Drag.hotSpot.x:70;Drag.hotSpot.y:30
                Text {anchors.centerIn:parent;width:parent.width-14;text:map.dragged ? map.dragged.title : "";elide:Text.ElideRight;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
            }
        }
        Timer {interval:150;repeat:true;running:map.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const rows=[];for(let i=0;i<missions.count;i++)rows.push(missions.itemAt(i).points());const p=find.mapToItem(null,find.width/2,find.height/2);map.testGeometry={missions:rows,selected:map.selected,search:map.search,find:{x:p.x,y:p.y}}}}
    }
}
