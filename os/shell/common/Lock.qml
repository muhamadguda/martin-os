/*
    MARTIN's session lock. request() is the only public action; locked/secure are
    read-only status. WlSessionLock owns one surface per output, including hotplug.
    Only PAM success releases it, after the orb's 360 ms bloom. No IPC unlock.

    Passwords stay in each surface's TextInput, go directly to PAM, and are cleared
    on response, focus loss, sleep and failure. No password properties, disk or logs.
    Uses /etc/pam.d/login and the current uid. Additional PAM prompts are supported.
    IdleMonitor locks after 600 seconds, respecting Wayland idle inhibitors.
*/
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Services.Pam

Scope {
    id: lock
    readonly property bool locked: session.locked || session.secure
    readonly property bool secure: session.secure
    readonly property bool busy: pam.active && !pam.responseRequired
    readonly property bool waiting: pam.active && pam.responseRequired
    property bool awake: false
    property bool failed: false
    property bool opening: false
    property string message: ""
    property double lockedAt: Date.now()
    signal clearInputs()
    signal rejected()

    function request() {
        if (session.locked) return
        session.locked = true
    }
    function wake() {
        if (!locked || opening) return
        awake = true
        doze.restart()
        // Let the waking keystroke reach the input before PAM changes busy.
        Qt.callLater(begin)
    }
    function begin() {
        if (!locked || !awake || opening || failed || pam.active) return
        message = ""
        if (!pam.start()) reject("Authentication unavailable. Try again.")
    }
    function sleep() {
        if (busy || opening) return
        pam.abort()
        clearInputs()
        awake = false
        message = ""
    }
    function respond(field) {
        if (!waiting || failed || opening) return
        pam.respond(field.text)
        clearInputs()
        doze.restart()
    }
    function reject(text) {
        clearInputs()
        message = text
        failed = true
        rejected()
        cooldown.restart()
    }
    PamContext {
        id: pam
        config: "omarchy-lock-password"
        // Empty user means the current uid, not an environment-supplied username.
        onCompleted: result => {
            if (!lock.locked) return
            lock.clearInputs()
            if (result === PamResult.Success) {
                lock.opening = true
                bloom.start()
            } else {
                lock.reject(result === PamResult.Error ? "Authentication unavailable. Try again." : "Access denied. Try again.")
            }
        }
    }
    Timer { id: cooldown; interval: 1500; onTriggered: lock.failed = false }
    Timer { id: doze; interval: 12000; onTriggered: lock.sleep() }
    Timer {
        id: bloom
        interval: 360
        onTriggered: {
            // This timer is started only by PamResult.Success.
            session.locked = false
            lock.opening = false
        }
    }
    IdleMonitor {
        timeout: 600
        enabled: !lock.locked && Quickshell.env("MARTIN_OS_TEST") !== "1"
        respectInhibitors: true
        onIsIdleChanged: if (isIdle) lock.request()
    }
    LogindLock { onRequested: lock.request() }
    WlSessionLock {
        id: session
        onLockedChanged: {
            if (locked) lock.lockedAt = Date.now()
            lock.awake = false
            lock.failed = false
            lock.message = ""
            lock.clearInputs()
            pam.abort()
            doze.stop()
            cooldown.stop()
        }
        WlSessionLockSurface {
            color: "#05070e"
            LockFace { anchors.fill: parent; lockController: lock }
        }
    }
}
