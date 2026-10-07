// Layout changes beneath a stationary pointer must not take keyboard selection.
import QtQuick
MouseArea {
    id:area
    signal pointerMoved()
    property bool pointerKnown:false
    property point lastPointer:Qt.point(0,0)
    hoverEnabled:true
    onContainsMouseChanged:if(containsMouse){lastPointer=mapToGlobal(mouseX,mouseY);pointerKnown=true}
    function trackPointer(event){
        const point=mapToGlobal(event.x,event.y)
        const moved=pointerKnown && (Math.abs(point.x-lastPointer.x)>.25 || Math.abs(point.y-lastPointer.y)>.25)
        lastPointer=point;pointerKnown=true
        if(containsMouse && moved)pointerMoved()
    }
    onPositionChanged:event=>trackPointer(event)
}
