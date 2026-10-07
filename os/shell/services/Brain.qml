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
    readonly property var recentJobs: ml.jobs || []
    readonly property var decisions: waiting.reduce((all, job) => all.concat((job.pending || []).map(item => ({job:job, item:item}))), [])
    property string jobActionMessage: ""
    Connections { target: ml; function onJobResult(result) { b.jobActionMessage = result.text || result.reason || "" } }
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
    signal voiceUnavailable()
    signal fileDropped(string url)
    function listen() { voiceRequests++; if (!online) { voiceUnavailable(); return } ml.listen() }
    function cancel() { stopRequests++; ml.send({ cmd: "cancel" }) }
    function setMode(m) { ml.send({ cmd: "attention", mode: m }) }
    function approve(job, yes, item) {
        const options = (job.pending || []).filter(p => p.kind === "approval" && (!item || p.id === item.id))
        if (options.length !== 1 || !online) { jobActionMessage = "Select one pending approval while Martin is online."; return false }
        ml.send({ cmd: "job", action: yes ? "approve" : "deny", ref: job.id, item: options[0].id })
        return true
    }
    function stopJob(job) { if (online) ml.send({ cmd: "job", action: "cancel", ref: job.id }) }
    function answerJob(job, item, text) { if (online && text.trim()) ml.send({ cmd:"job", action:"tell", ref:job.id, item:item.id, text:text.trim() }) }

    function showArtifact(id) { ml.send({ cmd: "artifact", id: id }) }
}
