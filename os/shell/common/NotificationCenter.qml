import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
import "../services/NoticeGroups.js" as Groups

Scope {
    id:center
    property var screenModel:Quickshell.screens[0]
    required property var shell
    property bool open:false
    property string query:""
    property bool onlyLive:false
    property int selected:0
    property var testGeometry:({})
    readonly property var groups:Groups.group(Notifs.records,query,onlyLive)
    readonly property var rows:groups.reduce((all,group)=>all.concat(group.rows),[])
    onRowsChanged:selected=Math.max(0,Math.min(selected,rows.length-1))
    function show(){query="";selected=0;Notifs.receipt="";open=true}
    PanelWindow {
            screen:center.screenModel
        id:window;visible:center.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-notifications"
        WlrLayershell.keyboardFocus:center.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>search.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.65)}
        MouseArea {anchors.fill:parent;onClicked:center.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(860,parent.width-48);height:parent.height-48
            color:Theme.bg;radius:Theme.upper ? 3 : 24;border.width:1;border.color:Theme.a(Theme.accent,.3)
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:center.open=false
            Column {
                id:heading;x:24;y:24;width:parent.width-48;spacing:12
                Text {text:"Notifications";font.family:Theme.display;font.pixelSize:Theme.font(32);color:Theme.ink}
                Text {width:parent.width;text:Notifs.activeRecords.length+" live · "+Notifs.records.length+" recent · grouped by app";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                Rectangle {width:parent.width;height:42;color:Theme.view;radius:Theme.upper ? 2 : 10;border.width:1;border.color:search.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                    TextInput {id:search;anchors.fill:parent;anchors.margins:12;text:center.query;onTextEdited:{center.query=text;center.selected=0}font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink;clip:true;Accessible.name:"Search notification history"
                        Keys.onPressed:event=>{
                            if(event.key===Qt.Key_Down || event.key===Qt.Key_Up){center.selected=Math.max(0,Math.min(center.rows.length-1,center.selected+(event.key===Qt.Key_Down ? 1 : -1)));list.positionViewAtIndex(center.selected,ListView.Contain);event.accepted=true}
                            else if(event.key===Qt.Key_Home || event.key===Qt.Key_End){center.selected=event.key===Qt.Key_Home ? 0 : Math.max(0,center.rows.length-1);list.positionViewAtIndex(center.selected,ListView.Contain);event.accepted=true}
                        }
                        Text {visible:!parent.text;text:"Find an app or message…";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                }
                Flow {width:parent.width;spacing:8
                    ActionButton {id:all;text:"All recent";primary:!center.onlyLive;onClicked:{center.onlyLive=false;center.selected=0}}
                    ActionButton {id:active;text:"Live";primary:center.onlyLive;onClicked:{center.onlyLive=true;center.selected=0}}
                    ActionButton {id:pause;text:Notifs.quiet ? "Resume banners" : "Pause banners";onClicked:Notifs.setQuiet(!Notifs.quiet)}
                    ActionButton {id:clear;text:"Clear finished";enabled:Notifs.records.some(row=>!row.active);onClicked:Notifs.clearFinished()}
                    ActionButton {id:undo;text:"Undo clear";visible:Notifs.cleared.length>0;onClicked:Notifs.undoClear()}
                }
            }
            ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                id:list;x:24;y:heading.y+heading.height+16;width:parent.width-48;height:footer.y-y-12
                clip:true;spacing:10;model:center.rows;currentIndex:center.selected
                onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                delegate:Column {
                    id:row;required property var modelData;required property int index;width:list.width;spacing:8
                    readonly property bool picked:index===center.selected
                    readonly property var actions:Notifs.actionsFor(modelData.key)
                    Text {visible:row.index===0 || center.rows[row.index-1].appKey!==row.modelData.appKey;text:row.modelData.app; font.family:Theme.ui;font.pixelSize:Theme.font(12);font.weight:Font.DemiBold;color:Theme.accent;textFormat:Text.PlainText}
                    Rectangle {
                        width:parent.width;height:content.implicitHeight+24;radius:Theme.upper ? 2 : 14;color:row.picked ? Theme.surface2 : Theme.surface
                        border.width:1;border.color:row.picked ? Theme.accent : Theme.a(Theme.line,.2)
                        TapHandler {gesturePolicy:TapHandler.ReleaseWithinBounds;onTapped:center.selected=row.index}
                        Column {
                            id:content;x:14;y:12;width:parent.width-28;spacing:8
                            Text {width:parent.width;text:row.modelData.title;textFormat:Text.PlainText;wrapMode:Text.WordWrap;maximumLineCount:row.picked ? 5 : 2;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(14);font.weight:Font.Medium;color:Theme.ink}
                            Text {width:parent.width;visible:!!text;text:row.modelData.body;textFormat:Text.PlainText;wrapMode:Text.WordWrap;maximumLineCount:row.picked ? 2147483647 : 2;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                            Text {text:Qt.formatDateTime(new Date(row.modelData.created*1000),"ddd HH:mm")+" · "+(row.modelData.active ? "Live" : "Finished · app actions unavailable");font.family:Theme.mono;font.pixelSize:Theme.font(10);color:row.modelData.urgency===2 ? Theme.neu : Theme.dim}
                            Flow {
                                width:parent.width;spacing:8;visible:row.picked && row.modelData.active
                                Repeater {id:buttons;model:row.actions;ActionButton {required property var modelData;text:modelData.text;onClicked:Notifs.invoke(row.modelData.key,modelData.id)}}
                                ActionButton {id:dismiss;text:"Dismiss";onClicked:Notifs.dismiss(row.modelData.key)}
                            }
                        }
                    }
                    property alias actionButtons:buttons
                    property alias dismissButton:dismiss
                }
            }
            Text {anchors.centerIn:list;visible:!center.rows.length;width:list.width;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap;text:center.query ? "No notifications match this search." : center.onlyLive ? "Nothing needs an app action now." : "Your recent notifications will wait here.";font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.dim}
            Row {id:footer;x:24;y:parent.height-height-20;width:parent.width-48;spacing:16
                Text {width:parent.width-back.width-16;anchors.verticalCenter:parent.verticalCenter;text:Notifs.receipt || (Notifs.quiet ? "Banners paused. Notifications still arrive here." : "App actions are available until their notification closes.");wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.soft;Accessible.role:Accessible.StaticText}
                ActionButton {id:back;text:"Return";onClicked:center.open=false}
            }
        }
    }
    Timer {
        interval:150;repeat:true;running:center.open && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y}};const choices=[];for(let i=0;i<list.count;i++){const row=list.itemAtIndex(i);if(row){const actions=[];for(let j=0;j<row.actionButtons.count;j++){const button=row.actionButtons.itemAt(j);actions.push({id:button.modelData.id,point:point(button)})}choices.push({key:row.modelData.key,title:row.modelData.title,active:row.modelData.active,point:point(row),actions:actions,dismiss:point(row.dismissButton)})}};center.testGeometry={ready:search.activeFocus,open:center.open,groups:center.groups.map(group=>({app:group.app,count:group.rows.length})),rows:choices,search:point(search),live:point(active),all:point(all),pause:point(pause),clear:point(clear),undo:point(undo),quiet:Notifs.quiet,receipt:Notifs.receipt,count:Notifs.records.length}}
    }
}
