pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Scope {
    id:world
    property bool open:false
    property string filter:"mission"
    property string search:""
    property var draggedWindow:null
    property bool dragging:false
    property bool cycling:false
    property int selected:0
    property var frozenOrder:[]
    onOpenChanged: { if(open)frozenOrder=windows.slice();else frozenOrder=[] }
    property var testGeometry:({})
    onWindowsChanged:selected=Math.max(0,Math.min(selected,windows.length-1))
    function toggle() { open=!open;filter="mission";search="";selected=0;cycling=false }
    function cycle(back) {filter="all";search="";if(!windows.length)return;selected=open ? (selected+(back ? -1 : 1)+windows.length)%windows.length : back ? windows.length-1 : Math.min(1,windows.length-1);cycling=true;open=true}
    function hidden(window) { return window.workspace && window.workspace.name==="special:martin-hidden" }
    function appId(window) { return window.wayland ? window.wayland.appId : (window.lastIpcObject.class || "") }
    property var pendingWindow:null
    function enter(window) { pendingWindow=window;open=false;focusReturn.restart() }
    Timer { id:focusReturn;interval:100;onTriggered: {WindowMode.focus(world.pendingWindow);world.pendingWindow=null} }
    readonly property var windows:Hyprland.toplevels.values.slice().sort((a,b)=> {
        if(world.open && world.frozenOrder.length) {
            const ai=world.frozenOrder.indexOf(a),bi=world.frozenOrder.indexOf(b)
            return (ai<0 ? 999 : ai)-(bi<0 ? 999 : bi)
        }
        if(a.activated!==b.activated)return a.activated ? -1 : 1
        const ca=WindowMode.clients.find(c=>c.address===Missions.address(a).slice(8)),cb=WindowMode.clients.find(c=>c.address===Missions.address(b).slice(8))
        return (ca ? ca.focusHistoryID : 999)-(cb ? cb.focusHistoryID : 999)
    }).filter(window=> {
        if(search && !(window.title+" "+appId(window)).toLowerCase().includes(search.toLowerCase()))return false
        if(filter==="minimized")return hidden(window)
        if(filter==="all")return true
        return window.workspace && Missions.current && window.workspace.id===Missions.current.id
    })
    LazyLoader {
        active:world.open
        PanelWindow {
            id:scene
            anchors { top:true;bottom:true;left:true;right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-windows"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive;color:"transparent"
            Rectangle { anchors.fill:parent;color:Theme.a(Theme.bg,0.96) }
            RealmBackdrop { anchors.fill:parent;opacity:0.28 }
            Item {
                id:space
                anchors.fill:parent;anchors.margins:32
                focus:true;Component.onCompleted:forceActiveFocus()
                Keys.onEscapePressed:world.open=false
                Keys.onPressed:event=> {
                    const columns=Math.max(1,Math.floor(cards.width/290))
                    if(event.key===Qt.Key_Tab && event.modifiers & Qt.AltModifier) {world.selected=(world.selected+(event.modifiers & Qt.ShiftModifier ? -1 : 1)+world.windows.length)%Math.max(1,world.windows.length);world.cycling=true;event.accepted=true}
                    else if(event.key===Qt.Key_Right || event.key===Qt.Key_Left || event.key===Qt.Key_Up || event.key===Qt.Key_Down) {const step=event.key===Qt.Key_Right ? 1 : event.key===Qt.Key_Left ? -1 : event.key===Qt.Key_Down ? columns : -columns;world.selected=Math.max(0,Math.min(world.windows.length-1,world.selected+step));event.accepted=true}
                    else if(event.key===Qt.Key_Return || event.key===Qt.Key_Enter) {world.enter(world.windows[world.selected]);event.accepted=true}
                }
                Keys.onReleased:event=> { if(event.key===Qt.Key_Alt && world.cycling) {world.enter(world.windows[world.selected]);event.accepted=true} }
                Row {
                    id:heading;width:parent.width;spacing:16
                    Column {
                        width:parent.width-350;spacing:6
                        Text { text:Theme.id==="tide" ? "Everything, within reach." : Theme.id==="atlas" ? "Places & what lives in them." : Theme.id==="observatory" ? "Your open constellation." : Theme.id==="vanguard" ? "Active field." : Theme.id==="monolith" ? "Return to your work." : "Pick up a thread.";font.family:Theme.display;font.pixelSize:30;color:Theme.ink }
                        Text { text:"Click a window to return. Drag its preview onto a mission to move it.";font.family:Theme.ui;font.pixelSize:12;color:Theme.soft }
                    }
                    Rectangle {
                        width:230;height:40;radius:Theme.upper ? 2 : 12;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,0.2)
                        TextInput {
                            anchors.fill:parent;anchors.margins:11;font.family:Theme.ui;font.pixelSize:13;color:Theme.ink;verticalAlignment:TextInput.AlignVCenter;clip:true
                            text:world.search;onTextEdited:world.search=text
                            Text { anchors.verticalCenter:parent.verticalCenter;visible:!parent.text;text:"Find an open window…";font.family:Theme.ui;font.pixelSize:13;color:Theme.dim }
                            Keys.onEscapePressed:world.open=false
                            Keys.onReturnPressed:world.enter(world.windows[world.selected])
                        }
                    }
                    ActionButton { text:"Return";onClicked:world.open=false }
                }
                ListView {
                    id:missions
                    x:0;y:82;width:parent.width;height:62;orientation:ListView.Horizontal;spacing:10;clip:true
                    model:Missions.list
                    delegate:Rectangle {
                        id:place;required property var modelData
                        width:Math.max(140,Math.min(230,caption.implicitWidth+40));height:58;radius:Theme.upper ? 2 : 12
                        color:drop.containsDrag ? Theme.a(Theme.accent,0.25) : Missions.currentName===Missions.label(modelData) ? Theme.a(Theme.accent,0.12) : Theme.surface
                        border.width:1;border.color:drop.containsDrag || Missions.currentName===Missions.label(modelData) ? Theme.accent : Theme.a(Theme.line,0.15)
                        Column { x:16;anchors.verticalCenter:parent.verticalCenter;spacing:5
                            Text { id:caption;text:Missions.label(place.modelData);font.family:Theme.ui;font.pixelSize:13;color:Theme.ink }
                            Text { text:drop.containsDrag ? "Release to move here" : Missions.windowsOf(place.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:10;color:drop.containsDrag ? Theme.accent : Theme.dim }
                        }
                        MouseArea { anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked: { Missions.go(place.modelData);world.filter="mission" } }
                        DropArea { id:drop;anchors.fill:parent;keys:["martin-window"];onDropped:event=> { WindowMode.moveTo(world.draggedWindow,place.modelData);event.acceptProposedAction() } }
                    }
                }
                Row {
                    id:filters;x:0;y:160;spacing:10
                    ActionButton { text:"This mission";primary:world.filter==="mission";onClicked:world.filter="mission" }
                    ActionButton { text:"All missions";primary:world.filter==="all";onClicked:world.filter="all" }
                    ActionButton { id:minimizedFilter;text:"Minimized · "+Hyprland.toplevels.values.filter(w=>world.hidden(w)).length;primary:world.filter==="minimized";onClicked:world.filter="minimized" }
                }
                Row {
                    anchors.right:parent.right;y:160;spacing:8
                    ActionButton { text:"Tiles";primary:WindowMode.style==="tiles";onClicked:WindowMode.choose("tiles") }
                    ActionButton { text:"Free windows";primary:WindowMode.style==="free";onClicked:WindowMode.choose("free") }
                }
                GridView {
                    id:cards;x:0;y:218;width:parent.width;height:parent.height-y-38;clip:true
                    cellWidth:width/Math.max(1,Math.floor(width/290));cellHeight:242
                    model:world.windows
                    currentIndex:world.selected
                    onCurrentIndexChanged:positionViewAtIndex(currentIndex,GridView.Contain)
                    delegate:Rectangle {
                        id:card;required property var modelData
                        required property int index
                        width:cards.cellWidth-16;height:224;radius:Theme.upper ? 2 : 14;color:Theme.surface
                        border.width:world.selected===index ? 2 : 1;border.color:hover.containsMouse || world.selected===index ? Theme.accent : Theme.a(Theme.line,0.2)
                        Accessible.role:Accessible.Button;Accessible.name:(world.hidden(modelData) ? "Restore " : "Return to ")+(modelData.title || "app")
                        Accessible.onPressAction:world.enter(modelData)
                        MouseArea { id:hover;anchors.fill:parent;hoverEnabled:true;acceptedButtons:Qt.NoButton }
                        Rectangle {
                            id:preview;x:10;y:10;width:parent.width-20;height:128;radius:8;color:Theme.view;clip:true
                            ScreencopyView {
                                id:image;anchors.centerIn:parent
                                width:sourceSize.width>0 ? Math.min(parent.width,parent.height*sourceSize.width/sourceSize.height) : parent.width
                                height:sourceSize.height>0 ? Math.min(parent.height,parent.width*sourceSize.height/sourceSize.width) : parent.height
                                captureSource:card.modelData.wayland;live:world.open;paintCursor:false;constraintSize:Qt.size(preview.width,preview.height)
                            }
                            Image { anchors.centerIn:parent;width:44;height:44;source:Apps.iconFor(world.appId(card.modelData));visible:!image.hasContent }
                            MouseArea {
                                anchors.fill:parent;cursorShape:Qt.PointingHandCursor;drag.target:ghost;drag.threshold:10
                                onPressed:mouse=> {world.draggedWindow=card.modelData;const p=mapToItem(scene.contentItem,mouse.x,mouse.y);ghost.x=p.x-100;ghost.y=p.y-50}
                                onPositionChanged:if(drag.active)world.dragging=true
                                onReleased: {if(world.dragging)ghost.Drag.drop();world.dragging=false}
                                onCanceled:world.dragging=false
                                onClicked:world.enter(card.modelData)
                            }
                        }
                        Image { x:14;y:151;width:22;height:22;source:Apps.iconFor(world.appId(card.modelData)) }
                        Text { x:46;y:149;width:parent.width-60;text:card.modelData.title || "Untitled app";elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:13;color:Theme.ink;MouseArea { anchors.fill:parent;cursorShape:Qt.PointingHandCursor;onClicked:world.enter(card.modelData) } }
                        Text { x:46;y:169;width:parent.width-60;text:world.hidden(card.modelData) ? "Minimized · click to restore" : Missions.label(card.modelData.workspace)+(card.modelData.activated ? " · In focus" : "");elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:10;color:Theme.dim }
                        Row {
                            x:10;y:192;spacing:5
                            Repeater {
                                model:world.hidden(card.modelData) ? ["Restore","Close"] : ["Minimize","Maximize","Close"]
                                delegate:Rectangle {
                                    required property string modelData;width:Math.max(62,label.implicitWidth+16);height:24;radius:4
                                    color:action.containsMouse ? Theme.a(Theme.accent,0.15) : "transparent"
                                    Text { id:label;anchors.centerIn:parent;text:modelData;font.family:Theme.ui;font.pixelSize:11;color:Theme.accent }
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
                    Text { width:parent.width;horizontalAlignment:Text.AlignHCenter;text:world.filter==="minimized" ? "Nothing put away." : world.search ? "No windows match that thought." : "Room for something new.";font.family:Theme.display;font.pixelSize:28;color:Theme.ink }
                    Text { width:parent.width;horizontalAlignment:Text.AlignHCenter;text:world.filter==="minimized" ? "Minimized apps will wait here for you." : "Open an app from the orb, or look across all your missions.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:13;color:Theme.dim }
                    ActionButton { anchors.horizontalCenter:parent.horizontalCenter;text:"All missions";visible:world.filter!=="all";onClicked:world.filter="all" }
                }
                Text { anchors.bottom:parent.bottom;text:world.dragging ? "Drop onto a mission above." : "Your work stays open when you travel. Esc returns to where you were.";font.family:Theme.ui;font.pixelSize:11;color:Theme.dim }
            }
            Rectangle {
                id:ghost;width:200;height:100;visible:world.dragging;z:100;radius:12;color:Theme.surface;border.width:2;border.color:Theme.accent;opacity:0.92
                Drag.active:world.dragging;Drag.source:world.draggedWindow;Drag.keys:["martin-window"];Drag.hotSpot.x:100;Drag.hotSpot.y:50
                Text { anchors.fill:parent;anchors.margins:16;text:world.draggedWindow ? world.draggedWindow.title : "";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:13;color:Theme.ink }
            }
            Timer {
                interval:200;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                onTriggered: {
                    const rows=[],places=[]
                    for(let i=0;i<cards.count;i++) {const item=cards.itemAtIndex(i);if(item) {const p=item.mapToItem(null,item.width/2,74),m=item.mapToItem(null,42,204);rows.push({address:Missions.address(item.modelData),point:{x:p.x,y:p.y},minimize:{x:m.x,y:m.y},preview:!!item.children[1]})}}
                    for(let i=0;i<missions.count;i++) {const item=missions.itemAtIndex(i);if(item) {const p=item.mapToItem(null,item.width/2,item.height/2);places.push({name:Missions.label(item.modelData),point:{x:p.x,y:p.y}})}}
                    const f=minimizedFilter.mapToItem(null,minimizedFilter.width/2,minimizedFilter.height/2)
                    world.testGeometry={selected:world.selected,rows:rows,missions:places,restore:rows.length ? rows[0].point : {},filter:world.filter,minimized:{x:f.x,y:f.y},open:world.open}
                }
            }
        }
    }
}
