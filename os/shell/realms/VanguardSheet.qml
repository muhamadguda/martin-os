pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:vanguard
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
    WindowState {id:state;shell:vanguard.shell;onOpenChanged:if(!open && vanguard.mode==="windows")vanguard.hide()}
    Component.onCompleted:shell.registerRealmSheet(vanguard)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(vanguard)
    LazyLoader {
        active:vanguard.mode!==""
        PanelWindow {
            id:window
            screen:vanguard.screenModel
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore;color:"transparent"
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-vanguard-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            Rectangle {anchors.fill:parent;color:Theme.bg}
            Canvas {
                anchors.fill:parent
                onWidthChanged:requestPaint();onHeightChanged:requestPaint()
                onPaint: {const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.globalAlpha=.04;g.lineWidth=1;for(let y=0;y<height;y+=4){g.beginPath();g.moveTo(0,y);g.lineTo(width,y);g.stroke()}}
            }
            Item {
                id:page;anchors.fill:parent;anchors.margins:window.width<900 ? 24 : 48
                focus:vanguard.mode==="controls"
                Keys.onEscapePressed: {if(vanguard.confirm)vanguard.confirm="";else vanguard.hide()}
                Row {
                    id:heading;width:parent.width;spacing:24
                    Column {width:parent.width-back.width-24;spacing:12
                        Text {text:"VANGUARD / OPERATIONS";color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:4}
                        Text {text:vanguard.mode==="missions" ? "MISSION CONTROL" : vanguard.mode==="windows" ? "ACTIVE WINDOWS" : vanguard.mode==="apps" ? "APPLICATION INVENTORY" : "SYSTEM TELEMETRY";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(window.width<900 ? 24 : 32);font.weight:Font.Medium;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    ActionButton {id:back;text:"Return";onClicked:vanguard.hide()}
                }
                Row {
                    id:tabs;y:heading.height+20;spacing:28
                    Repeater {model:[["missions","Missions"],["windows","Windows"],["apps","Applications"],["controls","Systems"]]
                        Column {required property var modelData;spacing:9
                            DetailLink {text:parent.modelData[1];baseColor:vanguard.mode===parent.modelData[0] ? Theme.accent : Theme.dim;font.pixelSize:Theme.font(14);onClicked:vanguard.show(parent.modelData[0])}
                            Rectangle {width:parent.width;height:1;color:vanguard.mode===parent.modelData[0] ? Theme.accent : "transparent"}
                        }
                    }
                }
                Loader {id:content;anchors {left:parent.left;right:parent.right;top:tabs.bottom;topMargin:28;bottom:footer.top;bottomMargin:24} sourceComponent:vanguard.mode==="missions" ? missionsPage : vanguard.mode==="windows" ? windowsPage : vanguard.mode==="apps" ? appsPage : controlsPage}
                Flow {id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:24
                    DetailLink {text:"Staging shelf";onClicked:vanguard.shell.openShelf()}
                    DetailLink {text:"Clipboard";onClicked:vanguard.shell.openDeskTools("clipboard")}
                    DetailLink {text:"Screenshot";onClicked:vanguard.shell.openDeskTools("capture")}
                    DetailLink {text:"Another realm";onClicked:vanguard.shell.openPicker()}
                    DetailLink {text:"Getting started";onClicked:vanguard.shell.openGuide()}
                }
            }
            Component {id:windowsPage;WindowBody {world:vanguard.windowState;embedded:true}}
            Component {id:appsPage;AppLibrary {shell:vanguard.shell;onOpened:vanguard.hide()}}
            Component {id:controlsPage;Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}contentHeight:controls.implicitHeight+power.implicitHeight+36;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {width:Math.min(1000,parent.width);anchors.horizontalCenter:parent.horizontalCenter;spacing:24
                    ControlsBody {id:controls;width:parent.width}
                    PowerActions {id:power;width:parent.width;shell:vanguard.shell;host:vanguard}
                }
            }}
            Component {
                id:missionsPage
                Item {
                    id:missions
                    readonly property int selectedIndex:Math.max(0,vanguard.places.indexOf(vanguard.selected))
                    function choose(i) {const p=vanguard.places[Math.max(0,Math.min(vanguard.places.length-1,i))];if(p){vanguard.selectedName=Missions.label(p);vanguard.creating=false;vanguard.error="";vanguard.confirm=""}}
                    focus:true;Component.onCompleted:forceActiveFocus()
                    Keys.onUpPressed:choose(selectedIndex-1)
                    Keys.onDownPressed:choose(selectedIndex+1)
                    Keys.onReturnPressed:if(!vanguard.creating)vanguard.travel(vanguard.selected)
                    Rectangle {
                        id:board;width:missions.width<1000 ? missions.width*.45 : missions.width-440;height:parent.height;color:Theme.a(Theme.surface,.8);border.width:1;border.color:Theme.a(Theme.line,.2)
                        Column {
                            anchors.fill:parent;anchors.margins:18;spacing:14
                            Row {width:parent.width;spacing:12
                                Text {width:parent.width-add.width-12;text:"CHANNELS / "+vanguard.places.length;font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.accent;anchors.verticalCenter:parent.verticalCenter}
                                ActionButton {id:add;text:"+ NEW MISSION";primary:vanguard.creating;onClicked: {vanguard.creating=true;vanguard.error=""}}
                            }
                            Rectangle {width:parent.width;height:40;color:Theme.view;border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                                TextInput {id:search;anchors.fill:parent;anchors.margins:10;clip:true;color:Theme.ink;font.family:Theme.mono;font.pixelSize:Theme.font(13);onTextEdited:vanguard.query=text;Accessible.name:"Find a mission"}
                                Text {x:10;anchors.verticalCenter:parent.verticalCenter;visible:!search.text;text:"> FILTER CHANNELS";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(12)}
                            }
                            Row {width:parent.width;spacing:12
                                Text {width:48;text:"ID";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(10)}
                                Text {width:parent.width-150;text:"MISSION / OBJECTIVE";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(10)}
                                Text {text:"WINDOWS";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(10)}
                            }
                            ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                                id:list;width:parent.width;height:Math.max(40,board.height-y-36);clip:true;spacing:4;model:vanguard.places;currentIndex:missions.selectedIndex
                                onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                                delegate:Rectangle {
                                    id:mission;required property var modelData;required property int index
                                    readonly property bool chosen:Missions.label(modelData)===vanguard.selectedName && !vanguard.creating
                                    width:list.width;height:94;color:chosen ? Theme.a(Theme.accent,.1) : Theme.view;border.width:1;border.color:chosen ? Theme.accent : Theme.a(Theme.line,.1)
                                    Rectangle {width:3;height:parent.height;color:Theme.accent;visible:mission.chosen}
                                    Row {x:12;y:14;width:parent.width-24;spacing:12
                                        Text {width:36;text:String(mission.index+1).padStart(2,"0");font.family:Theme.mono;font.pixelSize:Theme.font(14);color:Theme.accent}
                                        Column {width:parent.width-132;spacing:8
                                            Text {width:parent.width;text:Missions.label(mission.modelData);color:Theme.ink;font.family:Theme.mono;font.pixelSize:Theme.font(16);elide:Text.ElideRight}
                                            Text {width:parent.width;text:Missions.goalOf(mission.modelData) || "OBJECTIVE UNSET";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(11);elide:Text.ElideRight}
                                            Text {text:Missions.label(mission.modelData)===Missions.currentName ? "● ACTIVE CHANNEL" : "○ STANDBY";font.family:Theme.mono;font.pixelSize:Theme.font(9);color:mission.chosen ? Theme.accent : Theme.dim}
                                        }
                                        Text {width:72;text:String(Missions.windowsOf(mission.modelData).length).padStart(2,"0");color:Theme.soft;font.family:Theme.mono;font.pixelSize:Theme.font(20);horizontalAlignment:Text.AlignRight}
                                    }
                                    MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:missions.choose(mission.index);onDoubleClicked:vanguard.travel(mission.modelData)}
                                    Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:missions.choose(index)
                                }
                                Text {anchors.centerIn:parent;visible:!list.count;text:"NO MATCHING CHANNELS";color:Theme.dim;font.family:Theme.mono;font.pixelSize:Theme.font(12)}
                            }
                        }
                    }
                    MissionEditor {x:board.width+24;width:parent.width-x;height:parent.height;host:vanguard}
                }
            }
        }
    }
}
