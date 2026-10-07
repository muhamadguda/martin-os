pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: catalog
    property var rows: []
    readonly property string root: Quickshell.env("MARTIN_ROOT") || Quickshell.env("HOME")+"/src/martin"
    Process {
        id: loader
        workingDirectory:catalog.root
        command:["python3","-m","martin.command_catalog","list"]
        running:true
        stdout:StdioCollector { onStreamFinished: { try { catalog.rows=JSON.parse(text) } catch(e) { console.warn("Command catalog:",e) } } }
    }
    Timer { interval:60000;running:true;repeat:true;onTriggered:if(!loader.running)loader.running=true }
    function normalize(s) { return String(s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu," ").trim() }
    function search(text) {
        const q=normalize(text).replace(/^(hey )?(martin )?(please )?(can you |could you |would you )?/,"").replace(/ please$/,"")
        if(!q)return []
        const words=q.split(/\s+/)
        return rows.map(row=> {
            const exact=row.names.indexOf(q)>=0
            const hay=normalize(row.names.join(" ")+" "+row.description)
            const score=exact ? 100 : hay.indexOf(q)>=0 ? 50 : words.every(w=>hay.indexOf(w)>=0) ? 20 : 0
            return {row:row,score:score}
        }).filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,12).map(x=>x.row)
    }
}
