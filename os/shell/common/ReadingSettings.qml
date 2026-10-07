import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:settings
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var testGeometry:({})
    onOpenChanged:if(open)testGeometry=({})
    PanelWindow {
        id:window;screen:settings.screenModel;visible:settings.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-reading"
        WlrLayershell.keyboardFocus:settings.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>normal.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.65)}
        MouseArea {anchors.fill:parent;onClicked:settings.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(720,parent.width-48);height:Math.min(parent.height-48,body.implicitHeight+48)
            radius:Theme.upper ? 2 : 22;color:Theme.bg;border.width:1;border.color:Theme.a(Theme.line,.25)
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:settings.open=false
            Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                id:scroll
                function reveal(item){const p=item.mapToItem(body,0,0);if(p.y<contentY)contentY=p.y;else if(p.y+item.height>contentY+height)contentY=Math.min(Math.max(0,contentHeight-height),p.y+item.height-height)}
                anchors.fill:parent;anchors.margins:24;contentHeight:body.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Column {
                    id:body;width:parent.width;spacing:20
                    Text {text:"Reading & motion";font.family:Theme.display;font.pixelSize:Theme.font(32);color:Theme.ink}
                    Text {width:parent.width;text:"Comfort that follows you through every realm.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim;wrapMode:Text.WordWrap}
                    Rectangle {width:parent.width;height:1;color:Theme.a(Theme.line,.2)}
                    Column {width:parent.width;spacing:10
                        Text {text:"Text size";font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.ink}
                        Flow {width:parent.width;spacing:8
                            ActionButton {onActiveFocusChanged:if(activeFocus)scroll.reveal(this);id:normal;Accessible.role:Accessible.RadioButton;Accessible.checkable:true;Accessible.checked:primary;text:"100%";primary:UiPreferences.textScale===1;accessibleName:"Standard text size, 100 percent";onClicked:UiPreferences.setScale(1)}
                            ActionButton {onActiveFocusChanged:if(activeFocus)scroll.reveal(this);id:medium;Accessible.role:Accessible.RadioButton;Accessible.checkable:true;Accessible.checked:primary;text:"110%";primary:UiPreferences.textScale===1.1;accessibleName:"Larger text, 110 percent";onClicked:UiPreferences.setScale(1.1)}
                            ActionButton {onActiveFocusChanged:if(activeFocus)scroll.reveal(this);id:large;Accessible.role:Accessible.RadioButton;Accessible.checkable:true;Accessible.checked:primary;text:"125%";primary:UiPreferences.textScale===1.25;accessibleName:"Largest text, 125 percent";onClicked:UiPreferences.setScale(1.25)}
                        }
                        Text {width:parent.width;text:"Your goals, messages and actions keep their realm’s typography.";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft;wrapMode:Text.WordWrap}
                    }
                    Column {width:parent.width;spacing:10
                        Text {text:"Motion";font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.ink}
                        ActionButton {onActiveFocusChanged:if(activeFocus)scroll.reveal(this);id:motion;Accessible.role:Accessible.Switch;Accessible.checkable:true;Accessible.checked:UiPreferences.reducedMotion;text:UiPreferences.reducedMotion ? "Reduced motion · on" : "Reduced motion · off";primary:UiPreferences.reducedMotion;onClicked:UiPreferences.setMotion(!UiPreferences.reducedMotion)}
                        Text {width:parent.width;text:UiPreferences.reducedMotion ? "Transitions settle immediately. The orb shows its state without drifting or pulsing." : "Transitions and subtle live indicators follow your realm’s rhythm.";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft;wrapMode:Text.WordWrap}
                    }
                    Text {width:parent.width;text:"Tab moves between controls. Shift+Tab moves back. Enter or Space chooses; Escape returns.";font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim;wrapMode:Text.WordWrap}
                    Text {width:parent.width;visible:!!text;text:UiPreferences.receipt;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft;wrapMode:Text.WordWrap;Accessible.role:Accessible.StaticText}
                    ActionButton {onActiveFocusChanged:if(activeFocus)scroll.reveal(this);id:back;text:"Return";onClicked:settings.open=false}
                }
            }
        }
    }
    Timer {interval:100;repeat:true;running:settings.open && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,name:item.accessibleName,focused:item.activeFocus,checked:item.Accessible.checked}};settings.testGeometry={open:settings.open,normal:point(normal),medium:point(medium),large:point(large),motion:point(motion),back:point(back),pane:{x:pane.x,y:pane.y,width:pane.width,height:pane.height},fontSize:normal.children[0] ? Theme.font(13) : 0,scale:UiPreferences.textScale,reduced:UiPreferences.reducedMotion,receipt:UiPreferences.receipt,fast:Theme.fast,base:Theme.base,slow:Theme.slow}}
    }
}
