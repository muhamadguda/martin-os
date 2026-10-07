pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:store
    property var items:[]
    property string version:"missing"
    property string error:""
    function refresh(){if(!reader.running)reader.running=true}
    Process {id:reader;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.routines","list"];running:true
        stdout:StdioCollector {onStreamFinished:{try{const reply=JSON.parse(text);if(reply.ok){store.items=reply.items;store.version=reply.version;store.error=""}else store.error=reply.text}catch(e){store.error="Saved routines could not be read."}}}
    }
    FileView {printErrors:false;blockLoading:false;path:Quickshell.env("HOME")+"/.config/martin/routines.json";watchChanges:true;onFileChanged:reloadDelay.restart()}
    Timer {id:reloadDelay;interval:150;onTriggered:store.refresh()}
    Timer {interval:60000;running:true;repeat:true;onTriggered:store.refresh()}
}
