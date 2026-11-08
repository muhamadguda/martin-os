pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:solace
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
    WindowState {id:state;shell:solace.shell;onOpenChanged:if(!open && solace.mode==="windows")solace.hide()}
    Component.onCompleted:shell.registerRealmSheet(solace)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(solace)
    LazyLoader {
        active:solace.mode!==""
        PanelWindow {
            id:window
            screen:solace.screenModel
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore;color:"transparent"
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-solace-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            Rectangle {anchors.fill:parent;color:Theme.bg}
            Rectangle {
                anchors.fill:parent;anchors.margins:20;color:Theme.surface;radius:3;border.width:1;border.color:Theme.a(Theme.line,.18)
                Rectangle {x:6;y:6;width:parent.width-12;height:parent.height-12;color:"transparent";border.width:1;border.color:Theme.a(Theme.line,.08)}
            }
            Item {
                id:page;anchors.fill:parent;anchors.margins:window.width<900 ? 24 : 48
                focus:solace.mode==="controls"
                Keys.onEscapePressed: {if(solace.confirm)solace.confirm="";else solace.hide()}
                Row {
                    id:heading;width:parent.width;spacing:24
                    Column {width:parent.width-back.width-24;spacing:12
                        Text {text:"S O L A C E / C O N T E N T S";color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:4}
                        Text {text:solace.mode==="missions" ? "Every intention, a chapter." : solace.mode==="windows" ? "The pages left open." : solace.mode==="apps" ? "Tools for the next page." : "A little care for your desk.";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(window.width<900 ? 30 : 42);font.weight:Font.Light;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    ActionButton {id:back;text:"Return";onClicked:solace.hide()}
                }
                Row {
                    id:tabs;y:heading.height+20;spacing:28
                    Repeater {model:[["missions","Chapters"],["windows","Windows"],["apps","Applications"],["controls","The desk"]]
                        Column {required property var modelData;spacing:9
                            DetailLink {text:parent.modelData[1];baseColor:solace.mode===parent.modelData[0] ? Theme.accent : Theme.dim;font.pixelSize:Theme.font(14);onClicked:solace.show(parent.modelData[0])}
                            Rectangle {width:parent.width;height:1;color:solace.mode===parent.modelData[0] ? Theme.accent : "transparent"}
                        }
                    }
                }
                Loader {id:content;anchors {left:parent.left;right:parent.right;top:tabs.bottom;topMargin:28;bottom:footer.top;bottomMargin:24} sourceComponent:solace.mode==="missions" ? missionsPage : solace.mode==="windows" ? windowsPage : solace.mode==="apps" ? appsPage : controlsPage}
                Flow {id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:24
                    DetailLink {text:"Staging shelf";onClicked:solace.shell.openShelf()}
                    DetailLink {text:"Clipboard";onClicked:solace.shell.openDeskTools("clipboard")}
                    DetailLink {text:"Screenshot";onClicked:solace.shell.openDeskTools("capture")}
                    DetailLink {text:"Another realm";onClicked:solace.shell.openPicker()}
                    DetailLink {text:"Getting started";onClicked:solace.shell.openGuide()}
                }
            }
            Component {id:windowsPage;WindowBody {world:solace.windowState;embedded:true}}
            Component {id:appsPage;AppLibrary {shell:solace.shell;onOpened:solace.hide()}}
            Component {id:controlsPage;Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}contentHeight:controls.implicitHeight+power.implicitHeight+36;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {width:Math.min(1000,parent.width);anchors.horizontalCenter:parent.horizontalCenter;spacing:24
                    ControlsBody {id:controls;width:parent.width}
                    PowerActions {id:power;width:parent.width;shell:solace.shell;host:solace}
                }
            }}
            Component {
                id:missionsPage
                Item {
                    id:missions
                    readonly property int selectedIndex:Math.max(0,solace.places.indexOf(solace.selected))
                    function choose(i) {const p=solace.places[Math.max(0,Math.min(solace.places.length-1,i))];if(p){solace.selectedName=Missions.label(p);solace.creating=false;solace.error="";solace.confirm=""}}
                    focus:true;Component.onCompleted:forceActiveFocus()
                    Keys.onUpPressed:choose(selectedIndex-1)
                    Keys.onDownPressed:choose(selectedIndex+1)
                    Keys.onReturnPressed:if(!solace.creating)solace.travel(solace.selected)
                    Column {
                        id:rail;width:Math.min(480,missions.width*.4);height:parent.height;spacing:16
                        Text {text:"TABLE OF CONTENTS";font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:1.5;color:Theme.dim}
                        Rectangle {width:parent.width;height:40;radius:8;color:Theme.a(Theme.surface,.7);border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.14)
                            TextInput {id:search;anchors.fill:parent;anchors.margins:10;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;clip:true;onTextEdited:solace.query=text;Accessible.name:"Find a mission"}
                            Text {x:10;anchors.verticalCenter:parent.verticalCenter;visible:!search.text;text:"Find a chapter…";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                        }
                        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            id:list;width:parent.width;height:Math.max(40,rail.height-y-begin.height-24);clip:true;spacing:8;model:solace.places;currentIndex:missions.selectedIndex
                            onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                            delegate:Rectangle {
                                id:mission;required property var modelData;required property int index
                                readonly property bool chosen:Missions.label(modelData)===solace.selectedName && !solace.creating
                                width:list.width;height:120;radius:0;color:chosen ? Theme.a(Theme.accent,.06) : "transparent"
                                Rectangle {x:0;y:18;width:2;height:parent.height-36;radius:1;color:Theme.accent;visible:mission.chosen}
                                Text {x:18;y:18;text:String(mission.index+1).padStart(2,"0")+".";font.family:Theme.display;font.pixelSize:Theme.font(20);color:Theme.dim}
                                Column {x:60;y:14;width:parent.width-78;spacing:10
                                    Text {width:parent.width;text:Missions.label(mission.modelData);font.family:Theme.display;font.pixelSize:Theme.font(27);color:mission.chosen ? Theme.ink : Theme.soft;elide:Text.ElideRight}
                                    Text {width:parent.width;text:Missions.goalOf(mission.modelData) || (Missions.label(mission.modelData)===Missions.currentName ? "You are here." : "Room to begin.");font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;elide:Text.ElideRight}
                                    Text {text:Missions.windowsOf(mission.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.dim}
                                }
                                MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:missions.choose(mission.index);onDoubleClicked:solace.travel(mission.modelData)}
                                Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:missions.choose(index)
                            }
                            Text {anchors.centerIn:parent;visible:!list.count;text:"No chapters match.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                        ActionButton {id:begin;text:"+ Begin a chapter";primary:solace.creating;onClicked: {solace.creating=true;solace.error=""}}
                    }
                    Rectangle {x:rail.width+24;width:1;height:parent.height;color:Theme.a(Theme.line,.14)}
                    Rectangle {x:rail.width+21;width:1;height:parent.height;color:Theme.a(Theme.line,.05)}
                    MissionEditor {x:rail.width+48;width:Math.min(720,parent.width-x);height:parent.height;host:solace;noun:"chapter"}
                }
            }
        }
    }
}
