// A text action with the same pointer, keyboard and tactile contract in every realm.
import QtQuick
import "FocusVisibility.js" as Focus
import ".."

Text {
    id: link
    property color baseColor: Theme.accent
    signal clicked()
    font.family: Theme.ui; font.pixelSize: Theme.font(13)
    color: hit.containsMouse || activeFocus ? Theme.ink : baseColor
    opacity: enabled ? (hit.pressed ? 0.65 : 1) : 0.45
    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    onActiveFocusChanged:if(activeFocus)Qt.callLater(()=>{if(link && link.activeFocus)Focus.reveal(link)})
    activeFocusOnTab: true
    Accessible.role: Accessible.Button; Accessible.name: text
    Accessible.onPressAction: if(enabled)clicked()
    Keys.onReturnPressed: if(enabled)clicked()
    Keys.onSpacePressed: if(enabled)clicked()
    Rectangle {
        y: link.height+4; height: 1; width: hit.containsMouse || link.activeFocus ? link.width : 0
        color: Theme.a(Theme.accent,0.6)
        Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
    }
    MouseArea { id:hit; anchors.fill:parent; anchors.margins:-5; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; onClicked:link.clicked() }
}
