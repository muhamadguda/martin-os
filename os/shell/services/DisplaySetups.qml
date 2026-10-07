pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:store
    property var items:[]
    property var monitors:[]
    property var pending:({})
    property bool automatic:false
    property string version:"missing"
    property string topology:""
    property string message:""
    property string payload:""
    property string action:"list"
    property var queued:null
    property bool watching:false
    readonly property bool busy:(worker.running && action!=="list") || queued!==null
    readonly property bool loading:worker.running
    property var outputNames:Quickshell.screens.map(s=>s.name).sort()
    property bool initialized:false
    onOutputNamesChanged:if(initialized)hotplugSoon.restart()
    function request(value){if(worker.running){if((value.action || "list")!=="list" && action==="list")queued=value;return}action=value.action || "list";payload=JSON.stringify(Object.assign({version:version},value));if(action!=="list")WindowMode.bundleBusy=true;worker.stdinEnabled=true;worker.running=true}
    function refresh(){request({action:"list"})}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.display_setups"]
        onStarted:{write(store.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try {const reply=JSON.parse(text);if(reply.items!==undefined){store.items=reply.items;store.monitors=reply.monitors;store.pending=reply.pending;store.automatic=reply.automatic;store.version=reply.version;store.topology=reply.topology}if(store.action!=="list" || !reply.ok || reply.pending && reply.pending.error)store.message=reply.text || ""}catch(e){store.message="Display setup response could not be read."}}}
        onExited:{WindowMode.bundleBusy=false;WindowMode.refresh();if(store.queued!==null){const next=store.queued;store.queued=null;Qt.callLater(()=>store.request(next))}}
    }
    Timer {id:hotplugSoon;interval:1500;onTriggered:{if(store.automatic && !store.pending.active)store.request({action:"hotplug"});else store.refresh()}}
    Timer {interval:1000;repeat:true;running:store.watching || !!store.pending.active;onTriggered:store.refresh()}
    Component.onCompleted:{initialized=true;refresh()}
}
