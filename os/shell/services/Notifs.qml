pragma Singleton
// App notifications retain their actual action objects only while the sender's notice is live.
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Notifications

Singleton {
    id:ns
    property var latest:null
    property var records:[]
    property var live:({})
    property var deadlines:({})
    property var updating:({})
    property bool loaded:false
    property bool quiet:false
    property string receipt:""
    property var cleared:[]
    property int revision:0
    property int writtenRevision:0
    property string payload:""
    readonly property var activeRecords:records.filter(row=>row.active)
    function actionsFor(key) {
        const notice=live[key]
        return notice ? notice.actions.map(action=>({id:action.identifier,text:action.text})) : []
    }
    function invoke(key,id) {
        const notice=live[key],action=notice ? notice.actions.find(a=>a.identifier===id) : null
        if(!action){receipt="That app no longer offers this action.";return false}
        action.invoke();receipt="Sent to the app.";return true
    }
    function dismiss(key) {const notice=live[key];if(notice)notice.dismiss()}
    function close(key) {
        const next=Object.assign({},live);delete next[key];live=next
        const times=Object.assign({},deadlines);delete times[key];deadlines=times
        records=records.map(row=>row.key===key ? Object.assign({},row,{active:false}) : row)
        changed()
    }
    function scheduleUpdate(key,notice) {
        if(updating[key])return
        updating[key]=true
        Qt.callLater(()=>{delete ns.updating[key];if(ns.live[key]===notice)ns.receive(notice)})
    }
    function receive(notice) {
        notice.tracked=true
        const existing=Object.keys(live).find(key=>live[key]===notice)
        const restored=notice.lastGeneration ? records.slice().reverse().find(row=>row.noticeId===notice.id && row.app===(notice.appName || "Application") && row.wasActive) : null
        const key=existing || (restored ? restored.key : Date.now()+"-"+Math.random().toString(36).slice(2))
        const previous=records.find(row=>row.key===key)
        const row={key:key,noticeId:notice.id,created:!existing && notice.lastGeneration && previous ? previous.created : Date.now()/1000,app:notice.appName || "Application",appKey:notice.desktopEntry || notice.appName || "Application",title:notice.summary,body:notice.body || "",icon:notice.appIcon || "",active:true,urgency:notice.urgency}
        if(!existing) {
            notice.closed.connect(()=>ns.close(key));
            [notice.summaryChanged,notice.bodyChanged,notice.actionsChanged,notice.appNameChanged,notice.appIconChanged,notice.expireTimeoutChanged,notice.urgencyChanged,notice.transientChanged].forEach(signal=>signal.connect(()=>ns.scheduleUpdate(key,notice)))
        }
        const next=Object.assign({},live);next[key]=notice;live=next
        const times=Object.assign({},deadlines)
        // Installed Quickshell 0.3.1 forwards the protocol milliseconds unchanged.
        const milliseconds=notice.expireTimeout<0 ? (notice.urgency===NotificationUrgency.Critical ? 0 : 8000) : notice.expireTimeout
        if(milliseconds>0)times[key]=Date.now()+milliseconds;else delete times[key]
        deadlines=times
        if(!notice.transient) {records=records.filter(item=>item.key!==key).concat([row]).slice(-100);changed()}
        else if(previous) {records=records.filter(item=>item.key!==key);changed()}
        if(existing || !notice.lastGeneration)latest=Object.assign({},row,{ts:new Date().toISOString(),kind:"notify"})
    }
    Timer {interval:400;running:true;repeat:true;onTriggered:Object.keys(ns.deadlines).forEach(key=>{if(ns.deadlines[key]<=Date.now() && ns.live[key])ns.live[key].expire()})}
    function changed() {revision++;saveSoon.restart()}
    function setQuiet(value) {quiet=value;changed()}
    function clearFinished() {cleared=records.filter(row=>!row.active);records=records.filter(row=>row.active);receipt="Cleared "+cleared.length+" finished notifications.";changed()}
    function undoClear() {records=cleared.concat(records).sort((a,b)=>a.created-b.created).slice(-100);cleared=[];receipt="Notification history restored.";changed()}
    Process {
        id:reader;onExited:if(!ns.loaded){ns.loaded=true;ns.receipt="Saved notification history is unavailable."}
        command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.notification_history","read"];running:true
        stdout:StdioCollector {onStreamFinished: {try {const data=JSON.parse(text);ns.quiet=!!data.quiet;ns.records=(data.items || []).map(row=>Object.assign({},row,{wasActive:row.active,active:false}))}catch(e) {ns.receipt="Saved notification history is unavailable."}ns.loaded=true}}
    }
    Timer {id:saveSoon;interval:120;onTriggered:ns.save()}
    function save() {
        if(writer.running)return
        writtenRevision=revision;payload=JSON.stringify({quiet:quiet,items:records});writer.stdinEnabled=true;writer.running=true
    }
    Process {
        id:writer;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.notification_history","write"]
        onStarted:{write(ns.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try {if(!JSON.parse(text).ok)ns.receipt="Notification history could not be saved."}catch(e){ns.receipt="Notification history could not be saved."}}}
        onExited:if(ns.revision!==ns.writtenRevision)saveSoon.restart()
    }
    LazyLoader {
        active:ns.loaded && (Quickshell.env("MARTIN_OS_TEST")!=="1" || Quickshell.env("MARTIN_OS_NOTIFICATION_TEST")==="1")
        NotificationServer {
            id:server;keepOnReload:true;actionsSupported:true;bodySupported:true;imageSupported:true
            onNotification:notice=>ns.receive(notice)
        }
    }
}
