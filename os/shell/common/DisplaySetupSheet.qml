pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:sheet
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var testGeometry:({})
    function show(){testGeometry={};name.text="";open=true;DisplaySetups.message="";DisplaySetups.refresh();Qt.callLater(()=>name.forceActiveFocus())}
    onOpenChanged:DisplaySetups.watching=open
    PanelWindow {
        id:scene;screen:sheet.screenModel;visible:sheet.open;color:"transparent"
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-display-setups"
        WlrLayershell.keyboardFocus:sheet.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.22}
        Item {
            anchors.fill:parent;anchors.margins:32;Keys.onEscapePressed:sheet.open=false
            Row {id:heading;width:parent.width;spacing:12
                Column {width:parent.width-back.width-12;spacing:6
                    Text {text:"Display setups";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    Text {width:parent.width;text:"Remember your desk, scaling, rotation, missions and floating-window placement.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                }
                ActionButton {id:back;text:"Return";onClicked:sheet.open=false}
            }
            Flickable {
                id:scroll;anchors {top:heading.bottom;topMargin:20;bottom:parent.bottom;left:parent.left;right:parent.right}
                contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {
                    id:body;width:scroll.width-12;spacing:16
                    Text {width:parent.width;visible:text!=="";text:DisplaySetups.message;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.accent;wrapMode:Text.WordWrap}
                    Flow {width:parent.width;spacing:8;visible:!!DisplaySetups.pending.active
                        ActionButton {text:"Keep this setup";primary:true;enabled:!DisplaySetups.busy;onClicked:DisplaySetups.request({action:"keep",trial:DisplaySetups.pending.id})}
                        ActionButton {text:"Revert to previous layout";enabled:!DisplaySetups.busy;onClicked:DisplaySetups.request({action:"revert",trial:DisplaySetups.pending.id})}
                    }
                    Rectangle {width:parent.width;height:current.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                        Column {id:current;x:16;y:16;width:parent.width-32;spacing:12
                            Text {text:"Save the current layout";font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink}
                            Repeater {model:DisplaySetups.monitors;delegate:Text {required property var modelData;width:current.width;text:modelData.name+" · "+modelData.width+" × "+modelData.height+" · "+Math.round(modelData.scale*100)+"% scaling";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft;wrapMode:Text.WordWrap}}
                            Rectangle {width:parent.width;height:48;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:name.activeFocus ? Theme.accent : Theme.a(Theme.line,.3)
                                TextInput {id:name;anchors.fill:parent;anchors.margins:12;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink;maximumLength:60;clip:true;activeFocusOnTab:true;enabled:!DisplaySetups.busy;Accessible.name:"Display setup name"
                                    Text {anchors.verticalCenter:parent.verticalCenter;visible:!name.text;text:"Name, e.g. Home desk";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                                    Keys.onEscapePressed:sheet.open=false
                                }
                            }
                            Flow {width:parent.width;spacing:8
                                ActionButton {id:save;text:"Save current setup";primary:true;enabled:!DisplaySetups.busy && !DisplaySetups.pending.active && name.text.trim()!=="";onClicked:DisplaySetups.request({action:"save",name:name.text})}
                                ActionButton {text:DisplaySetups.automatic ? "Automatic restore: on" : "Automatic restore: off";primary:DisplaySetups.automatic;enabled:!DisplaySetups.busy && !DisplaySetups.pending.active;onClicked:DisplaySetups.request({action:"automatic",enabled:!DisplaySetups.automatic})}
                            }
                            Text {width:parent.width;text:"Automatic restore uses confirmed layouts when their displays reconnect. Every change has a 20-second rollback timer.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;wrapMode:Text.WordWrap}
                        }
                    }
                    Repeater {id:profiles;model:DisplaySetups.items
                        delegate:Rectangle {id:card;required property var modelData;width:body.width;height:details.implicitHeight+32;radius:Theme.corner("dialog",16);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.25)
                            Column {id:details;x:16;y:16;width:parent.width-32;spacing:10
                                Text {width:parent.width;text:card.modelData.name;font.family:Theme.display;font.pixelSize:Theme.font(22);color:Theme.ink;wrapMode:Text.WordWrap}
                                Text {text:card.modelData.matches ? (card.modelData.confirmed ? "Confirmed · displays connected" : "Ready to test · displays connected") : "Connect this setup's displays to apply it";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                                Repeater {model:card.modelData.displays;delegate:Text {required property var modelData;text:modelData.name+" · "+modelData.width+" × "+modelData.height+" · "+Math.round(modelData.scale*100)+"% · "+["0°","90°","180°","270°","Mirrored","Mirrored 90°","Mirrored 180°","Mirrored 270°"][modelData.transform];font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}}
                                Flow {width:parent.width;spacing:8
                                    ActionButton {id:apply;text:"Try setup";primary:true;enabled:!DisplaySetups.busy && !DisplaySetups.pending.active && card.modelData.matches;onClicked:DisplaySetups.request({action:"apply",id:card.modelData.id})}
                                    ActionButton {text:"Replace with current layout";enabled:!DisplaySetups.busy && !DisplaySetups.pending.active;onClicked:DisplaySetups.request({action:"save",id:card.modelData.id,name:card.modelData.name})}
                                    ActionButton {text:"Remove saved setup";enabled:!DisplaySetups.busy && !DisplaySetups.pending.active;onClicked:DisplaySetups.request({action:"delete",id:card.modelData.id})}
                                }
                            }
                            function points(){const p=apply.mapToItem(null,apply.width/2,apply.height/2);return {id:modelData.id,apply:{x:p.x,y:p.y}}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:sheet.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}},rows=[];for(let i=0;i<profiles.count;i++)rows.push(profiles.itemAt(i).points());sheet.testGeometry={name:point(name),save:point(save),profiles:rows}}}
    }
}
