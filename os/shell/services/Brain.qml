pragma Singleton
// MARTIN, for every surface: his live state, his words, his jobs, and how to ask him.
import QtQuick
import Quickshell
import ".."
import "../common"

Singleton {
    id: b
    property alias link: ml
    MartinLink {
        id: ml
        serverUrl: Quickshell.env("MARTIN_WS") || "ws://127.0.0.1:47800"
    }
    Connections {
        target: Theme
        function onCChanged() { ml.send({ cmd: "theme_changed" }) }
    }
    readonly property bool online: ml.online
    readonly property string state: ml.online ? ml.state : "offline"
    readonly property bool live: ["listening", "thinking", "speaking"].indexOf(state) >= 0
    readonly property string name: ml.name || "Martin"
    readonly property var jobs: (ml.jobs || []).filter(j => j.status === "running" || j.status === "queued" || (j.pending || []).length)
    readonly property var waiting: (ml.jobs || []).filter(j => (j.pending || []).length > 0)
    readonly property string mode: ml.attention ? (ml.attention.mode || "auto") : "auto"
    // what he is saying / doing right now, as one line
    readonly property string line: {
        if (!ml.online) return "Martin is reconnecting. Your apps still work."
        if (state === "listening") return ml.partial ? "“" + ml.partial + "”" : "Listening…"
        if (state === "thinking") return ml.activity || "Thinking…"
        if (state === "speaking") return ml.spoken >= 0 ? ml.reply.slice(0, ml.spoken) : ml.reply
        return ""
    }
    function ask(text) { if (text) ml.send({ cmd: "ask", text: text, speak: true }) }
    property string testGesture:""
    property var testOrb:({})
    property int stopRequests:0
    property int voiceRequests:0
    function listen() { voiceRequests++; ml.listen() }
    function cancel() { stopRequests++; ml.send({ cmd: "cancel" }) }
    function setMode(m) { ml.send({ cmd: "attention", mode: m }) }
    function approve(job, yes) { ml.send({ cmd: "job", action: yes ? "approve" : "deny", ref: job.id }) }
    function showArtifact(id) { ml.send({ cmd: "artifact", id: id }) }
}
