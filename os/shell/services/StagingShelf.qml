pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:store
    property var items:[]
    property var groups:[]
    property string version:"missing"
    property var controlGeometry: ({})
    property bool rail:true
    property bool watching:false
    property string message:""
    property string payload:""
    property string action:"list"
    property var queued:[]
    readonly property bool busy:(worker.running && action!=="list") || queued.length>0
    readonly property bool loading:worker.running
    function request(value){if(worker.running){if((value.action || "list")!=="list" && queued.length<10)queued=queued.concat([value]);return}action=value.action || "list";payload=JSON.stringify(Object.assign({},value,{version:version}));worker.stdinEnabled=true;worker.running=true}
    function refresh(){request({action:"list"})}
    function stage(urls,group){request({action:"stage",urls:urls.map(url=>String(url)),group:group || "inbox"})}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.staging_shelf"]
        onStarted:{write(store.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try {const reply=JSON.parse(text);if(reply.items!==undefined){if(JSON.stringify(store.items)!==JSON.stringify(reply.items))store.items=reply.items;if(JSON.stringify(store.groups)!==JSON.stringify(reply.groups))store.groups=reply.groups;store.rail=reply.rail;store.version=reply.version}if(store.action!=="list" || !reply.ok)store.message=reply.text || ""}catch(e){store.message="Shelf response could not be read."}}}
        onExited:{if(store.queued.length){const next=store.queued[0];store.queued=store.queued.slice(1);Qt.callLater(()=>store.request(next))}}
    }
    Timer {interval:2000;repeat:true;running:store.watching;onTriggered:store.refresh()}
    Component.onCompleted:refresh()
}
