pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:tide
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
    WindowState {id:state;shell:tide.shell;onOpenChanged:if(!open && tide.mode==="windows")tide.hide()}
    Component.onCompleted:shell.registerRealmSheet(tide)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(tide)
    LazyLoader {
        active:tide.mode!==""
        PanelWindow {
            id:window
            screen:tide.screenModel
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode:ExclusionMode.Ignore;color:"transparent"
            WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-tide-sheet"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive
            Rectangle {anchors.fill:parent;color:Theme.bg}
            Canvas {
                anchors.fill:parent
                onWidthChanged:requestPaint();onHeightChanged:requestPaint()
                onPaint: {const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.lineWidth=1;for(let n=0;n<5;n++){g.globalAlpha=.035;g.beginPath();for(let x=0;x<=width;x+=8){const y=height*(.70+n*.06)+Math.sin(x/220+n*.45)*18;x===0 ? g.moveTo(x,y) : g.lineTo(x,y)}g.stroke()}}
            }
            Item {
                id:page;anchors.fill:parent;anchors.margins:window.width<900 ? 24 : 48
                focus:tide.mode==="controls"
                Keys.onEscapePressed: {if(tide.confirm)tide.confirm="";else tide.hide()}
                Row {
                    id:heading;width:parent.width;spacing:24
                    Column {width:parent.width-back.width-24;spacing:12
                        Text {text:"T I D E";color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:4}
                        Text {text:tide.mode==="missions" ? "Make room for what matters." : tide.mode==="windows" ? "Pick up your work." : tide.mode==="apps" ? "What you need, within reach." : "Settle into your space.";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(window.width<900 ? 30 : 42);font.weight:Font.Light;width:parent.width;wrapMode:Text.WordWrap}
                    }
                    ActionButton {id:back;text:"Return";onClicked:tide.hide()}
                }
                Row {
                    id:tabs;y:heading.height+20;spacing:28
                    Repeater {model:[["missions","Intentions"],["windows","Windows"],["apps","Applications"],["controls","Connections"]]
                        Column {required property var modelData;spacing:9
                            DetailLink {text:parent.modelData[1];baseColor:tide.mode===parent.modelData[0] ? Theme.accent : Theme.dim;font.pixelSize:Theme.font(14);onClicked:tide.show(parent.modelData[0])}
                            Rectangle {width:parent.width;height:1;color:tide.mode===parent.modelData[0] ? Theme.accent : "transparent"}
                        }
                    }
                }
                Loader {id:content;anchors {left:parent.left;right:parent.right;top:tabs.bottom;topMargin:28;bottom:footer.top;bottomMargin:24} sourceComponent:tide.mode==="missions" ? missionsPage : tide.mode==="windows" ? windowsPage : tide.mode==="apps" ? appsPage : controlsPage}
                Flow {id:footer;anchors.left:parent.left;anchors.right:parent.right;anchors.bottom:parent.bottom;spacing:24
                    DetailLink {text:"Staging shelf";onClicked:tide.shell.openShelf()}
                    DetailLink {text:"Clipboard";onClicked:tide.shell.openDeskTools("clipboard")}
                    DetailLink {text:"Screenshot";onClicked:tide.shell.openDeskTools("capture")}
                    DetailLink {text:"Another realm";onClicked:tide.shell.openPicker()}
                    DetailLink {text:"Getting started";onClicked:tide.shell.openGuide()}
                }
            }
            Component {id:windowsPage;WindowBody {world:tide.windowState;embedded:true}}
            Component {id:appsPage;AppLibrary {shell:tide.shell;onOpened:tide.hide()}}
            Component {id:controlsPage;Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}contentHeight:controls.implicitHeight+power.implicitHeight+36;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {width:Math.min(1000,parent.width);anchors.horizontalCenter:parent.horizontalCenter;spacing:24
                    ControlsBody {id:controls;width:parent.width}
                    PowerActions {id:power;width:parent.width;shell:tide.shell;host:tide}
                }
            }}
            Component {
                id:missionsPage
                Item {
                    id:missions
                    readonly property int selectedIndex:Math.max(0,tide.places.indexOf(tide.selected))
                    function choose(i) {const p=tide.places[Math.max(0,Math.min(tide.places.length-1,i))];if(p){tide.selectedName=Missions.label(p);tide.creating=false;tide.error="";tide.confirm=""}}
                    focus:true;Component.onCompleted:forceActiveFocus()
                    Keys.onUpPressed:choose(selectedIndex-1)
                    Keys.onDownPressed:choose(selectedIndex+1)
                    Keys.onReturnPressed:if(!tide.creating)tide.travel(tide.selected)
                    Column {
                        id:rail;width:Math.min(360,missions.width*.4);height:parent.height;spacing:16
                        Text {text:"A PLACE FOR EACH INTENTION";font.family:Theme.ui;font.pixelSize:Theme.font(10);font.letterSpacing:1.5;color:Theme.dim}
                        Rectangle {width:parent.width;height:40;radius:8;color:Theme.a(Theme.surface,.7);border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.14)
                            TextInput {id:search;anchors.fill:parent;anchors.margins:10;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;clip:true;onTextEdited:tide.query=text;Accessible.name:"Find a mission"}
                            Text {x:10;anchors.verticalCenter:parent.verticalCenter;visible:!search.text;text:"Find an intention…";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                        }
                        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            id:list;width:parent.width;height:Math.max(40,rail.height-y-begin.height-24);clip:true;spacing:8;model:tide.places;currentIndex:missions.selectedIndex
                            onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                            delegate:Rectangle {
                                id:mission;required property var modelData;required property int index
                                readonly property bool chosen:Missions.label(modelData)===tide.selectedName && !tide.creating
                                width:list.width;height:96;radius:12;color:chosen ? Theme.a(Theme.accent,.08) : "transparent"
                                Rectangle {x:0;y:18;width:2;height:parent.height-36;radius:1;color:Theme.accent;visible:mission.chosen}
                                Column {x:18;y:14;width:parent.width-36;spacing:7
                                    Text {width:parent.width;text:Missions.label(mission.modelData);font.family:Theme.display;font.pixelSize:Theme.font(23);color:mission.chosen ? Theme.ink : Theme.soft;elide:Text.ElideRight}
                                    Text {width:parent.width;text:Missions.goalOf(mission.modelData) || (Missions.label(mission.modelData)===Missions.currentName ? "You are here." : "Room to begin.");font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;elide:Text.ElideRight}
                                    Text {text:Missions.windowsOf(mission.modelData).length+" open windows";font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.dim}
                                }
                                MouseArea {anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:missions.choose(mission.index);onDoubleClicked:tide.travel(mission.modelData)}
                                Accessible.role:Accessible.Button;Accessible.name:Missions.label(modelData);Accessible.onPressAction:missions.choose(index)
                            }
                            Text {anchors.centerIn:parent;visible:!list.count;text:"No intentions match.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
                        }
                        ActionButton {id:begin;text:"+ A new intention";primary:tide.creating;onClicked: {tide.creating=true;tide.error=""}}
                    }
                    Rectangle {x:rail.width+24;width:1;height:parent.height;color:Theme.a(Theme.line,.12)}
                    MissionEditor {x:rail.width+48;width:Math.min(720,parent.width-x);height:parent.height;host:tide}
                }
            }
        }
    }
}
