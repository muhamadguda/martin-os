pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import "SearchRank.js" as Rank

Singleton {
    id: catalog
    property var rows: []
    property string requestId: ""
    property var result: null
    property bool finishing: false
    readonly property bool executing: runner.running || finishing
    signal completed(string request, var result)
    function execute(row) {
        if (!row || executing) return ""
        requestId = Date.now().toString() + "-" + Math.random().toString(36).slice(2)
        result = null
        runner.command = ["env", "PYTHONPATH=" + root, "python3", "-m", "martin.command_catalog", "run-report", row.id]
        runner.running = true
        return requestId
    }
    Process {
        id: runner
        workingDirectory:catalog.root
        stdout:StdioCollector { onStreamFinished: { try { catalog.result=JSON.parse(text) } catch(error) { catalog.result={ok:false,state:"failed",text:"No action result was received."} } } }
        onExited: {
            const request = catalog.requestId
            catalog.finishing = true
            Qt.callLater(() => {
                const result = catalog.result || {ok:false,state:"failed",text:"The action could not be started."}
                catalog.finishing = false
                catalog.completed(request, result)
            })
        }
    }
    readonly property string root: Quickshell.env("MARTIN_ROOT") || Quickshell.env("HOME")+"/src/martin"
    Process {
        id: loader
        workingDirectory:catalog.root
        command:["python3","-m","martin.command_catalog","list"]
        running:true
        stdout:StdioCollector { onStreamFinished: { try { catalog.rows=JSON.parse(text) } catch(e) { console.warn("Command catalog:",e) } } }
    }
    Timer { interval:60000;running:true;repeat:true;onTriggered:if(!loader.running)loader.running=true }
    function refresh() { if(!loader.running)loader.running=true }
    function normalize(s) { return Rank.normalize(s) }
    function search(text) {
        const q=Rank.query(text)
        if(!q)return []
        return rows.map(row=> {
            const score=Rank.score(q,[row.title].concat(row.names || []),row.description)
            return {row:row,score:score}
        }).filter(x=>x.score>0).sort((a,b)=>b.score-a.score).slice(0,12).map(x=>x.row)
    }
}
