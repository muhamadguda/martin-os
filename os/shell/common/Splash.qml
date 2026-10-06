import QtQuick
import Quickshell
import Quickshell.Wayland
import "../services"

Scope {
    id: splash
    property bool preview: false
    property bool show: false
    signal finished()
    PersistentProperties { id: memory; property bool seen: false }
    function begin() { show=true; minimum.restart(); maximum.restart() }
    Component.onCompleted: if (!memory.seen && Quickshell.env("MARTIN_OS_TEST") !== "1") begin()
    function close() { show=false; memory.seen=true; finished() }
    Timer { id: minimum; interval: 1800; onTriggered: if (splash.preview || Brain.online) splash.close() }
    Timer { id: maximum; interval: 6000; onTriggered: splash.close() }
    Connections { target: Brain; function onOnlineChanged() { if (splash.show && Brain.online && !minimum.running) splash.close() } }
    Variants {
        model: Quickshell.screens
        PanelWindow {
            required property var modelData
            screen: modelData; visible: splash.show
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay; WlrLayershell.namespace: "martin-entry"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
            mask: Region {}
            GateScene { anchors.fill: parent }
        }
    }
}
