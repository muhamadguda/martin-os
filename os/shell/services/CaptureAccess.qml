pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:access
    property var controlGeometry:({})
    property var streams:[]
    property bool available:false
    property bool checked:false
    property string message:"Checking capture access…"
    property int observedAt:0
    function refresh(){if(!worker.running)worker.running=true}
    Timer {interval:2500;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")!=="1";triggeredOnStart:true;onTriggered:access.refresh()}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.capture_access"]
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);access.available=!!r.ok;access.streams=r.streams || [];access.message=r.text || "Capture status unavailable.";access.checked=true;access.observedAt=Date.now()/1000}catch(e){access.available=false;access.streams=[];access.checked=true;access.message="Capture status unavailable. Refresh to inspect access."}}}
        onExited:(code,status)=>{if(code!==0){access.available=false;access.streams=[];access.checked=true;access.message="Capture status unavailable. Refresh to inspect access."}}
    }
}
