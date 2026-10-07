// The selected action's meaning and its actual startup result, in every realm.
import QtQuick
import ".."

Item {
    id: feedback
    required property var intentModel
    property var selectedItem: null
    height: 44
    Accessible.role:Accessible.StaticText
    Accessible.name:caption.text
    Rectangle { x:0; y:2; width:2; height:parent.height-4; radius:1; color:intentModel.failed ? Theme.neg : Theme.a(Theme.accent,.5) }
    Text {
        id:caption
        x:12; width:parent.width-20; anchors.verticalCenter:parent.verticalCenter
        text:feedback.intentModel.message || feedback.intentModel.emptyMessage || feedback.intentModel.effect(feedback.selectedItem)
        wrapMode:Text.WordWrap; maximumLineCount:2; elide:Text.ElideRight
        font.family:Theme.upper ? Theme.mono : Theme.ui; font.pixelSize:Theme.font(11)
        color:feedback.intentModel.failed ? Theme.neg : Theme.soft
    }
}
