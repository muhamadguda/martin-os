pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:search
    signal resultsUpdating()
    signal resultsUpdated()
    property string query:""
    property string startedQuery:""
    property var items:[]
    property string status:""
    property var response:null
    property bool finishing:false
    readonly property bool busy:reader.running || finishing || debounce.running
    onQueryChanged:{items=[];status=query.trim().length<2 ? "Type two characters to search the local index." : "Searching the local index…";debounce.restart()}
    Timer {id:debounce;interval:220;onTriggered:search.start()}
    function start(){
        if(reader.running || finishing)return
        if(query.trim().length<2){items=[];return}
        startedQuery=query;response=null
        reader.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.resource_search","search",query]
        reader.running=true
    }
    Process {
        id:reader
        stdout:StdioCollector {onStreamFinished:{try{search.response=JSON.parse(text)}catch(e){search.response={ok:false,status:"Local search could not be read.",items:[]}}}}
        onExited:{search.finishing=true;Qt.callLater(()=>{
            if(search.query===search.startedQuery){const result=search.response || {items:[],status:"Local search is unavailable."};search.resultsUpdating();search.items=result.items || [];search.status=result.status || "";search.resultsUpdated()}
            search.finishing=false;if(search.query!==search.startedQuery && !debounce.running)search.start()
        })}
    }
}
