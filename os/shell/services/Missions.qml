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
    property string loadError:""
    property var meta: ({})          // name -> { goal, created, color }
    FileView {
        id: file
        path: Quickshell.env("HOME") + "/.config/martin/missions.json"
        watchChanges:true
        onFileChanged:missionReload.restart()
        onLoaded: { try { const value=JSON.parse(text());if(!value || typeof value!=="object" || Array.isArray(value))throw new Error("Invalid mission data");m.meta=value;m.loadError="" } catch (e) { m.loadError="Mission data could not be read. Your last saved missions remain available." } }
        onLoadFailed: m.loadError="Mission data is unavailable. Your last saved missions remain available."
    }
    Timer {id:missionReload;interval:120;onTriggered:file.reload()}
    function save() { file.setText(JSON.stringify(meta, null, 1)) }
    function refresh() { file.reload() }

    readonly property var current: Hyprland.focusedWorkspace
    readonly property string currentName: current ? label(current) : "Home"
    // every workspace that is a mission (named) or holds windows, in creation order
    // (named workspaces get negative ids from Hyprland; special ones are scratch areas)
    readonly property var list: {
        const live = Hyprland.workspaces.values.filter(w => !String(w.name || "").startsWith("special:"))
        if(!live.some(w=>w.id===1))live.unshift({id:1,name:"1"})
        // Hyprland removes empty, inactive workspaces; their saved goals remain reachable.
        const saved = Object.keys(meta).filter(name => !live.some(w => label(w) === name))
            .map(name => ({ id: 0, name: name }))
        return live.concat(saved).sort((a, b) => {
            if (a.id > 0 && b.id > 0) return a.id - b.id
            if (a.id > 0) return -1
            if (b.id > 0) return 1
            return ((meta[label(a)] || {}).created || 0) - ((meta[label(b)] || {}).created || 0)
        })
    }
    function preview(limit) {
        const shown = list.slice(0, limit)
        if (current && !shown.some(w => w.name === current.name) && !String(current.name).startsWith("special:"))
            shown[shown.length ? shown.length - 1 : 0] = current
        return shown
    }
    function selector(w) { return /^\d+$/.test(w.name) ? String(w.id) : "name:" + w.name }
    function address(t) { return "address:0x" + String(t.address).replace(/^0x/, "") }
    function validName(name) { return !!name && !/^\d+$/.test(name) && !/^special(?::|$)/.test(name) && !/[\n\r,;]/.test(name) }

    function label(w) {
        if (!w) return "Home"
        const n = String(w.name || "")
        return /^\d+$/.test(n) ? (w.id === 1 ? "Home" : "Space " + n) : n
    }
    function windowsOf(w) {
        return Hyprland.toplevels.values.filter(t => t.workspace && w && (w.id !== 0 && t.workspace.id === w.id))
    }
    function folderOf(w) {const e=meta[label(w)];return e && typeof e.folder==="string" ? e.folder : ""}
    function setFolder(w,path) {if(!w)return false;const name=label(w),mm=Object.assign({},meta);mm[name]=Object.assign({},mm[name] || {},{folder:path,created:(mm[name] || {}).created || Date.now()});meta=mm;save();return true}
    function goalOf(w) { const e = meta[label(w)]; return e ? e.goal || "" : "" }
    function go(w) { if (w) Hyprland.dispatch("workspace " + selector(w)) }
    function resume(w) { if(w)WindowMode.continueMission(w) }
    function begin(name, goal) {
        name = String(name || "").trim()
        if (!validName(name)) return false
        const mm = Object.assign({}, meta)
        mm[name] = Object.assign({},mm[name] || {},{ goal: goal || (mm[name] || {}).goal || "", created: (mm[name] || {}).created || Date.now() })
        meta = mm
        save()
        Hyprland.dispatch("workspace name:" + name)
        return true
    }
    function update(w, name, goal) {
        name=String(name || "").trim()
        if(!w || !validName(name))return false
        const old=label(w)
        if(w.id===1 && name!==old)return false
        if(name!==old && list.some(other=>label(other)===name))return false
        const mm=Object.assign({},meta)
        mm[name]=Object.assign({},mm[old] || {},{goal:String(goal || "").trim(),created:(mm[old] || {}).created || Date.now()})
        if(name!==old){delete mm[old];WindowMode.renameMission(old,name)}
        meta=mm;save()
        if(name!==old && w.id!==0)Hyprland.dispatch("renameworkspace "+w.id+" "+name)
        return true
    }
    function rename(w, name) { return update(w,name,goalOf(w)) }
    function end(w) {           // close the mission: its windows go home, the name is forgotten
        if (!w || w.id === 1) return
        windowsOf(w).forEach(t => Hyprland.dispatch("movetoworkspacesilent 1," + address(t)))
        WindowMode.forgetMission(label(w))
        const mm = Object.assign({}, meta); delete mm[label(w)]; meta = mm; save()
        Hyprland.dispatch("workspace 1")
    }
    function moveHere(toplevel) { if (toplevel && current) Hyprland.dispatch("movetoworkspacesilent " + selector(current) + "," + address(toplevel)) }
}
