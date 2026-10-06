// Visual preview only: never creates a session lock or starts PAM.
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import "common"

ShellRoot {
    id: gateRoot
    property bool lockMode: true
    Variants {
        model: Quickshell.screens
        PanelWindow {
            required property var modelData
            screen: modelData
            visible: Quickshell.env("MARTIN_OS_TEST") === "1"
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-gate-preview"
            mask: Region {}
            GateScene { anchors.fill: parent; lockMode: gateRoot.lockMode; preview: true }
        }
    }
    IpcHandler { target: "preview"; function entry(): void { gateRoot.lockMode=false } function lock(): void { gateRoot.lockMode=true } }
}
