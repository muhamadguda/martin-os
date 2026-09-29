// MARTIN HUD corner brackets: the signature of every MARTIN frame.
import QtQuick

Item {
    property color color: "#22d3ee"
    property real len: 10
    property real th: 1.5
    Rectangle { x: 0; y: 0; width: parent.len; height: parent.th; color: parent.color }
    Rectangle { x: 0; y: 0; width: parent.th; height: parent.len; color: parent.color }
    Rectangle { x: parent.width - parent.len; y: 0; width: parent.len; height: parent.th; color: parent.color }
    Rectangle { x: parent.width - parent.th; y: 0; width: parent.th; height: parent.len; color: parent.color }
    Rectangle { x: 0; y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
    Rectangle { x: 0; y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
    Rectangle { x: parent.width - parent.len; y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
    Rectangle { x: parent.width - parent.th; y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
}
