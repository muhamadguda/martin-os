import QtQuick
import ".."

Item {
    id:slider
    property real value:0
    property string label:""
    signal moved(real value)
    implicitHeight:38
    activeFocusOnTab:true
    Accessible.role:Accessible.Slider; Accessible.name:label
    Keys.onLeftPressed:moved(Math.max(0,value-0.05))
    Keys.onRightPressed:moved(Math.min(1,value+0.05))
    Rectangle { anchors.verticalCenter:parent.verticalCenter; width:parent.width; height:5; radius:3; color:Theme.surface2 }
    Rectangle { anchors.verticalCenter:parent.verticalCenter; width:parent.width*slider.value; height:5; radius:3; color:Theme.accent }
    Rectangle { x:Math.max(0,Math.min(parent.width-width,parent.width*slider.value-width/2)); anchors.verticalCenter:parent.verticalCenter; width:18; height:18; radius:9; color:Theme.accent; border.width:slider.activeFocus ? 2 : 0; border.color:Theme.ink }
    MouseArea { anchors.fill:parent; cursorShape:Qt.PointingHandCursor; onPressed:event=>slider.moved(Math.max(0,Math.min(1,event.x/width))); onPositionChanged:event=> { if(pressed)slider.moved(Math.max(0,Math.min(1,event.x/width))) } }
}
