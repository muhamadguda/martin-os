import QtQuick
import Quickshell
import ".."
import "../services"

Column {
    id:arrangement
    property var testPoints:({})
    spacing:6
    height:buttons.height+(receipt.visible ? receipt.height+6 : 0)
    Row {
        id:buttons;spacing:8
        ActionButton {id:arrange;text:"Arrange this mission";onClicked:WindowMode.arrange()}
        ActionButton {id:undo;enabled:!WindowMode.undoPending;text:"Undo arrangement";visible:WindowMode.canUndoArrangement;onClicked:WindowMode.undoArrangement()}
    }
    Text {
        id:receipt;width:parent.width;visible:!!text
        text:WindowMode.arrangementMessage || Missions.loadError
        wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight
        font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.soft
        Accessible.role:Accessible.StaticText
    }
    Timer {
        interval:150;repeat:true;running:arrangement.visible && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered:{const point=item=>{const p=item.mapToItem(null,item.width/2,item.height/2);return {x:p.x,y:p.y}};arrangement.testPoints={arrange:point(arrange),undo:point(undo),undoVisible:undo.visible,message:WindowMode.arrangementMessage};WindowMode.arrangementTestGeometry=arrangement.testPoints}
    }
}
