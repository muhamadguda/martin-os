import QtQuick
import QtQuick.Controls.Basic as Basic
import ".."
Basic.ScrollBar {
    id:bar
    padding:5;minimumSize:.08;hoverEnabled:true
    policy:Basic.ScrollBar.AsNeeded
    opacity:size<1 ? active || hovered || pressed ? 1 : .55 : 0
    Behavior on opacity {NumberAnimation {duration:Theme.fast}}
    Accessible.name:"Scroll content"
    contentItem:Rectangle {implicitWidth:4;implicitHeight:24;radius:Theme.upper ? 0 : 2;color:bar.pressed || bar.hovered ? Theme.accent : Theme.a(Theme.line,.45)}
    background:Item {implicitWidth:14;implicitHeight:24}
}
