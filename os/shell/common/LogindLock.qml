/*
    loginctl lock-session bridge, without hypridle. Resolve this session's exact
    logind object path, then subscribe only to its Lock signal on the system bus.
    Unlock signals are deliberately not subscribed to: only PAM can unlock.
    No polling; a dead listener reconnects after five seconds.
    Nested tests must unset XDG_SESSION_ID to avoid listening to the host session.
*/
import QtQuick
import Quickshell
import Quickshell.Io

Scope {
    id: bridge
    signal requested()
    readonly property string sessionId: Quickshell.env("MARTIN_OS_TEST") === "1" ? "" : Quickshell.env("XDG_SESSION_ID")
    property string sessionPath: ""
    Component.onCompleted: if (sessionId) resolve.running = true
    Process {
        id: resolve
        command: ["gdbus", "call", "--system", "--dest", "org.freedesktop.login1",
                  "--object-path", "/org/freedesktop/login1", "--method",
                  "org.freedesktop.login1.Manager.GetSession", bridge.sessionId]
        stdout: StdioCollector {
            onStreamFinished: {
                const match = /objectpath '(\/org\/freedesktop\/login1\/session\/[A-Za-z0-9_]+)'/.exec(text)
                if (match) {
                    bridge.sessionPath = match[1]
                    monitor.running = true
                } else retry.restart()
            }
        }
        onExited: (code, status) => { if (code !== 0) retry.restart() }
    }
    Process {
        id: monitor
        command: ["dbus-monitor", "--system",
                  "type='signal',sender='org.freedesktop.login1',interface='org.freedesktop.login1.Session',path='"
                  + bridge.sessionPath + "',member='Lock'"]
        stdout: SplitParser {
            onRead: line => {
                if (line.startsWith("signal ") && line.includes("interface=org.freedesktop.login1.Session;")
                    && line.includes("path=" + bridge.sessionPath + ";") && /member=Lock\s*$/.test(line))
                    bridge.requested()
            }
        }
        onExited: retry.restart()
    }
    Timer { id: retry; interval: 5000; onTriggered: if (bridge.sessionId) resolve.running = true }
}
