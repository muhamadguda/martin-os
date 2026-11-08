pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import ".."
import "../services"

Item {
    id:editor
    required property var host
    property string noun:"mission"
    Connections {target:editor.host;function onCreatingChanged() {if(editor.host.creating){inspection.contentY=0;Qt.callLater(()=> {if(nameField)nameField.forceActiveFocus()})}}}
    Component.onCompleted:Qt.callLater(()=> {if(nameField && editor.host.creating)nameField.forceActiveFocus()})
    Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
        id:inspection
        x:0;width:parent.width;height:parent.height-44;contentHeight:details.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
        Column {
            id:details;width:parent.width;spacing:editor.height<520 ? 12 : 18
            Text { text:editor.host.creating ? "A new "+editor.noun+"." : editor.host.selected ? Missions.label(editor.host.selected) : "Room to begin.";width:parent.width;wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(editor.height<520 ? 26 : 30);color:Theme.ink }
            Text { visible:editor.height>=500;text:editor.host.creating ? "Name the work and give it a direction." : "One intention. Your windows stay with their mission.";width:parent.width;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft }
            Text { text:editor.noun.toUpperCase()+" NAME";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
            Rectangle {
                width:parent.width;height:46;radius:Theme.upper ? 2 : 8;color:Theme.view;border.width:1;border.color:nameField.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                TextInput {
                    id:nameField;anchors.fill:parent;anchors.margins:12;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(15)
                    text:editor.host.creating ? "" : editor.host.selected ? Missions.label(editor.host.selected) : ""
                    enabled:editor.host.creating || !!editor.host.selected && editor.host.selected.id!==1
                    Accessible.name:"Mission name";Keys.onReturnPressed:savePlace.clicked()
                }
            }
            Text { text:"INTENTION";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
            Rectangle {
                width:parent.width;height:editor.height<520 ? 72 : 100;radius:Theme.upper ? 2 : 8;color:Theme.view;border.width:1;border.color:goalField.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                TextEdit { id:goalField;anchors.fill:parent;anchors.margins:12;wrapMode:TextEdit.Wrap;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);text:editor.host.creating ? "" : Missions.goalOf(editor.host.selected);Accessible.name:"Mission intention" }
            }
            Text { width:parent.width;text:editor.host.error;visible:!!text;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.neg;Accessible.role:Accessible.AlertMessage }
            Flow {
                width:parent.width;spacing:8
                ActionButton {
                    id:savePlace;text:editor.host.creating ? "Begin mission" : "Save intention";primary:true
                    onClicked: {
                        if(!Missions.validName(nameField.text.trim())) {editor.host.error="Give the mission a name with words. Avoid commas and semicolons.";nameField.forceActiveFocus();return}
                        const name=nameField.text.trim()
                        if(editor.host.creating) {if(Missions.list.some(w=>Missions.label(w)===name)) {editor.host.error="That mission already exists. Choose another name.";return};Missions.begin(name,goalField.text.trim());editor.host.hide()}
                        else {if(!Missions.update(editor.host.selected,name,goalField.text.trim())) {editor.host.error="That name belongs to another mission.";return};editor.host.selectedName=name;editor.host.error="";editor.host.shell.sound("press")}
                    }
                }
                ActionButton { visible:!editor.host.creating && !!editor.host.selected;text:editor.host.selectedName===Missions.currentName ? "Return here" : "Travel here";onClicked:editor.host.travel(editor.host.selected) }
            }
            ActionButton {visible:!editor.host.creating && !!editor.host.selected;text:Missions.folderOf(editor.host.selected) ? "Browse mission folder" : "Link mission folder";onClicked:editor.host.shell.openMissionFolder(editor.host.selected)}
            Text { visible:!editor.host.creating;text:"OPEN WINDOWS";font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.accent }
            Repeater {
                model:editor.host.creating ? [] : Missions.windowsOf(editor.host.selected)
                DetailLink { required property var modelData;width:parent.width;text:modelData.title || "Untitled app";elide:Text.ElideRight;onClicked: {editor.host.windowState.enter(modelData);editor.host.hide()} }
            }


        }
    }
    DetailLink {id:closePlace;anchors.left:parent.left;anchors.bottom:parent.bottom;visible:!editor.host.creating && !!editor.host.selected && editor.host.selected.id!==1;text:"Close this "+editor.noun;baseColor:Theme.neg;onClicked:editor.host.confirm="close"}
    Rectangle {
        anchors.fill:parent;visible:editor.host.confirm==="close";z:20;color:Theme.a(Theme.bg,.82)
        MouseArea { anchors.fill:parent;onClicked:editor.host.confirm="" }
    }
    Rectangle {
        id:closeDialog;visible:editor.host.confirm==="close";z:21;anchors.centerIn:parent
        width:Math.min(440,editor.width-32);height:closing.implicitHeight+48;radius:Theme.upper ? 2 : 16;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.accent,.4)
        onVisibleChanged:if(visible)keepPlace.forceActiveFocus()
        MouseArea { anchors.fill:parent }
        Column { id:closing;x:24;y:24;width:parent.width-48;spacing:18
            Text { width:parent.width;text:"Close "+editor.host.selectedName+"?";wrapMode:Text.WordWrap;color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(26) }
            Text { width:parent.width;text:"Its open windows will move Home and stay open. This mission will be removed from your list.";wrapMode:Text.WordWrap;color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(14) }
            Flow { width:parent.width;spacing:8
                ActionButton { id:keepPlace;text:"Keep "+editor.noun;onClicked:editor.host.confirm="" }
                ActionButton { id:closeConfirm;text:"Close "+editor.noun;onClicked: {Missions.end(editor.host.selected);editor.host.confirm="";editor.host.selectedName=Missions.currentName} }
            }
        }
    }
    Timer {
        interval:150;repeat:true;running:editor.visible && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered: {
            const point=item=> {const p=item.mapToItem(null,item.width/2,item.height/2);return {x:p.x,y:p.y}}
            editor.host.testGeometry={name:point(nameField),goal:point(goalField),create:point(savePlace),close:point(closePlace),closeConfirm:point(closeConfirm),error:editor.host.error,creating:editor.host.creating,mode:editor.host.mode,selectedName:editor.host.selectedName,confirm:editor.host.confirm,places:editor.host.places.length}
        }
    }
}
