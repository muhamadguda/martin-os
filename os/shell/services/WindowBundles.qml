pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id:store
    property var items:[]
    property var clients:[]
    property var monitors:[]
    property string version:"missing"
    property string message:""
    property bool watching:false
    readonly property bool busy:(worker.running && pendingAction!=="list") || queued!==null
    readonly property bool loading:worker.running
    property var queued:null
    property string payload:""
    property string pendingAction:"list"
    signal saved(string id)
    function request(value) {
        if(worker.running){if((value.action || "list")!=="list" && pendingAction==="list")queued=value;return}
        pendingAction=value.action || "list"
        payload=JSON.stringify(Object.assign({version:version},value))
        if(pendingAction!=="list")WindowMode.bundleBusy=true
        worker.stdinEnabled=true;worker.running=true
    }
    function refresh(){request({action:"list"})}
    function memberKey(client){return client.address+":"+client.pid+":"+client.initialClass}
    Process {
        id:worker
        command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.window_bundles"]
        onStarted:{write(store.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished: {
            try {
                const reply=JSON.parse(text)
                if(reply.items!==undefined){if(JSON.stringify(store.items)!==JSON.stringify(reply.items))store.items=reply.items;if(JSON.stringify(store.clients)!==JSON.stringify(reply.clients))store.clients=reply.clients;if(JSON.stringify(store.monitors)!==JSON.stringify(reply.monitors))store.monitors=reply.monitors;store.version=reply.version}
                if(reply.windowSettings){WindowMode.styles=reply.windowSettings.missions || {};WindowMode.minimized=reply.windowSettings.minimized || {};WindowMode.maximized=reply.windowSettings.maximized || {};reply.clients.forEach(c=>{WindowMode.placed["address:"+c.address]=Missions.label(c.workspace)})}
                if(store.pendingAction!=="list" || !reply.ok)store.message=reply.text || ""
                if(reply.ok && store.pendingAction==="save")store.saved(reply.savedId || "")
            } catch(e) {store.message="The bundle response could not be read."}
        }}
        onExited:{WindowMode.bundleBusy=false;WindowMode.refresh();if(store.queued!==null){const next=store.queued;store.queued=null;Qt.callLater(()=>store.request(next))}}
    }
    Timer {interval:1200;repeat:true;running:store.watching;onTriggered:store.refresh()}
}
