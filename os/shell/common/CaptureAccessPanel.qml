pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:panel
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var testGeometry:({})
    function show(){if(shell.screenLocked)return;open=true;CaptureAccess.refresh();Qt.callLater(()=>pane.forceActiveFocus())}
    PanelWindow {screen:panel.screenModel;visible:panel.open && !panel.shell.screenLocked;anchors {top:true;bottom:true;left:true;right:true}exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-capture-access";WlrLayershell.keyboardFocus:panel.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:panel.open=false
            Column {id:header;width:parent.width;spacing:14
                Row {width:parent.width;spacing:16
                    Text {width:parent.width-back.width-16;text:"Capture access";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:panel.open=false}
                }
                Text {width:parent.width;text:CaptureAccess.message;textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                ActionButton {id:refresh;text:"Refresh access";onClicked:CaptureAccess.refresh()}
            }
            Flickable {id:list;y:header.height+24;width:parent.width;height:Math.max(0,pane.height-y);contentHeight:cards.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:cards;width:list.width-14;spacing:16
                    Text {width:parent.width;visible:!CaptureAccess.streams.length;text:CaptureAccess.available ? "No capture streams observed in PipeWire." : "Capture observation is unavailable.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.dim}
                    Repeater {model:CaptureAccess.streams
                        delegate:Rectangle {id:card;required property var modelData;width:cards.width;height:content.implicitHeight+32;radius:Theme.corner("item",12);color:Theme.surface;border.width:1;border.color:Theme.accent
                            Column {id:content;x:16;y:16;width:parent.width-32;spacing:10
                                Text {width:parent.width;text:card.modelData.app;textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.display;font.pixelSize:Theme.font(21);color:Theme.ink}
                                Text {width:parent.width;text:card.modelData.kind+" · "+(card.modelData.active ? "Running" : "Open stream · "+card.modelData.state);textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                                Text {width:parent.width;text:"Stop capture in the application to end its access.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                            }
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:panel.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const p=refresh.mapToItem(null,refresh.width/2,refresh.height/2);panel.testGeometry={open:panel.open,available:CaptureAccess.available,checked:CaptureAccess.checked,streams:CaptureAccess.streams,control:CaptureAccess.controlGeometry,message:CaptureAccess.message,refresh:{x:p.x,y:p.y}}}}
    }
}
