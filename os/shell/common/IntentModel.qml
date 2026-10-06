// What one line can do, for every realm: ask MARTIN, open an app, go to / begin a mission,
// or run a command. Each realm draws it its own way; the behaviour is the same everywhere.
import QtQuick
import Quickshell
import "../services"

QtObject {
    id: im
    property var shell
    property string text: ""
    readonly property string q: text.trim()
    readonly property bool question: /\?$/.test(q) || q.split(/\s+/).length >= 4
        || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e|play|write|draft|research|plan|book)\b/i.test(q)
    readonly property var commands: [
        { kind: "cmd", title: "Lock", sub: "Lock the screen", glyph: "\u{F033E}", run: () => im.shell.lock() },
        { kind: "cmd", title: "Quiet mode", sub: "Martin won't speak up", glyph: "\u{F075F}", run: () => Brain.setMode("quiet") },
        { kind: "cmd", title: "Listening mode", sub: "Keep listening after each reply", glyph: "\u{F036C}", run: () => Brain.setMode("engaged") },
        { kind: "cmd", title: "Auto mode", sub: "Martin decides when to listen", glyph: "\u{F0E09}", run: () => Brain.setMode("auto") },
        { kind: "cmd", title: "Change realm", sub: "Halo · Monolith · Solace · Vanguard", glyph: "\u{F0E09}", run: () => im.shell.openPicker() },
        { kind: "cmd", title: "Missions", sub: "See every mission", glyph: "\u{F0570}", run: () => im.shell.openMissions() },
        { kind: "cmd", title: "Now", sub: "Today, what's next, controls", glyph: "\u{F0954}", run: () => im.shell.openNow() },
        { kind: "cmd", title: "Sleep", sub: "Suspend", glyph: "\u{F0904}", run: () => Quickshell.execDetached(["systemctl", "suspend"]) },
        { kind: "cmd", title: "Log out", sub: "End the session", glyph: "\u{F0425}", run: () => Quickshell.execDetached(["hyprctl", "dispatch", "exit"]) }]
    readonly property var items: {
        const out = []
        if (!q) return out
        const ql = q.toLowerCase()
        const apps = Apps.search(q)
        const ms = Missions.list.filter(w => Missions.label(w).toLowerCase().indexOf(ql) >= 0)
        const cmds = commands.filter(c => c.title.toLowerCase().indexOf(ql) >= 0)
        const ask = { kind: "ask", title: q, sub: "Ask " + Brain.name + (Brain.online ? "" : " (resting)"), glyph: "\u{F0B79}" }
        const lead = question || (!apps.length && !ms.length && !cmds.length)
        if (lead) out.push(ask)
        apps.forEach(e => out.push({ kind: "app", title: e.name, sub: e.genericName || e.comment || "Open", icon: Quickshell.iconPath(e.icon, "application-x-executable"), entry: e }))
        ms.forEach(w => out.push({ kind: "mission", title: Missions.label(w), sub: "Go to mission · " + Missions.windowsOf(w).length + " windows", glyph: "\u{F0570}", ws: w }))
        cmds.forEach(c => out.push(c))
        out.push({ kind: "begin", title: "Start mission “" + q + "”", sub: "A fresh space; " + Brain.name + " can set it up", glyph: "\u{F0415}" })
        if (!lead) out.push(ask)
        return out
    }
    function run(it) {
        if (!it) return
        if (it.kind === "app") { shell.sound("launch"); Apps.launch(it.entry) }
        else if (it.kind === "ask") { shell.sound("ask"); Brain.ask(it.title) }
        else if (it.kind === "mission") { shell.sound("focus"); Missions.go(it.ws) }
        else if (it.kind === "begin") { shell.sound("launch"); Missions.begin(q, q) }
        else if (it.kind === "cmd") { shell.sound("press"); it.run() }
        text = ""
    }
}
