pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Item {
                id:space
    required property var world
    property bool embedded:false
                anchors.fill:parent
                focus:true;Component.onCompleted:forceActiveFocus()
                Keys.onEscapePressed:world.open=false
                Keys.onPressed:event=> {
                    const columns=Math.max(1,Math.floor(cards.width/290))
                    if((event.key===Qt.Key_Tab || event.key===Qt.Key_Backtab) && event.modifiers & Qt.AltModifier) {world.cycle(!!(event.modifiers & Qt.ShiftModifier));event.accepted=true} // Fallback for shortcuts not consumed by the compositor.
                    else if(event.key===Qt.Key_Home || event.key===Qt.Key_End) {world.selected=event.key===Qt.Key_Home ? 0 : Math.max(0,world.windows.length-1);event.accepted=true}
                    else if(event.key===Qt.Key_Right || event.key===Qt.Key_Left || event.key===Qt.Key_Up || event.key===Qt.Key_Down) {const step=event.key===Qt.Key_Right ? 1 : event.key===Qt.Key_Left ? -1 : event.key===Qt.Key_Down ? columns : -columns;world.selected=Math.max(0,Math.min(world.windows.length-1,world.selected+step));event.accepted=true}
                    else if(event.key===Qt.Key_Return || event.key===Qt.Key_Enter) {world.enter(world.windows[world.selected]);event.accepted=true}
                }
                Keys.onReleased:event=> { if(event.key===Qt.Key_Alt && world.cycling) {world.enter(world.windows[world.selected]);event.accepted=true} }
                Row {
                    id:heading;width:parent.width;spacing:16
                    Column {
                        visible:!space.embedded;width:parent.width-350;spacing:6
                        Text { text:Theme.id==="tide" ? "Everything, within reach." : Theme.id==="atlas" ? "Places & what lives in them." : Theme.id==="observatory" ? "Your open constellation." : Theme.id==="vanguard" ? "Active field." : Theme.id==="monolith" ? "Return to your work." : "Pick up a thread.";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink }
                        Text { text:"Click a window to return. Drag its preview onto a mission to move it.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft }
                    }
                    Rectangle {
                        width:230;height:40;radius:Theme.upper ? 2 : 12;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,0.2)
                        TextInput {
                            anchors.fill:parent;anchors.margins:11;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;verticalAlignment:TextInput.AlignVCenter;clip:true
                            text:world.search;onTextEdited:world.search=text
                            Text { anchors.verticalCenter:parent.verticalCenter;visible:!parent.text;text:"Find an open window…";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim }
                            Keys.onEscapePressed:world.open=false
                            Keys.onReturnPressed:world.enter(world.windows[world.selected])
                        }
                    }
                    ActionButton { visible:!space.embedded;text:"Return";onClicked:world.open=false }
                }
                ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id:missions
                    x:0;y:space.embedded ? 54 : 82;width:parent.width;height:62;orientation:ListView.Horizontal;spacing:10;clip:true
                    model:Missions.list
                    delegate:Rectangle {
                        id:place;required property var modelData
                        width:Math.max(140,Math.min(230,caption.implicitWidth+40));height:58;radius:Theme.upper ? 2 : 12
                        color:drop.containsDrag ? Theme.a(Theme.accent,0.25) : Missions.currentName===Missions.label(modelData) ? Theme.a(Theme.accent,0.12) : Theme.surface
                        border.width:1;border.color:drop.containsDrag || Missions.currentName===Missions.label(modelData) ? Theme.accent : Theme.a(Theme.line,0.15)
                        Column { x:16;anchors.verticalCenter:parent.verticalCenter;spacing:5
                            Text { id:caption;text:Missions.label(place.modelData);font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink }
                            Text { text:drop.containsDrag ? "Release to move here" : Missions.windowsOf(place.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(10);color:drop.containsDrag ? Theme.accent : Theme.dim }
                        }
                        MouseArea { anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked: { Missions.resume(place.modelData);world.filter="mission" } }
                        DropArea { id:drop;anchors.fill:parent;keys:["martin-window"];onDropped:event=> { WindowMode.moveTo(world.draggedWindow,place.modelData);event.acceptProposedAction() } }
                    }
                }
                Flow {
                    id:filters;x:0;y:space.embedded ? 124 : 160;spacing:10
                    width:Math.max(200,parent.width-styleButtons.width-16)
                    ActionButton { text:"This mission";primary:world.filter==="mission";onClicked:world.filter="mission" }
                    ActionButton { text:"All missions";primary:world.filter==="all";onClicked:world.filter="all" }
                    ActionButton { text:"Bundles";onClicked:world.shell.openBundles() }
                    ActionButton {text:"Pockets";onClicked:world.shell.openPockets()}
                    ActionButton {text:ClearDesk.active ? "Return to desk" : "Clear desk";enabled:ClearDesk.active || world.windows.length>0;onClicked:world.shell.clearDesk(world.windows[world.selected])}
                    ActionButton { id:minimizedFilter;text:"Minimized · "+Hyprland.toplevels.values.filter(w=>world.hidden(w)).length;primary:world.filter==="minimized";onClicked:world.filter="minimized" }
                }
                Row {
                    id:styleButtons
                    anchors.right:parent.right;y:filters.y;spacing:8
                    ActionButton { text:"Tiles";primary:WindowMode.style==="tiles";onClicked:WindowMode.choose("tiles") }
                    ActionButton { text:"Free windows";primary:WindowMode.style==="free";onClicked:WindowMode.choose("free") }
                }
                GridView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id:cards;x:0;y:Math.max(space.embedded ? 174 : 218,filters.y+filters.height+14);width:parent.width;height:parent.height-y-arrangementControls.height-12;clip:true
                    cellWidth:width/Math.max(1,Math.floor(width/290));cellHeight:cardHeight+18
                    readonly property real cardHeight:Math.min(224,Math.max(128,height-8))
                    model:world.windows
                    currentIndex:world.selected
                    onCurrentIndexChanged:positionViewAtIndex(currentIndex,GridView.Contain)
                    delegate:Rectangle {
                        id:card;required property var modelData
                        required property int index
                        readonly property bool hasPreview:image.hasContent
                        width:cards.cellWidth-16;height:cards.cardHeight;radius:Theme.upper ? 2 : 14;color:Theme.surface
                        border.width:world.selected===index ? 2 : 1;border.color:hover.containsMouse || world.selected===index ? Theme.accent : Theme.a(Theme.line,0.2)
                        Accessible.role:Accessible.Button;Accessible.name:(world.hidden(modelData) ? "Restore " : "Return to ")+(modelData.title || "app")
                        Accessible.onPressAction:world.enter(modelData)
                        MouseArea { id:hover;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.NoButton }
                        Rectangle {
                            id:preview;x:10;y:10;width:parent.width-20;height:card.height-96;radius:8;color:Theme.view;clip:true
                            ScreencopyView {
                                id:image;anchors.centerIn:parent
                                width:sourceSize.width>0 ? Math.min(parent.width,parent.height*sourceSize.width/sourceSize.height) : parent.width
                                height:sourceSize.height>0 ? Math.min(parent.height,parent.width*sourceSize.height/sourceSize.width) : parent.height
                                captureSource:card.modelData.wayland;live:world.open && card.y+card.height>cards.contentY && card.y<cards.contentY+cards.height;paintCursor:false;constraintSize:Qt.size(preview.width,preview.height)
                            }
                            Image { anchors.centerIn:parent;width:44;height:44;source:Apps.iconFor(world.appId(card.modelData));visible:!image.hasContent }
                            MouseArea {
                                anchors.fill:parent;cursorShape:Qt.PointingHandCursor;drag.target:ghost;drag.threshold:10
                                onPressed:mouse=> {world.draggedWindow=card.modelData;const p=mapToItem(space,mouse.x,mouse.y);ghost.x=p.x-100;ghost.y=p.y-50}
                                onPositionChanged:if(drag.active)world.dragging=true
                                onReleased: {if(world.dragging)ghost.Drag.drop();world.dragging=false}
                                onCanceled:world.dragging=false
                                onClicked:world.enter(card.modelData)
                            }
                        }
                        Image { x:14;y:preview.height+23;width:22;height:22;source:Apps.iconFor(world.appId(card.modelData)) }
                        Text { x:46;y:preview.height+21;width:parent.width-60;text:card.modelData.title || "Untitled app";elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;MouseArea { anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:world.enter(card.modelData) } }
                        Text { x:46;y:preview.height+41;width:parent.width-60;text:world.hidden(card.modelData) ? "Minimized · click to restore" : Missions.label(card.modelData.workspace)+(card.modelData.activated ? " · In focus" : "");elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.dim }
                        Row {
                            x:10;y:card.height-32;spacing:5
                            Repeater {
                                model:world.hidden(card.modelData) ? ["Restore","Close"] : ["Minimize","Maximize","Close"]
                                delegate:Rectangle {
                                    required property string modelData;width:Math.max(62,label.implicitWidth+16);height:24;radius:4
                                    color:action.containsMouse ? Theme.a(Theme.accent,0.15) : "transparent"
                                    Text { id:label;anchors.centerIn:parent;text:modelData;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.accent }
                                    MouseArea { id:action;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                                        onClicked: { if(parent.modelData==="Restore")world.enter(card.modelData);else if(parent.modelData==="Minimize")WindowMode.minimize(card.modelData);else if(parent.modelData==="Maximize") {WindowMode.maximize(card.modelData);world.enter(card.modelData)}else Hyprland.dispatch("closewindow "+Missions.address(card.modelData)) }
                                    }
                                    Accessible.role:Accessible.Button;Accessible.name:modelData
                                }
                            }
                        }
                    }
                }
                Column {
                    anchors.centerIn:cards;visible:!world.windows.length;spacing:14;width:Math.min(480,cards.width)
                    Text { width:parent.width;horizontalAlignment:Text.AlignHCenter;text:world.filter==="minimized" ? "Nothing put away." : world.search ? "No windows match that thought." : "Room for something new.";font.family:Theme.display;font.pixelSize:Theme.font(28);color:Theme.ink }
                    Text { width:parent.width;horizontalAlignment:Text.AlignHCenter;text:world.filter==="minimized" ? "Minimized apps will wait here for you." : "Open an app from the orb, or look across all your missions.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim }
                    ActionButton { anchors.horizontalCenter:parent.horizontalCenter;text:"All missions";visible:world.filter!=="all";onClicked:world.filter="all" }
                }
                WindowArrangement {id:arrangementControls;anchors.bottom:parent.bottom;width:parent.width}
            
 Rectangle {
                id:ghost;width:200;height:100;visible:world.dragging;z:100;radius:12;color:Theme.surface;border.width:2;border.color:Theme.accent;opacity:0.92
                Drag.active:world.dragging;Drag.source:world.draggedWindow;Drag.keys:["martin-window"];Drag.hotSpot.x:100;Drag.hotSpot.y:50
                Text { anchors.fill:parent;anchors.margins:16;text:world.draggedWindow ? world.draggedWindow.title : "";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink }
            }
 Timer {
                interval:200;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                onTriggered: {
                    const rows=[],places=[]
                    for(let i=0;i<cards.count;i++) {const item=cards.itemAtIndex(i);if(item) {const p=item.mapToItem(null,item.width/2,(item.height-96)/2+10),m=item.mapToItem(null,42,item.height-20);rows.push({address:Missions.address(item.modelData),point:{x:p.x,y:p.y},minimize:{x:m.x,y:m.y},preview:item.hasPreview})}}
                    for(let i=0;i<missions.count;i++) {const item=missions.itemAtIndex(i);if(item) {const p=item.mapToItem(null,item.width/2,item.height/2);places.push({name:Missions.label(item.modelData),point:{x:p.x,y:p.y}})}}
                    const f=minimizedFilter.mapToItem(null,minimizedFilter.width/2,minimizedFilter.height/2)
                    world.testGeometry={ready:space.activeFocus,cycling:world.cycling,frozen:world.frozenOrder,selected:world.selected,selectedAddress:world.selectedAddress,order:world.windows.map(w=>Missions.address(w)),rows:rows,missions:places,restore:rows.length ? rows[0].point : {},filter:world.filter,minimized:{x:f.x,y:f.y},open:world.open}
                }
            }
}
