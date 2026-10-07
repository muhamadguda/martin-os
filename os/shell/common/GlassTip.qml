import QtQuick
import ".."
Rectangle {
    id: tip
    property string text
    property bool shown: false
    width: tt.implicitWidth + 18; height: 24; radius: 12
    color: Theme.a(Theme.surface, 0.96)
    border.width: 1; border.color: Theme.a(Theme.line,0.16)
    opacity: shown ? 1 : 0
    visible: opacity > 0
    Behavior on opacity { NumberAnimation { duration: Theme.fast } }
    Text { id: tt; anchors.centerIn: parent; text: tip.text; font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.ink }
}
