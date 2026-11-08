pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:halo
    required property var screenModel
    required property var shell
    property string mode:""
    property string selectedName:Missions.currentName
    property bool creating:false
    property string error:""
    property string confirm:""
    property string query:""
    property var testGeometry:({})
    property alias windowState:state
    readonly property var places:Missions.list.filter(w=>Missions.label(w).toLowerCase().includes(query.toLowerCase()))
    readonly property var selected:places.find(w=>Missions.label(w)===selectedName) || places[0] || null
    function showApps() {show("apps")}
    function show(page,opts) {mode=page;creating=!!(opts && opts.create);selectedName=Missions.currentName;error="";confirm="";query="";state.open=page==="windows";if(state.open)state.filter=opts && opts.filter || "all";SystemState.watching=page==="controls";shell.sound("open")}
    function hide() {mode="";state.open=false;SystemState.watching=false;confirm="";shell.sound("close")}
    function cycle(back) {mode="windows";SystemState.watching=false;state.cycle(back)}
    function travel(place) {Missions.resume(place);hide()}
    WindowState {id:state;shell:halo.shell;onOpenChanged:if(!open && halo.mode==="windows")halo.hide()}
    Component.onCompleted:shell.registerRealmSheet(halo)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(halo)
    LazyLoader {
        active:halo.mode!==""
        PanelWindow {
            id:window
            screen:halo.screenModel
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore;color:"transparent"
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-halo-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.6)}
            Glass {x:24;y:24;width:parent.width-48;height:parent.height-48;radius:32;sx:x;sy:y;screenW:window.width;screenH:window.height;tint:Theme.dark ? .82 : .90}
            Item {
                id:page;anchors.fill:parent;anchors.margins:window.width<900 ? 44 : 56
                focus:halo.mode==="controls"
                Keys.onEscapePressed: {if(halo.confirm)halo.confirm="";else halo.hide()}
                Row {
                    id:heading;width:parent.width;spacing:24
                    Column {width:parent.width-back.width-24;spacing:12
                        Text {text:"H A L O";color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:4}
                        Text {text:halo.mode==="missions" ? "A space for every intention." : halo.mode==="windows" ? "Everything you left open." : halo.mode==="apps" ? "The right tool, one touch away." : "Your world, in balance.";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(window.width<900 ? 30 : 42);font.weight:Font.Light;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    ActionButton {id:back;text:"Return";onClicked:halo.hide()}
                }
                Flow {
                    id:tabs;y:heading.height+20;width:parent.width;spacing:8
                    Repeater {model:[["missions","Missions"],["windows","Windows"],["apps","Applications"],["controls","Controls"]]
                        ActionButton {required property var modelData;text:modelData[1];primary:halo.mode===modelData[0];onClicked:halo.show(modelData[0])}
                    }
                }
                Loader {id:content;anchors {left:parent.left;right:parent.right;top:tabs.bottom;topMargin:28;bottom:footer.top;bottomMargin:24} sourceComponent:halo.mode==="missions" ? missionsPage : halo.mode==="windows" ? windowsPage : halo.mode==="apps" ? appsPage : controlsPage}
                Flow {id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:24
                    DetailLink {text:"Staging shelf";onClicked:halo.shell.openShelf()}
                    DetailLink {text:"Clipboard";onClicked:halo.shell.openDeskTools("clipboard")}
                    DetailLink {text:"Screenshot";onClicked:halo.shell.openDeskTools("capture")}
                    DetailLink {text:"Another realm";onClicked:halo.shell.openPicker()}
                    DetailLink {text:"Getting started";onClicked:halo.shell.openGuide()}
                }
            }
            Component {id:windowsPage;WindowBody {world:halo.windowState;embedded:true}}
            Component {id:appsPage;AppLibrary {shell:halo.shell;onOpened:halo.hide()}}
            Component {id:controlsPage;Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}contentHeight:controls.implicitHeight+power.implicitHeight+36;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {width:Math.min(1000,parent.width);anchors.horizontalCenter:parent.horizontalCenter;spacing:24
                    ControlsBody {id:controls;width:parent.width}
                    PowerActions {id:power;width:parent.width;shell:halo.shell;host:halo}
                }
            }}
            Component {
                id:missionsPage
                Item {
                    id:missions
                    readonly property int selectedIndex:Math.max(0,halo.places.indexOf(halo.selected))
                    function choose(i) {const p=halo.places[Math.max(0,Math.min(halo.places.length-1,i))];if(p){halo.selectedName=Missions.label(p);halo.creating=false;halo.error="";halo.confirm=""}}
                    focus:true;Component.onCompleted:forceActiveFocus()
                    Keys.onLeftPressed:choose(selectedIndex-1)
                    Keys.onRightPressed:choose(selectedIndex+1)
                    Keys.onUpPressed:choose(selectedIndex-Math.max(1,Math.floor(grid.width/210)))
                    Keys.onDownPressed:choose(selectedIndex+Math.max(1,Math.floor(grid.width/210)))
                    Keys.onReturnPressed:if(!halo.creating)halo.travel(halo.selected)
                    Column {
                        id:spaces;width:missions.width<1000 ? missions.width*.45 : missions.width-440;height:parent.height;spacing:18
                        Row {width:parent.width;spacing:12
                            Text {width:parent.width-add.width-12;anchors.verticalCenter:parent.verticalCenter;text:"YOUR SPACES / "+halo.places.length;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:1;color:Theme.dim}
                            ActionButton {id:add;text:"+ New mission";primary:halo.creating;onClicked: {halo.creating=true;halo.error=""}}
                        }
                        Rectangle {width:parent.width;height:42;radius:14;color:Theme.a(Theme.view,.7);border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.14)
                            TextInput {id:search;anchors.fill:parent;anchors.margins:12;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);onTextEdited:halo.query=text;Accessible.name:"Find a mission"}
                            Text {x:12;anchors.verticalCenter:parent.verticalCenter;visible:!search.text;text:"Find a mission…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                        GridView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            id:grid;width:parent.width;height:Math.max(40,spaces.height-y);clip:true;model:halo.places;currentIndex:missions.selectedIndex
                            cellWidth:width/Math.max(1,Math.floor(width/210));cellHeight:160
                            onCurrentIndexChanged:positionViewAtIndex(currentIndex,GridView.Contain)
                            delegate:Rectangle {
                                id:mission;required property var modelData;required property int index
                                readonly property bool chosen:Missions.label(modelData)===halo.selectedName && !halo.creating
                                width:grid.cellWidth-12;height:148;radius:20;color:chosen ? Theme.a(Theme.accent,.13) : Theme.a(Theme.surface,.7);border.width:1;border.color:chosen ? Theme.accent : Theme.a(Theme.line,.12)
                                Column {x:18;y:18;width:parent.width-36;spacing:12
                                    Row {width:parent.width;spacing:8
                                        Rectangle {width:6;height:6;radius:3;anchors.verticalCenter:parent.verticalCenter;color:Missions.label(mission.modelData)===Missions.currentName ? Theme.accent : Theme.dim}
                                        Text {text:Missions.label(mission.modelData)===Missions.currentName ? "HERE NOW" : "READY WHEN YOU ARE";font.family:Theme.ui;font.pixelSize:Theme.font(8);font.letterSpacing:1;color:Theme.dim}
                                    }
                                    Text {width:parent.width;text:Missions.label(mission.modelData);font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink;elide:Text.ElideRight}
                                    Text {width:parent.width;text:Missions.goalOf(mission.modelData) || "An open intention.";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.soft;elide:Text.ElideRight}
                                    Text {text:Missions.windowsOf(mission.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.dim}
                                }
                                MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:missions.choose(mission.index);onDoubleClicked:halo.travel(mission.modelData)}
                                Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:missions.choose(index)
                            }
                            Text {anchors.centerIn:parent;visible:!grid.count;text:"No missions match.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                    }
                    MissionEditor {x:spaces.width+28;width:parent.width-x;height:parent.height;host:halo}
                }
            }
        }
    }
}
