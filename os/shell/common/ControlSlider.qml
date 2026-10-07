import QtQuick
import ".."

Item {
    id:slider
    property real value:0
    property string label:""
    readonly property real minimumValue:0
    readonly property real maximumValue:1
    readonly property real stepSize:.05
    signal moved(real value)
    implicitHeight:38
    activeFocusOnTab:true
    Accessible.role:Accessible.Slider; Accessible.name:label
    Accessible.description:Math.round(value*100)+" percent"
    Accessible.onIncreaseAction:if(enabled)moved(Math.min(1,value+stepSize))
    Accessible.onDecreaseAction:if(enabled)moved(Math.max(0,value-stepSize))
    Keys.onLeftPressed:if(enabled)moved(Math.max(0,value-0.05))
    Keys.onRightPressed:if(enabled)moved(Math.min(1,value+0.05))
    Rectangle { anchors.verticalCenter:parent.verticalCenter; width:parent.width; height:5; radius:3; color:Theme.surface2 }
    Rectangle { anchors.verticalCenter:parent.verticalCenter; width:parent.width*slider.value; height:5; radius:3; color:Theme.accent }
    Rectangle { x:Math.max(0,Math.min(parent.width-width,parent.width*slider.value-width/2)); anchors.verticalCenter:parent.verticalCenter; width:18; height:18; radius:9; color:Theme.accent; border.width:slider.activeFocus ? 2 : 0; border.color:Theme.ink }
    MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onPressed:event=>slider.moved(Math.max(0,Math.min(1,event.x/width))); onPositionChanged:event=> { if(pressed)slider.moved(Math.max(0,Math.min(1,event.x/width))) } }
}
