pragma Singleton
// Now: the present moment, as MARTIN sees it. Time, what's next (his standing watches,
// your reminders), and system state that only speaks up when it matters.
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pipewire
import Quickshell.Services.UPower

Singleton {
    id: n
    property date now: new Date()
    Timer { interval: 1000; running: true; repeat: true; triggeredOnStart: true; onTriggered: n.now = new Date() }
    function pad(x) { return x < 10 ? "0" + x : "" + x }
    readonly property string hhmm: pad(now.getHours()) + ":" + pad(now.getMinutes())
    readonly property string part: { const h = now.getHours(); return h < 5 ? "night" : h < 12 ? "morning" : h < 18 ? "afternoon" : "evening" }

    // ---- what's next: watches (martin watch list) + reminders ----
    property var watches: []            // { title, at: "HH:MM" | "sat 15:00" }
    property var reminders: []
    Process {
        id: wl
        command: ["martin", "watch", "list"]
        stdout: StdioCollector {
            onStreamFinished: {
                const out = []
                text.split("\n").forEach(l => {
                    const m = /^\S+\s+(.+?)\s+\[([^\]]+)\]/.exec(l)
                    if (m) out.push({ title: m[1].trim(), at: m[2] })
                })
                n.watches = out
            }
        }
    }
    Timer { interval: 300000; running: true; repeat: true; triggeredOnStart: true; onTriggered: wl.running = true }
    FileView {
        path: Quickshell.env("HOME") + "/Martin/reminders.json"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: { try { n.reminders = JSON.parse(text()) } catch (e) { n.reminders = [] } }
    }
    readonly property var next: {
        now
        const hm = n.now.getHours() * 60 + n.now.getMinutes()
        const items = []
        watches.forEach(w => {
            const m = /^(\d\d):(\d\d)$/.exec(w.at)
            if (m) { const t = (+m[1]) * 60 + (+m[2]); if (t >= hm) items.push({ title: w.title, at: w.at, mins: t - hm, kind: "watch" }) }
        })
        ;(reminders || []).forEach(r => {
            const d = new Date(r.at || r.when || 0)
            if (!isNaN(d) && d > n.now && d - n.now < 864e5) items.push({ title: r.text || "Reminder", at: Qt.formatTime(d, "hh:mm"), mins: Math.round((d - n.now) / 60000), kind: "reminder" })
        })
        return items.sort((a, b) => a.mins - b.mins)
    }

    // ---- system: quiet unless it matters ----
    PwObjectTracker { objects: [Pipewire.defaultAudioSink] }
    readonly property var sink: Pipewire.defaultAudioSink
    readonly property real volume: sink && sink.audio ? sink.audio.volume : 0
    readonly property bool muted: sink && sink.audio ? sink.audio.muted : false
    function setVolume(v) { if (sink && sink.audio) sink.audio.volume = Math.max(0, Math.min(1, v)) }
    function toggleMute() { if (sink && sink.audio) sink.audio.muted = !sink.audio.muted }
    readonly property var battery: UPower.displayDevice
    readonly property real batteryPct: battery && battery.ready ? battery.percentage * (battery.percentage <= 1 ? 100 : 1) : -1
    readonly property bool charging: battery && battery.ready ? (battery.state === UPowerDeviceState.Charging || battery.state === UPowerDeviceState.FullyCharged) : true
    property bool online: true
    Process {
        id: nm
        command: ["nmcli", "-t", "-f", "CONNECTIVITY", "general"]
        stdout: StdioCollector { onStreamFinished: n.online = text.trim() === "full" }
    }
    Timer { interval: 15000; running: true; repeat: true; triggeredOnStart: true; onTriggered: nm.running = true }
    property real brightness: 1
    Process { id: brGet; command: ["sh", "-c", "brightnessctl -m | cut -d, -f4"]; stdout: StdioCollector { onStreamFinished: { const value = parseInt(text); if (isFinite(value)) n.brightness = Math.max(0, Math.min(1, value / 100)) } } }
    function setBrightness(v) { n.brightness = v; Quickshell.execDetached(["brightnessctl", "-q", "set", Math.round(Math.max(0.03, v) * 100) + "%"]) }
    Component.onCompleted: brGet.running = true

    // the one sentence the OS says about itself, or "" when all is well
    readonly property string ambient: {
        if (!online) return "You're offline. I'll keep working on what I can."
        if (batteryPct >= 0 && !charging && batteryPct <= 12) return "Battery at " + Math.round(batteryPct) + "%. Plug in soon."
        if (batteryPct >= 0 && !charging && batteryPct <= 20) return "Battery at " + Math.round(batteryPct) + "%."
        return ""
    }
}
