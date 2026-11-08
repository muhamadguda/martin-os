pragma Singleton
// The stream: what MARTIN and your agents did today, in plain sentences, live from
// ~/Martin/logs/<today>.jsonl. Talk turns, jobs started and finished, things he made,
// heads-ups and the permissions he asked for. (Noise like token usage is dropped.)
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: s
    property var events: []          // newest last: { ts, kind, title, body, ref }
    property var latest: null         // the newest event (for toasts)
    readonly property string day: Qt.formatDate(clock.now, "yyyy-MM-dd")
    QtObject { id: clock; property date now: new Date() }
    Timer { interval: 60000; running: true; repeat: true; onTriggered: clock.now = new Date() }

    FileView {
        id: log
        path: Quickshell.env("HOME") + "/Martin/logs/" + s.day + ".jsonl"
        watchChanges: true
        onFileChanged: reload()
        onLoaded: s.parse(text())
    }
    function time(ts) { return String(ts || "").slice(11, 16) }
    function parse(txt) {
        const out = []
        const lines = txt.split("\n")
        for (let i = Math.max(0, lines.length - 400); i < lines.length; i++) {
            const l = lines[i]
            if (!l) continue
            let e
            try { e = JSON.parse(l) } catch (x) { continue }
            if (!e || typeof e !== "object" || Array.isArray(e)) continue
            const ev = e.event
            if (!ev && e.heard !== undefined) {
                out.push({ ts: e.ts, kind: "talk", title: e.heard, body: e.reply || "", ref: e.source || "voice" })
            } else if (ev === "job-start" && e.kind !== "check") {
                out.push({ ts: e.ts, kind: "job", title: e.title, body: "Started", ref: e.id })
            } else if (ev === "job-done" && !/^Check/.test(e.title || "")) {
                out.push({ ts: e.ts, kind: "done", title: e.title, body: "Done in " + Math.round((e.secs || 0) / 6) / 10 + " min", ref: e.id })
            } else if (ev === "job-failed") {
                out.push({ ts: e.ts, kind: "fail", title: e.title, body: "Didn't finish", ref: e.id })
            } else if (ev === "artifact") {
                out.push({ ts: e.ts, kind: "made", title: e.title, body: "Made for you", ref: e.id })
            } else if (ev === "heartbeat-alert") {
                out.push({ ts: e.ts, kind: "alert", title: e.title, body: "Heads-up", ref: e.key })
            } else if (ev === "confirm-asked") {
                out.push({ ts: e.ts, kind: "ask", title: e.desc || "Permission", body: "Asked you first", ref: "" })
            }
        }
        const prev = events.length ? events[events.length - 1] : null
        events = out.slice(-80).map(e => Object.assign({}, e, {
            ts: String(e.ts || ""), title: String(e.title || "Update"),
            body: String(e.body || ""), ref: String(e.ref || "")
        }))
        const last = events.length ? events[events.length - 1] : null
        if (last && prev && (last.ts !== prev.ts || last.title !== prev.title)) latest = last
    }
}
