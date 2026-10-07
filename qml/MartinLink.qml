// Live connection to the MARTIN daemon (ws://127.0.0.1:47800).
// Exposes state, audio level, captions and reply; send() issues commands.
import QtQuick
import QtWebSockets

Item {
    id: link

    // The launcher forwards MARTIN_WS as an argument; standalone QML keeps the live default.
    property url serverUrl: {
        var prefix = "--martin-ws="
        for (var i = 0; i < Qt.application.arguments.length; i++)
            if (Qt.application.arguments[i].startsWith(prefix)) return Qt.application.arguments[i].slice(prefix.length)
        return "ws://127.0.0.1:47800"
    }
    property var jobs: []
    property var tasks: []               // heartbeat alerts, one Island each (heartbeat.py)
    property var attention: ({ mode: "auto" })   // listening mode: auto | engaged | quiet (attention.py)
    signal routineResult(var result)
    signal delegationResult(var result)
    signal parameterCommandResult(var result)
    signal jobResult(var result)
    signal checkpointResult(var result)
    signal stateReceived()               // emitted after the whole snapshot is applied
    state: "offline"
    property real level: 0
    property string heard: ""
    property string partial: ""
    property string reply: ""
    property string activity: ""
    property bool wake: true
    property bool immersive: true
    property string presence: "island"     // "island" (capsule over the deck) or "stage" (fullscreen)
    property string presenceMode: "adaptive"
    property bool island: false            // an Island surface is up (the deck drops its caption)
    property string role: ""               // "island": announce ourselves to the daemon
    property var thoughts: []            // last few steps of the brain's work (live feed)
    property var artifact: null          // what's on stage next to the orb
    property var drive: null             // the app window MARTIN is driving (martin-ui), on stage right
    property int choice: -1              // option picked by voice
    signal pinRequested(string id)
    signal noticed(var notice)           // a small ambient card for the Island (ambient.py)
    property var upcoming: null          // next reminder within 30 min: {text, at (epoch s)}
    signal scrollRequested(int dir)
    property int spoken: -1              // characters of `reply` actually spoken so far (-1 = not tracking)
    property string name: "Martin"     // the active persona's name
    property string userName: ""       // what MARTIN calls you
    property string greeting: ""       // this session's opening line (phrases.py)
    property var lockLines: ({})       // lock-screen welcome lines: {short, long, late}
    property var realmColors: ({})
    property var voiceUnlock: ({})     // {configured, available, failures} (unlock.py)
    property string brain: "claude"
    property string entry: "morph"        // "morph" out of the desktop widget, or "drop" from the top
    property bool demo: false          // no daemon; states are driven by the caller
    property var docks: ({})           // widget orb positions, for the morph
    property bool docked: true         // false while the overlay holds the orb
    property string morphKind: ""      // which widget orb the overlay borrowed
    readonly property bool online: demo || sock.status === WebSocket.Open
    readonly property bool active: state === "listening" || state === "thinking" || state === "speaking"

    function send(obj) { if (online) sock.sendTextMessage(JSON.stringify(obj)) }
    function listen() { send({ cmd: "listen" }) }
    function cancel() { send({ cmd: "cancel" }) }
    function setOption(key, value) { send({ cmd: "set", key: key, value: value }) }
    function reportAnchor(a) { send(Object.assign({ cmd: "anchor" }, a)) }
    function setDocked(d, kind) { send({ cmd: "overlay", docked: d, kind: kind || "" }) }

    WebSocket {
        id: sock
        url: link.serverUrl
        active: !link.demo
        onStatusChanged: function() {
            if (link.demo) return
            if (sock.status === WebSocket.Open) {
                // (not link.send: `online` may not have caught up with the new status yet)
                if (link.role) sock.sendTextMessage(JSON.stringify({ cmd: "hello", role: link.role }))
                return
            }
            if (sock.status === WebSocket.Error || sock.status === WebSocket.Closed) {
                link.state = "offline"
                link.level = 0
                retry.restart()
            }
        }
        onTextMessageReceived: message => {
            var m
            try { m = JSON.parse(message) } catch (e) { return }
            if (m.type === "checkpoint_result") { link.checkpointResult(m); return }
            if(m.type === "routine_result"){link.routineResult(m);return}
            if(m.type === "delegation_result"){link.delegationResult(m);return}
            if(m.type === "parameter_command_result"){link.parameterCommandResult(m);return}
            if (m.type === "job_result") {
                link.jobResult(m)
                if (!m.ok) link.noticed({ kind: "job-ask", title: "Job action", body: "Not applied", sub: m.text || m.reason || "Please try again.", ttl: 10 })
                return
            }
            if (m.type === "jobs") { link.jobs = m.jobs || []; return }
            if (m.type === "tasks") { link.tasks = m.tasks || []; return }
            if (m.type === "level") { link.level = m.level; return }
            if (m.type === "partial") { link.partial = m.partial; return }
            if (m.type === "spoken") { link.spoken = m.chars; return }
            if (m.type === "reply") { link.reply = m.reply; return }   // grows while streaming
            if (m.type === "thought") {
                var t = link.thoughts.slice(-4); t.push({ kind: m.kind, text: m.text }); link.thoughts = t; return
            }
            if (m.type === "artifact") { link.artifact = m.artifact; link.choice = m.choice; return }
            if (m.type === "choice") { link.choice = m.choice; return }
            if (m.type === "pin") { link.pinRequested(m.id); return }
            if (m.type === "scroll") { link.scrollRequested(m.dir); return }
            if (m.type === "notice") { link.noticed(m); return }
            if (m.type === "activity") { link.activity = m.activity; return }
            if (m.type === "anchors") { link.docks = m.anchors || {}; return }
            if (m.type === "overlay") { link.docked = m.docked; link.morphKind = m.morphKind || ""; return }
            if (m.type === "state") {
                if (m.state === "listening" && link.state !== "listening") link.thoughts = []
                link.state = m.state
                link.level = m.level || 0
                link.heard = m.heard || ""
                link.partial = m.partial || ""
                link.reply = m.reply || ""
                link.activity = m.activity || ""
                link.wake = !!m.wake
                link.immersive = !!m.immersive
                link.presence = m.presence || "stage"
                link.presenceMode = m.presenceMode || "adaptive"
                link.island = !!m.island
                link.upcoming = m.upcoming || null
                link.name = m.name || "Martin"
                link.userName = m.user || ""
                link.greeting = m.greeting || ""
                link.lockLines = m.lockLines || {}
                link.realmColors = m.realmColors || {}
                link.voiceUnlock = m.voiceUnlock || {}
                link.artifact = m.artifact || null
                link.drive = m.drive || null
                link.choice = m.choice === undefined ? -1 : m.choice
                link.brain = m.brain || "claude"
                link.entry = m.entry || "morph"
                link.docks = m.anchors || {}
                link.docked = m.docked !== false
                link.morphKind = m.morphKind || ""
                link.jobs = m.jobs || []
                link.tasks = m.tasks || []
                link.attention = m.attention || { mode: "auto" }
                link.stateReceived()
            }
        }
    }
    // Reconnect with a short backoff while the daemon (re)starts.
    Timer { id: retry; interval: 2000; onTriggered: { sock.active = false; sock.active = true } }
}
