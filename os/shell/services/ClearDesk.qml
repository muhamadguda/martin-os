pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id:view
    property bool active:false
    property var members:[]
    property string current:""
    property string title:""
    property string screen:""
    property string message:""
    property string payload:""
    property string action:"list"
    property var queued:null
    property var testPoints:({})
    readonly property bool busy:worker.running && action!=="list"
    readonly property string currentTitle:(members.find(m=>m.identity.address===current) || {}).title || title
    function request(value){if(worker.running){if((value.action || "list")!=="list")queued=value;return}action=value.action || "list";payload=JSON.stringify(value);worker.stdinEnabled=true;worker.running=true}
    function start(window){const c=window ? WindowMode.clients.find(c=>"address:"+c.address===Missions.address(window)) : null;request(c ? {action:"start",member:{address:c.address,pid:c.pid,initialClass:c.initialClass}} : {action:"start"})}
    Process {
        id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.clear_desk"]
        onStarted:{write(view.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try {const reply=JSON.parse(text);if(reply.ok){view.active=reply.active;view.members=reply.members;view.current=reply.current;view.title=reply.title;view.screen=reply.screen}if(view.action!=="list" || !reply.ok)view.message=reply.text || ""}catch(e){view.message="The desk-view response could not be read."}}}
        onExited:{if(view.queued!==null){const next=view.queued;view.queued=null;Qt.callLater(()=>view.request(next))}else if(view.action!=="list")refreshSoon.restart()}
    }
    Timer {id:refreshSoon;interval:150;onTriggered:view.request({action:"list"})}
    Timer {interval:1500;repeat:true;running:view.active;onTriggered:view.request({action:"list"})}
    Component.onCompleted:request({action:"list"})
    onMessageChanged:if(message!=="")messageTimeout.restart()
    onActiveChanged:if(!active)messageTimeout.restart()
    Timer {id:messageTimeout;interval:8000;onTriggered:if(!view.active)view.message=""}
}
