// One thing the intent line can do: an app, a mission, an ask, a command.
import QtQuick
import Quickshell.Widgets
import ".."

SelectionHover {
    id: row
    property var item
    property bool current: false
    signal picked()
    signal hovered()
    height: 46
    Accessible.role:Accessible.Button
    Accessible.selectable:true;Accessible.selected:current
    Accessible.name:row.item ? row.item.title + ". " + (row.item.confirmation ? "Requires confirmation. " : "") + (row.item.sub || "") : ""
    Accessible.onPressAction:row.picked()
    cursorShape:Qt.PointingHandCursor
    hoverEnabled: true
    onClicked: row.picked()
    onPointerMoved:row.hovered()
    Item {
        id: lead
        x: 12; width: 28; height: 28
        anchors.verticalCenter: parent.verticalCenter
        IconImage { anchors.fill: parent; visible: !!(row.item && row.item.icon); source: row.item && row.item.icon ? row.item.icon : "" }
        Rectangle {
            visible: !(row.item && row.item.icon)
            anchors.fill: parent
            radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 2 : 9
            color: Theme.a(row.item && row.item.kind === "ask" ? Theme.accent2 : Theme.accent, 0.18)
            Text {
                anchors.centerIn: parent
                text: row.item ? row.item.glyph || "" : ""
                font.family: Theme.glyphs; font.pixelSize: Theme.font(14)
                color: row.item && row.item.kind === "ask" ? Theme.accent2 : Theme.accent
            }
        }
    }
    Column {
        anchors.left: lead.right; anchors.leftMargin: 12
        anchors.right: kindTag.left; anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        spacing: 1
        Text { textFormat:Text.PlainText; width: parent.width; elide: Text.ElideRight; text: row.item ? row.item.title : ""; font.family: Theme.ui; font.pixelSize: Theme.font(14); font.weight: Font.Medium; color: Theme.ink }
        Text { textFormat:Text.PlainText; width: parent.width; elide: Text.ElideRight; text: row.item ? row.item.sub || "" : ""; font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.dim }
    }
    Text {
        id: kindTag
        anchors.right: parent.right; anchors.rightMargin: 14
        anchors.verticalCenter: parent.verticalCenter
        visible: row.current
        text: "↵"
        font.family: Theme.ui; font.pixelSize: Theme.font(13)
        color: Theme.dim
    }
}
