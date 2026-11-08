pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:monolith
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
    WindowState {id:state;shell:monolith.shell;onOpenChanged:if(!open && monolith.mode==="windows")monolith.hide()}
    Component.onCompleted:shell.registerRealmSheet(monolith)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(monolith)
    LazyLoader {
        active:monolith.mode!==""
        PanelWindow {
            id:window
            screen:monolith.screenModel
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore;color:"transparent"
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-monolith-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            Rectangle {anchors.fill:parent;color:Theme.bg}
            Rectangle {width:8;height:parent.height;color:Theme.accent}
            Item {
                id:page;anchors.fill:parent;anchors.margins:window.width<900 ? 24 : 48
                focus:monolith.mode==="controls"
                Keys.onEscapePressed: {if(monolith.confirm)monolith.confirm="";else monolith.hide()}
                Row {
                    id:heading;width:parent.width;spacing:24
                    Column {width:parent.width-back.width-24;spacing:12
                        Text {text:"MONOLITH / INDEX";color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:4}
                        Text {text:monolith.mode==="missions" ? "The work, in order." : monolith.mode==="windows" ? "Open windows." : monolith.mode==="apps" ? "Applications." : "System state.";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(window.width<900 ? 30 : 42);font.weight:Font.Medium;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    ActionButton {id:back;text:"Return";onClicked:monolith.hide()}
                }
                Row {
                    id:tabs;y:heading.height+20;spacing:28
                    Repeater {model:[["missions","Missions"],["windows","Windows"],["apps","Applications"],["controls","System"]]
                        Column {required property var modelData;spacing:9
                            DetailLink {text:parent.modelData[1];baseColor:monolith.mode===parent.modelData[0] ? Theme.accent : Theme.dim;font.pixelSize:Theme.font(14);onClicked:monolith.show(parent.modelData[0])}
                            Rectangle {width:parent.width;height:1;color:monolith.mode===parent.modelData[0] ? Theme.accent : "transparent"}
                        }
                    }
                }
                Loader {id:content;anchors {left:parent.left;right:parent.right;top:tabs.bottom;topMargin:28;bottom:footer.top;bottomMargin:24} sourceComponent:monolith.mode==="missions" ? missionsPage : monolith.mode==="windows" ? windowsPage : monolith.mode==="apps" ? appsPage : controlsPage}
                Flow {id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:24
                    DetailLink {text:"Staging shelf";onClicked:monolith.shell.openShelf()}
                    DetailLink {text:"Clipboard";onClicked:monolith.shell.openDeskTools("clipboard")}
                    DetailLink {text:"Screenshot";onClicked:monolith.shell.openDeskTools("capture")}
                    DetailLink {text:"Another realm";onClicked:monolith.shell.openPicker()}
                    DetailLink {text:"Getting started";onClicked:monolith.shell.openGuide()}
                }
            }
            Component {id:windowsPage;WindowBody {world:monolith.windowState;embedded:true}}
            Component {id:appsPage;AppLibrary {shell:monolith.shell;onOpened:monolith.hide()}}
            Component {id:controlsPage;Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}contentHeight:controls.implicitHeight+power.implicitHeight+36;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {width:Math.min(1000,parent.width);anchors.horizontalCenter:parent.horizontalCenter;spacing:24
                    ControlsBody {id:controls;width:parent.width}
                    PowerActions {id:power;width:parent.width;shell:monolith.shell;host:monolith}
                }
            }}
            Component {
                id:missionsPage
                Item {
                    id:missions
                    readonly property int selectedIndex:Math.max(0,monolith.places.indexOf(monolith.selected))
                    function choose(i) {const p=monolith.places[Math.max(0,Math.min(monolith.places.length-1,i))];if(p){monolith.selectedName=Missions.label(p);monolith.creating=false;monolith.error="";monolith.confirm=""}}
                    focus:true;Component.onCompleted:forceActiveFocus()
                    Keys.onUpPressed:choose(selectedIndex-1)
                    Keys.onDownPressed:choose(selectedIndex+1)
                    Keys.onReturnPressed:if(!monolith.creating)monolith.travel(monolith.selected)
                    Column {
                        id:ledger;width:Math.min(640,missions.width*.5);height:parent.height;spacing:16
                        Row {width:parent.width;spacing:12
                            Text {width:parent.width-add.width-12;anchors.verticalCenter:parent.verticalCenter;text:"INDEX / "+String(monolith.places.length).padStart(2,"0");font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.dim}
                            ActionButton {id:add;text:"+ New mission";primary:monolith.creating;onClicked: {monolith.creating=true;monolith.error=""}}
                        }
                        Rectangle {width:parent.width;height:40;color:Theme.view;border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                            TextInput {id:search;anchors.fill:parent;anchors.margins:10;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);onTextEdited:monolith.query=text;Accessible.name:"Find a mission"}
                            Text {x:10;anchors.verticalCenter:parent.verticalCenter;visible:!search.text;text:"Find in the index…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            id:list;width:parent.width;height:Math.max(40,ledger.height-y);clip:true;spacing:0;model:monolith.places;currentIndex:missions.selectedIndex
                            onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                            delegate:Rectangle {
                                id:mission;required property var modelData;required property int index
                                readonly property bool chosen:Missions.label(modelData)===monolith.selectedName && !monolith.creating
                                width:list.width;height:124;color:chosen ? Theme.ink : "transparent"
                                Rectangle {anchors.bottom:parent.bottom;width:parent.width;height:1;color:Theme.a(Theme.line,.2)}
                                Rectangle {width:4;height:parent.height;color:Theme.accent;visible:Missions.label(mission.modelData)===Missions.currentName}
                                Text {x:14;y:16;text:String(mission.index+1).padStart(2,"0");font.family:Theme.mono;font.pixelSize:Theme.font(13);color:mission.chosen ? Theme.bg : Theme.dim}
                                Column {x:60;y:14;width:parent.width-80;spacing:9
                                    Text {width:parent.width;text:Missions.label(mission.modelData);font.family:Theme.display;font.pixelSize:Theme.font(28);color:mission.chosen ? Theme.bg : Theme.ink;elide:Text.ElideRight}
                                    Text {width:parent.width;text:Missions.goalOf(mission.modelData) || "An open intention.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:mission.chosen ? Theme.bg : Theme.soft;elide:Text.ElideRight}
                                    Text {text:String(Missions.windowsOf(mission.modelData).length).padStart(2,"0")+" WINDOWS / "+(Missions.label(mission.modelData)===Missions.currentName ? "CURRENT" : "AVAILABLE");font.family:Theme.mono;font.pixelSize:Theme.font(9);color:mission.chosen ? Theme.bg : Theme.dim}
                                }
                                MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:missions.choose(mission.index);onDoubleClicked:monolith.travel(mission.modelData)}
                                Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:missions.choose(index)
                            }
                            Text {anchors.centerIn:parent;visible:!list.count;text:"No entries match.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                    }
                    Rectangle {x:ledger.width+24;width:1;height:parent.height;color:Theme.a(Theme.line,.2)}
                    MissionEditor {x:ledger.width+48;width:parent.width-x;height:parent.height;host:monolith}
                }
            }
        }
    }
}
