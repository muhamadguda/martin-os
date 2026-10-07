pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
Singleton {
    id:store
    property var items:[]
    property var clients:[]
    property string version:"missing"
    property string message:""
    property string payload:""
    property string action:"list"
    property var queued:null
    property var testPoints:[]
    property bool watching:false
    readonly property bool busy:(worker.running && action!=="list") || queued!==null
    readonly property bool loading:worker.running
    signal saved(string id)
    function key(c){return c ? c.address+":"+c.pid+":"+c.initialClass : ""}
    function owner(c){return items.find(item=>key(item.member)===key(c))}
    function isPocket(address){return items.some(item=>item.member && "address:"+item.member.address===address && WindowMode.clients.some(c=>key(c)===key(item.member)))}
    function request(value){if(worker.running){if((value.action || "list")!=="list" && action==="list")queued=value;return}action=value.action || "list";payload=JSON.stringify(Object.assign({version:version},value));if(action!=="list")WindowMode.bundleBusy=true;worker.stdinEnabled=true;worker.running=true}
    function refresh(){request({action:"list"})}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.app_pockets"]
        onStarted:{write(store.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try {const reply=JSON.parse(text);if(reply.items!==undefined){if(JSON.stringify(reply.items)!==JSON.stringify(store.items))store.items=reply.items;if(JSON.stringify(reply.clients)!==JSON.stringify(store.clients))store.clients=reply.clients;store.version=reply.version}if(store.action!=="list" || !reply.ok)store.message=reply.text || "";if(reply.ok && store.action==="save")store.saved(reply.savedId)}catch(e){store.message="The pocket response could not be read."}}}
        onExited:{WindowMode.bundleBusy=false;WindowMode.refresh();if(store.queued!==null){const next=store.queued;store.queued=null;Qt.callLater(()=>store.request(next))}}
    }
    Timer {id:refreshSoon;interval:250;onTriggered:store.refresh()}
    Connections {target:Hyprland.toplevels;function onValuesChanged(){refreshSoon.restart()}}
    Timer {interval:15000;repeat:true;running:store.items.length>0 || store.watching;onTriggered:store.refresh()}
    Component.onCompleted:refresh()
}
