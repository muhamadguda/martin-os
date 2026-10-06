pragma Singleton
// MARTIN OS is its own notification server: app notifications become cards in the stream
// (same surface as MARTIN's own events), never a separate pop-up system.
import QtQuick
import Quickshell
import Quickshell.Services.Notifications

Singleton {
    id: ns
    property var latest: null
    LazyLoader {
        active:Quickshell.env("MARTIN_OS_TEST")!=="1"
        NotificationServer {
        id: server
        keepOnReload: false
        actionsSupported: true
        bodySupported: true
        imageSupported: true
        onNotification: n => {
            n.tracked = true
            ns.latest = { ts: new Date().toISOString(), kind: "notify", title: (n.appName ? n.appName + " · " : "") + n.summary,
                          body: n.body || "", ref: "", notif: n }
        }
        }
    }
}
