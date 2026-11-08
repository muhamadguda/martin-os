pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id: atlas
    required property var screenModel
    required property var shell
    required property var desktop
    property string mode:""
    property string selectedName:Missions.currentName
    property bool creating:false
    property string error:""
    property string confirm:""
    property string query:""
    property var testGeometry:({})
    property var navigationGeometry:({})
    property alias windowState:state
    readonly property var places:Missions.list.filter(w=>Missions.label(w).toLowerCase().includes(query.toLowerCase()))
    readonly property var selected:places.find(w=>Missions.label(w)===selectedName) || places[0] || null
    function cycle(back) { if(mode!=="windows") {mode="windows";SystemState.watching=false};state.cycle(back) }
    function showApps() { show("apps") }
    function show(page,opts) { mode=page;creating=!!(opts && opts.create);error="";confirm="";query="";selectedName=Missions.currentName;state.open=page==="windows";if(page==="windows")state.filter=opts && opts.filter || "all";SystemState.watching=page==="controls";shell.sound("open") }
    function hide() { mode="";state.open=false;SystemState.watching=false;confirm="";shell.sound("close") }
    function travel(place) { Missions.resume(place);hide() }
    WindowState { id:state;shell:atlas.shell;onOpenChanged:if(!open && atlas.mode==="windows")atlas.hide() }
    Component.onCompleted:shell.registerRealmSheet(atlas)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(atlas)
    LazyLoader {
        active:atlas.mode!==""
        PanelWindow {
            id:window
            screen:atlas.screenModel
            anchors { top:true;bottom:true;left:true;right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-atlas-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive;color:"transparent"
            Rectangle { anchors.fill:parent;color:Theme.bg }
            Canvas {
                anchors.fill:parent
                onWidthChanged:requestPaint();onHeightChanged:requestPaint()
                onPaint: {const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.globalAlpha=.08;for(let x=24;x<width;x+=96)for(let y=24;y<height;y+=96){g.beginPath();g.moveTo(x-3,y);g.lineTo(x+3,y);g.moveTo(x,y-3);g.lineTo(x,y+3);g.stroke()}}
            }
            Item {
                id:page
                anchors.fill:parent;anchors.margins:window.width<800 ? 20 : 40
                focus:atlas.mode==="controls"
                Keys.onEscapePressed: {if(atlas.confirm)atlas.confirm="";else atlas.hide()}
                Column {
                    id:heading;width:parent.width;spacing:12
                    Row {
                        width:parent.width;spacing:20
                        Column {
                            width:parent.width-back.width-20;spacing:5
                            Text { text:"ATLAS / FIELD GUIDE";font.family:Theme.mono;font.pixelSize:Theme.font(10);font.letterSpacing:2;color:Theme.accent }
                            Text { text:atlas.mode==="missions" ? "Choose your destination." : atlas.mode==="windows" ? "What lives in your places." : atlas.mode==="apps" ? "Equip your next journey." : "Your base camp.";font.family:Theme.display;font.pixelSize:Theme.font(window.width<800 ? 26 : 34);color:Theme.ink;wrapMode:Text.WordWrap;width:parent.width }
                        }
                        ActionButton { id:back;text:"Return";onClicked:atlas.hide() }
                    }
                    Flow {
                        width:parent.width;spacing:8
                        Repeater {
                            model:[["missions","Places"],["windows","Windows"],["apps","Apps"],["controls","Base camp"]]
                            ActionButton { required property var modelData;text:modelData[1];primary:atlas.mode===modelData[0];onClicked:atlas.show(modelData[0]) }
                        }
                    }
                    Rectangle { width:parent.width;height:1;color:Theme.a(Theme.line,.2) }
                }
                Loader {
                    id:content
                    anchors { left:parent.left;right:parent.right;top:heading.bottom;topMargin:24;bottom:footer.top;bottomMargin:18 }
                    sourceComponent:atlas.mode==="missions" ? mapPage : atlas.mode==="windows" ? windowsPage : atlas.mode==="apps" ? appsPage : controlsPage
                }
                Flow {
                    id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:20
                    DetailLink {text:"Staging shelf";onClicked:atlas.shell.openShelf()}
                    DetailLink { text:"Clipboard";onClicked:atlas.shell.openDeskTools("clipboard") }
                    DetailLink { text:"Screenshot";onClicked:atlas.shell.openDeskTools("capture") }
                    DetailLink { text:"Change realm";onClicked:atlas.shell.openPicker() }
                    DetailLink { text:"Getting started";onClicked:atlas.shell.openGuide() }
                }
            }
            Component { id:windowsPage;WindowBody { world:atlas.windowState;embedded:true } }
            Component {
                id:controlsPage
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    contentHeight:controls.implicitHeight+power.implicitHeight+40;clip:true;boundsBehavior:Flickable.StopAtBounds
                    Column { width:parent.width;spacing:24
                        ControlsBody { id:controls;width:parent.width }
                        PowerActions { id:power;width:parent.width;shell:atlas.shell;host:atlas }
                    }
                }
            }
            Component { id:appsPage;AppLibrary { shell:atlas.shell;onOpened:atlas.hide() } }
            Component {
                id:mapPage
                Item {
                    id:map
                    focus:true;Component.onCompleted: { if(atlas.creating)Qt.callLater(()=> {if(nameField)nameField.forceActiveFocus()});else forceActiveFocus() }
                    // The spatial map needs room for three rows of destination cards.
                    readonly property bool compact:width<900 || height<560
                    readonly property int index:Math.max(0,atlas.places.indexOf(atlas.selected))
                    function choose(i) {const place=atlas.places[Math.max(0,Math.min(atlas.places.length-1,i))];if(place){atlas.selectedName=Missions.label(place);atlas.creating=false;atlas.confirm=""}}
                    Keys.onPressed:event=> {
                        if(event.key===Qt.Key_Left || event.key===Qt.Key_Up) {choose(index-1);event.accepted=true}
                        else if(event.key===Qt.Key_Right || event.key===Qt.Key_Down) {choose(index+1);event.accepted=true}
                        else if(event.key===Qt.Key_Return && !atlas.creating) {atlas.travel(atlas.selected);event.accepted=true}
                    }
                    Rectangle {
                        id:territory
                        width:map.compact ? map.width*.44 : map.width-360;height:parent.height
                        radius:16;color:Theme.a(Theme.surface,.5);border.width:1;border.color:Theme.a(Theme.line,.18)
                        Column {
                            anchors.fill:parent;anchors.margins:16;spacing:14
                            Text { text:atlas.places.length+" DESTINATIONS";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
                            Rectangle {
                                width:parent.width;height:40;radius:8;color:Theme.view;border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                                TextInput { id:search;anchors.fill:parent;anchors.margins:11;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);clip:true;onTextEdited:atlas.query=text;Accessible.name:"Find a mission" }
                                Text { x:11;anchors.verticalCenter:parent.verticalCenter;text:"Find a place…";visible:!search.text;color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13) }
                            }
                            ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                                id:routes;visible:map.compact;width:parent.width;height:Math.max(40,territory.height-y-newPlace.height-44);clip:true;spacing:10;model:atlas.places
                                currentIndex:map.index;onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                                delegate:Rectangle {
                                    id:destination;required property var modelData;required property int index
                                    width:routes.width;height:map.compact ? 94 : 100;radius:10
                                    readonly property bool chosen:Missions.label(modelData)===atlas.selectedName
                                    color:chosen ? Theme.a(Theme.accent,.12) : Theme.surface;border.width:1;border.color:chosen ? Theme.accent : Theme.a(Theme.line,.12)
                                    Rectangle { x:0;y:14;width:2;height:parent.height-28;color:Theme.accent;visible:destination.chosen }
                                    Column { x:16;y:12;width:parent.width-32;spacing:6
                                        Text { text:String(destination.index+1).padStart(2,"0")+" / "+(Missions.label(destination.modelData)===Missions.currentName ? "HERE NOW" : "DESTINATION");font.family:Theme.mono;font.pixelSize:Theme.font(9);color:Theme.accent }
                                        Text { width:parent.width;text:Missions.label(destination.modelData);font.family:Theme.display;font.pixelSize:Theme.font(map.compact ? 19 : 24);color:Theme.ink;elide:Text.ElideRight }
                                        Text { width:parent.width;text:Missions.windowsOf(destination.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim;elide:Text.ElideRight }
                                    }
                                    MouseArea { anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked: {atlas.creating=false;atlas.selectedName=Missions.label(destination.modelData);atlas.error="";atlas.confirm=""}
                                    onDoubleClicked:atlas.travel(destination.modelData) }
                                    Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:atlas.selectedName=Missions.label(modelData)
                                }
                                Text { anchors.centerIn:parent;visible:!routes.count;text:"No places match.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim }
                            }
                            Item {
                                id:chart;visible:!map.compact;width:parent.width;height:Math.max(80,territory.height-y-newPlace.height-44)
                                readonly property int page:Math.floor(map.index/6)
                                readonly property real navigationSpace:Math.max(previousMap.height,nextMap.height)+16
                                Canvas {
                                    id:paths;anchors.fill:parent
                                    onWidthChanged:requestPaint();onHeightChanged:requestPaint()
                                    Connections { target:chart;function onPageChanged(){paths.requestPaint()} }
                                    onPaint: {const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.globalAlpha=.17;g.setLineDash([3,7]);for(let i=1;i<nodes.count;i++){const a=nodes.itemAt(i-1),b=nodes.itemAt(i);if(a && b){g.beginPath();g.moveTo(a.x+a.width/2,a.y+a.height/2);g.lineTo(b.x+b.width/2,b.y+b.height/2);g.stroke()}}}
                                }
                                Repeater {
                                    id:nodes;model:atlas.places.slice(chart.page*6,chart.page*6+6)
                                    delegate:Rectangle {
                                        id:node;required property var modelData;required property int index
                                        readonly property string name:Missions.label(modelData)
                                        readonly property bool chosen:atlas.selectedName===name && !atlas.creating
                                        width:Math.min(240,chart.width*.43);height:106;radius:12
                                        readonly property var stored:atlas.desktop.positions[name]
                                        x:Math.max(0,Math.min(chart.width-width,(stored ? stored.x : [0.02,.55,.05,.58,.02,.55][index])*chart.width))
                                        y:Math.max(0,Math.min(chart.height-height-chart.navigationSpace,stored ? stored.y*(chart.height-50) : Math.floor(index/2)*(chart.height-height-chart.navigationSpace)/2))
                                        color:chosen ? Theme.a(Theme.accent,.14) : Theme.surface;border.width:chosen ? 2 : 1;border.color:chosen ? Theme.accent : Theme.a(Theme.line,.2)
                                        onXChanged:paths.requestPaint();onYChanged:paths.requestPaint()
                                        Column { x:14;y:14;width:parent.width-28;spacing:8
                                            Text { text:String(chart.page*6+node.index+1).padStart(2,"0")+" / "+(node.name===Missions.currentName ? "HERE NOW" : "DESTINATION");font.family:Theme.mono;font.pixelSize:Theme.font(9);color:Theme.accent }
                                            Text { width:parent.width;text:node.name;elide:Text.ElideRight;font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink }
                                            Text { text:Missions.windowsOf(node.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim }
                                        }
                                        MouseArea {
                                            id:move;anchors.fill:parent;hoverEnabled:true;cursorShape:pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                                            drag.target:node;drag.minimumX:0;drag.maximumX:chart.width-node.width;drag.minimumY:0;drag.maximumY:Math.max(0,chart.height-node.height-chart.navigationSpace)
                                            property real sx:0;property real sy:0
                                            onPressed: {sx=node.x;sy=node.y}
                                            onReleased: {if(Math.abs(node.x-sx)+Math.abs(node.y-sy)>5)atlas.desktop.place(node.name,node.x/chart.width,node.y/(chart.height-50));else {atlas.selectedName=node.name;atlas.creating=false;atlas.confirm="";atlas.error=""}}
                                            onDoubleClicked:atlas.travel(node.modelData)
                                        }
                                        Accessible.role:Accessible.Button;Accessible.name:node.name;Accessible.onPressAction: {atlas.selectedName=node.name;atlas.creating=false}
                                    }
                                }
                                Row { anchors.bottom:parent.bottom;anchors.horizontalCenter:parent.horizontalCenter;spacing:12
                                    ActionButton { id:previousMap;text:"Previous";enabled:chart.page>0;onClicked:map.choose((chart.page-1)*6) }
                                    Text { anchors.verticalCenter:parent.verticalCenter;text:"MAP "+(chart.page+1)+" / "+Math.max(1,Math.ceil(atlas.places.length/6));font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim }
                                    ActionButton { id:nextMap;text:"Next";enabled:(chart.page+1)*6<atlas.places.length;onClicked:map.choose((chart.page+1)*6) }
                                }
                            }
                            ActionButton { id:newPlace;text:"+ Create a place";primary:atlas.creating;onClicked: {atlas.creating=true;atlas.error="";nameField.forceActiveFocus()} }
                        }
                    }
                    Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        id:inspection
                        x:territory.width+24;width:parent.width-x;height:parent.height-44;contentHeight:details.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                        Column {
                            id:details;width:parent.width;spacing:map.height<520 ? 12 : 18
                            Text { text:atlas.creating ? "A new destination." : atlas.selected ? Missions.label(atlas.selected) : "Your map awaits.";width:parent.width;wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink }
                            Text { visible:map.height>=500;text:atlas.creating ? "Name the place and the intention behind it." : "Set a direction. Your windows stay with their mission.";width:parent.width;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft }
                            Text { text:"PLACE NAME";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
                            Rectangle {
                                width:parent.width;height:46;radius:8;color:Theme.view;border.width:1;border.color:nameField.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                                TextInput {
                                    id:nameField;anchors.fill:parent;anchors.margins:12;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(15)
                                    text:atlas.creating ? "" : atlas.selected ? Missions.label(atlas.selected) : ""
                                    enabled:atlas.creating || !!atlas.selected && atlas.selected.id!==1
                                    Accessible.name:"Mission name";Keys.onReturnPressed:savePlace.clicked()
                                }
                            }
                            Text { text:"INTENTION";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
                            Rectangle {
                                width:parent.width;height:map.height<520 ? 72 : 100;radius:8;color:Theme.view;border.width:1;border.color:goalField.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                                TextEdit { id:goalField;anchors.fill:parent;anchors.margins:12;wrapMode:TextEdit.Wrap;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);text:atlas.creating ? "" : Missions.goalOf(atlas.selected);Accessible.name:"Mission intention" }
                            }
                            Text { width:parent.width;text:atlas.error;visible:!!text;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.neg;Accessible.role:Accessible.AlertMessage }
                            Flow {
                                width:parent.width;spacing:8
                                ActionButton {
                                    id:savePlace;text:atlas.creating ? "Create place" : "Save direction";primary:true
                                    onClicked: {
                                        if(!Missions.validName(nameField.text.trim())) {atlas.error="Give the place a name with words. Avoid commas and semicolons.";nameField.forceActiveFocus();return}
                                        const name=nameField.text.trim()
                                        if(atlas.creating) {if(Missions.list.some(w=>Missions.label(w)===name)) {atlas.error="That place already exists. Choose another name.";return};Missions.begin(name,goalField.text.trim());atlas.hide()}
                                        else {if(!Missions.update(atlas.selected,name,goalField.text.trim())) {atlas.error="That name belongs to another place.";return};atlas.selectedName=name;atlas.error="";atlas.shell.sound("press")}
                                    }
                                }
                                ActionButton { visible:!atlas.creating && !!atlas.selected;text:atlas.selectedName===Missions.currentName ? "Return here" : "Travel here";onClicked:atlas.travel(atlas.selected) }
                            }
                            Text { visible:!atlas.creating;text:"WHAT LIVES HERE";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
                            Repeater {
                                model:atlas.creating ? [] : Missions.windowsOf(atlas.selected)
                                DetailLink { required property var modelData;width:parent.width;text:modelData.title || "Untitled app";elide:Text.ElideRight;onClicked: {atlas.windowState.enter(modelData);atlas.hide()} }
                            }


                        }
                    }
                    DetailLink {id:closePlace;x:inspection.x;anchors.bottom:parent.bottom;visible:!atlas.creating && !!atlas.selected && atlas.selected.id!==1;text:"Close this place";baseColor:Theme.neg;onClicked:atlas.confirm="close"}
                    Rectangle {
                        anchors.fill:parent;visible:atlas.confirm==="close";z:20;color:Theme.a(Theme.bg,.82)
                        MouseArea { anchors.fill:parent;onClicked:atlas.confirm="" }
                    }
                    Rectangle {
                        id:closeDialog;visible:atlas.confirm==="close";z:21;anchors.centerIn:parent
                        width:Math.min(440,map.width-32);height:closing.implicitHeight+48;radius:16;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.accent,.4)
                        onVisibleChanged:if(visible)keepPlace.forceActiveFocus()
                        MouseArea { anchors.fill:parent }
                        Column { id:closing;x:24;y:24;width:parent.width-48;spacing:18
                            Text { width:parent.width;text:"Close "+atlas.selectedName+"?";wrapMode:Text.WordWrap;color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(26) }
                            Text { width:parent.width;text:"Its open windows will move Home and stay open. This place will be removed from your map.";wrapMode:Text.WordWrap;color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(14) }
                            Flow { width:parent.width;spacing:8
                                ActionButton { id:keepPlace;text:"Keep place";onClicked:atlas.confirm="" }
                                ActionButton { id:closeConfirm;text:"Close place";onClicked: {Missions.end(atlas.selected);atlas.confirm="";atlas.selectedName=Missions.currentName} }
                            }
                        }
                    }
                    Timer {
                        interval:150;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                        onTriggered: {
                            const point=item=> {const p=item.mapToItem(null,item.width/2,item.height/2);return {x:p.x,y:p.y}}
                            const box=item=>{const p=item.mapToItem(null,0,0);return {x:p.x,y:p.y,width:item.width,height:item.height}}
                            const cards=[]
                            for(let i=0;i<(map.compact ? routes.count : nodes.count);i++){
                                const card=map.compact ? routes.itemAtIndex(i) : nodes.itemAt(i)
                                if(card)cards.push(Object.assign(box(card),{name:Missions.label(card.modelData)}))
                            }
                            atlas.navigationGeometry={compact:map.compact,count:atlas.places.length,viewport:box(map.compact ? routes : chart),cards:cards,navigationControls:[box(previousMap),box(nextMap)],selected:atlas.selectedName,page:chart.page,pages:Math.max(1,Math.ceil(atlas.places.length/6)),next:point(nextMap),previous:point(previousMap),names:atlas.places.slice(chart.page*6,chart.page*6+6).map(w=>Missions.label(w))}
                            atlas.testGeometry={name:point(nameField),goal:point(goalField),create:point(savePlace),close:point(closePlace),closeConfirm:point(closeConfirm),error:atlas.error,creating:atlas.creating,mode:atlas.mode,selectedName:atlas.selectedName,confirm:atlas.confirm,places:atlas.places.length}
                        }
                    }
                }
            }
        }
    }
}
