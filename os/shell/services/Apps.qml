pragma Singleton
// Apps are capabilities, not a menu: found by intent, ranked by how you use them.
import QtQuick
import Quickshell
import Quickshell.Io
import "SearchRank.js" as Rank

Singleton {
    id: a
    readonly property var all: DesktopEntries.applications.values.filter(e => !e.noDisplay).sort((x, y) => x.name.localeCompare(y.name))
    property var uses: ({})            // id -> count
    FileView {
        id: f
        path: Quickshell.env("HOME") + "/.config/martin/app-uses.json"
        onLoaded: { try { a.uses = JSON.parse(text()) } catch (e) { a.uses = {} } }
        onLoadFailed: a.uses = {}
    }
    function recordUse(e) {
        if (!e) return
        const u = Object.assign({}, uses); u[e.id] = (u[e.id] || 0) + 1; uses = u
        f.setText(JSON.stringify(uses))
    }
    function launch(e) {
        if (!e) return
        recordUse(e)
        // Give real apps their own systemd scope, so a shell restart preserves work.
        if(Quickshell.env("MARTIN_OS_TEST")==="1")e.execute()
        else Quickshell.execDetached(["uwsm","app","--",e.id.endsWith(".desktop") ? e.id : e.id+".desktop"])
    }
    readonly property var frequent: all.slice().sort((x, y) => (uses[y.id] || 0) - (uses[x.id] || 0)).slice(0, 8)
    function search(q) {
        q = Rank.query(q).replace(/^(open|launch|start)\s+/,"")
        if (!q) return []
        const sc = e => {
            const s=Rank.score(q,[e.name,e.genericName || ""].concat(e.keywords || []),e.comment || "")
            return s ? s + Math.min(2, (uses[e.id] || 0) / 20) : 0
        }
        return all.map(e => [sc(e), e]).filter(x => x[0] > 0).sort((x, y) => y[0] - x[0]).slice(0, 6).map(x => x[1])
    }
    function matchScore(entry,q) {return Rank.score(Rank.query(q).replace(/^(open|launch|start)\s+/,""),[entry.name,entry.genericName || ""].concat(entry.keywords || []),entry.comment || "") + Math.min(2,(uses[entry.id] || 0)/20)}
    function iconFor(appId) {
        const e = DesktopEntries.heuristicLookup(appId)
        return Quickshell.iconPath(e ? e.icon : appId, "application-x-executable")
    }
}
