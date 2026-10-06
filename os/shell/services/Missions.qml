pragma Singleton
// Missions: you work on goals, not apps. A mission is a named Hyprland workspace plus what
// MARTIN knows about it (the goal, when it began, jobs he runs for it), kept in
// ~/.config/martin/missions.json. Switching a mission swaps the whole workspace.
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland

Singleton {
    id: m
    property var meta: ({})          // name -> { goal, created, color }
    FileView {
        id: file
        path: Quickshell.env("HOME") + "/.config/martin/missions.json"
        onLoaded: { try { m.meta = JSON.parse(text()) } catch (e) { m.meta = {} } }
        onLoadFailed: m.meta = {}
    }
    function save() { file.setText(JSON.stringify(meta, null, 1)) }

    readonly property var current: Hyprland.focusedWorkspace
    readonly property string currentName: current ? label(current) : "Home"
    // every workspace that is a mission (named) or holds windows, in creation order
    // (named workspaces get negative ids from Hyprland; special ones are scratch areas)
    readonly property var list: Hyprland.workspaces.values
        .filter(w => !String(w.name || "").startsWith("special"))
        .sort((a, b) => {
            const ra = a.id > 0 ? a.id : 1000 + ((meta[label(a)] || {}).created || 0) / 1e12
            const rb = b.id > 0 ? b.id : 1000 + ((meta[label(b)] || {}).created || 0) / 1e12
            return ra - rb
        })

    function label(w) {
        if (!w) return "Home"
        const n = String(w.name || "")
        return /^\d+$/.test(n) ? (w.id === 1 ? "Home" : "Space " + n) : n
    }
    function windowsOf(w) {
        return Hyprland.toplevels.values.filter(t => t.workspace && w && t.workspace.id === w.id)
    }
    function goalOf(w) { const e = meta[label(w)]; return e ? e.goal || "" : "" }
    function go(w) { if (w) Hyprland.dispatch("workspace " + (/^\d+$/.test(w.name) ? w.id : "name:" + w.name)) }
    function begin(name, goal) {
        name = String(name || "").trim()
        if (!name) return
        const mm = Object.assign({}, meta)
        mm[name] = { goal: goal || "", created: Date.now() }
        meta = mm
        save()
        Hyprland.dispatch("workspace name:" + name)
    }
    function rename(w, name) {
        if (!w || !name) return
        const old = label(w), mm = Object.assign({}, meta)
        if (mm[old]) { mm[name] = mm[old]; delete mm[old] }
        meta = mm; save()
        Hyprland.dispatch("renameworkspace " + w.id + " " + name)
    }
    function end(w) {           // close the mission: its windows go home, the name is forgotten
        if (!w) return
        windowsOf(w).forEach(t => Hyprland.dispatch("movetoworkspacesilent 1,address:0x" + t.address))
        const mm = Object.assign({}, meta); delete mm[label(w)]; meta = mm; save()
        Hyprland.dispatch("workspace 1")
    }
    function moveHere(toplevel) { if (toplevel && current) Hyprland.dispatch("movetoworkspacesilent " + current.id + ",address:0x" + toplevel.address) }
}
