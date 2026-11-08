import QtQuick
import "FocusVisibility.js" as Focus
import ".."

Rectangle {
    id: button
    property string text
    property bool primary: false
    property string accessibleName: text
    readonly property bool hovered: mouse.containsMouse
    signal clicked()
    implicitWidth: label.implicitWidth+28; implicitHeight: Math.max(40,label.implicitHeight+20)
    radius: Theme.corner("button", 12)
    color: primary ? (mouse.containsMouse ? Qt.darker(Theme.accent, 1.08) : Theme.accent) : mouse.containsMouse ? Theme.surface2 : Theme.surface
    border.width: 1; border.color: activeFocus || mouse.containsMouse ? Theme.accent : Theme.a(Theme.accent,0.45)
    opacity: enabled ? 1 : 0.5
    scale: tap.pressed ? 0.975 : 1
    Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutCubic } }
    gradient: Gradient {
        GradientStop { position: 0; color: Qt.lighter(button.color,button.primary ? 1.045 : 1.08) }
        GradientStop { position: 1; color: button.color }
    }
    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Behavior on border.color { ColorAnimation { duration: Theme.fast } }
    onActiveFocusChanged:if(activeFocus)Qt.callLater(()=>{if(button && button.activeFocus)Focus.reveal(button)})
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: accessibleName
    Accessible.onPressAction: if (enabled) clicked()
    Keys.onReturnPressed: if (enabled) clicked()
    Keys.onSpacePressed: if (enabled) clicked()
    Rectangle {
        anchors.fill: parent; anchors.margins: -3; radius: button.radius+3
        color: "transparent"; border.width: 1; border.color: Theme.a(Theme.accent,0.65)
        opacity: button.activeFocus ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    }
    Rectangle { x:button.radius; y:1; width:Math.max(0,parent.width-button.radius*2); height:1; color:Theme.a(button.primary ? Theme.accentInk : Theme.ink,0.09) }
    Text {
        id: label; anchors.centerIn: parent
        width: Math.min(implicitWidth, Math.max(0, button.width-28)); elide: Text.ElideRight
        textFormat: Text.PlainText
        text: button.text; font.family: Theme.ui; font.pixelSize: Theme.font(13)
        color: button.primary ? Theme.accentInk : Theme.accent
    }
    MouseArea {
        id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; acceptedButtons:Qt.NoButton
    }
    // Every completed tap is a button action, including the second of a rapid pair.
    TapHandler {id:tap;enabled:button.enabled;gesturePolicy:TapHandler.ReleaseWithinBounds;onTapped:button.clicked()}
}
