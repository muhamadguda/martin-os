import QtQuick
import ".."

Rectangle {
    id: button
    property string text
    property bool primary: false
    property string accessibleName: text
    signal clicked()
    implicitWidth: label.implicitWidth+28; implicitHeight: 40
    radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 2 : 12
    color: primary ? (mouse.containsMouse ? Qt.darker(Theme.accent, 1.08) : Theme.accent) : mouse.containsMouse ? Theme.surface2 : Theme.surface
    border.width: 1; border.color: activeFocus || mouse.containsMouse ? Theme.accent : Theme.a(Theme.accent,0.45)
    opacity: enabled ? 1 : 0.5
    Behavior on color { ColorAnimation { duration: Theme.fast } }
    Behavior on border.color { ColorAnimation { duration: Theme.fast } }
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: accessibleName
    Accessible.onPressAction: clicked()
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    Text {
        id: label; anchors.centerIn: parent
        text: button.text; font.family: Theme.ui; font.pixelSize: 13
        color: button.primary ? Theme.accentInk : Theme.accent
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: button.clicked() }
}
