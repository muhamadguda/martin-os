// What one line can do, for every realm: ask MARTIN, open an app, go to / begin a mission,
// or run a command. Each realm draws it its own way; the behaviour is the same everywhere.
import QtQuick
import Quickshell
import "../services"
import "../services/SearchRank.js" as Rank
import "../services/IntentContext.js" as Context

Item {
    visible: false
    id: im
    Component.onCompleted:if(shell)shell.registerIntentModel(im)
    Component.onDestruction:if(shell)shell.unregisterIntentModel(im)
    property bool presenting: false
    onPresentingChanged: {
        if (!presenting) category="all"
        if(presenting)ResourceSearch.query=text
        if (presenting && shell && Quickshell.env("MARTIN_OS_TEST")==="1") shell.intentTestModel=im
    }
    property string category:"all"
    property var categoryGeometry:({})
    property var selectionView:null
    property string selectedIdentity:""
    signal restoreSelection(int index)
    Connections {
        target:ResourceSearch
        function onResultsUpdating(){im.selectedIdentity=im.presenting && im.selectionView && im.items[im.selectionView.currentIndex] ? Rank.identity(im.items[im.selectionView.currentIndex]) : ""}
        function onResultsUpdated(){if(!im.selectedIdentity)return;const index=im.items.findIndex(item=>Rank.identity(item)===im.selectedIdentity);if(index>=0)im.restoreSelection(index);im.selectedIdentity=""}
    }
    function selectionSnapshot(){
        if(!selectionView)return {selected:-1,rows:[]}
        const rows=[]
        for(let i=0;i<selectionView.count;i++){const row=selectionView.itemAtIndex(i);if(row){const p=row.mapToItem(null,row.width/2,row.height/2);rows.push({index:i,x:p.x,y:p.y})}}
        return {selected:selectionView.currentIndex,rows:rows}
    }
    readonly property string emptyMessage:q && !items.length ? ["files","memory","results"].includes(category) && ResourceSearch.busy ? "Searching local sources…" : ["files","memory","results"].includes(category) && ResourceSearch.status ? ResourceSearch.status : "No matches here. Choose All or edit your search." : ""
    onCategoryChanged: if (!busy) {message="";failed=false;closeAfter.stop()}
    function bucket(item) { if(["file","memory","output"].includes(item.kind))return ({file:"files",memory:"memory",output:"results"})[item.kind];return item.kind==="ask" ? "ask" : item.kind==="mission" || item.kind==="begin" ? "missions" : item.kind==="app" || (item.catalogRow && item.catalogRow.type==="app") ? "apps" : "commands" }
    function handleCategoryKey(event) {
        if (!(event.modifiers & Qt.AltModifier) || event.key<Qt.Key_1 || event.key>Qt.Key_8 || !q) return false
        category=["all","apps","missions","commands","ask","files","memory","results"][event.key-Qt.Key_1];event.accepted=true;return true
    }
    function navigationIndex(event,current,count,reverse) {
        let next=current
        if(event.key===Qt.Key_Home)next=0
        else if(event.key===Qt.Key_End)next=count-1
        else if(event.key===Qt.Key_Backtab || event.key===Qt.Key_Tab && (event.modifiers & Qt.ShiftModifier))next--
        else if(event.key===Qt.Key_Tab)next++
        else if(event.key===Qt.Key_Up)next+=reverse ? 1 : -1
        else if(event.key===Qt.Key_Down)next+=reverse ? -1 : 1
        else return null
        event.accepted=true
        return Math.max(0,Math.min(Math.max(0,count-1),next))
    }
    function snapshot() { return {resourceBusy:ResourceSearch.busy,resourceStatus:ResourceSearch.status,selection:selectionSnapshot(),open:presenting, category:category,categoryGeometry:categoryGeometry,text:text, message:message,emptyMessage:emptyMessage, failed:failed, busy:busy, items:items.map(item => ({kind:item.kind,category:bucket(item),title:item.title,id:Rank.identity(item),confirmation:!!item.confirmation,source:item.contextSource || "",request:item.request || "",jobId:item.jobId || "",effect:effect(item),path:item.resource ? item.resource.path : "",preview:item.resource ? item.resource.preview : ""}))} }
    property var shell
    property string text: ""
    property string message: ""
    property bool failed: false
    property bool offlineRequest: false
    property string pendingRequest: ""
    property string pendingText: ""
    property string pendingCategory: "all"
    signal dismissRequested()
    property var pendingApp: null
    property string pendingMode: ""
    readonly property bool busy: !!pendingRequest || !!pendingMode
    onTextChanged: {
        if (presenting) {IntentDraft.text = text;ResourceSearch.query=text}
        if (!text.trim()) category="all"
        if (!busy) { message = ""; failed = false; offlineRequest=false; closeAfter.stop() }
    }
    Connections {
        target: Commands
        function onCompleted(request, result) {
            if (request !== im.pendingRequest) return
            const sameInput = im.text === im.pendingText && im.category === im.pendingCategory
            im.pendingRequest = ""
            im.message = result.text || "No result was received."
            im.failed = !result.ok
            if (result.ok && im.pendingApp) {
                Apps.recordUse(im.pendingApp)
                if (sameInput && im.presenting) { im.text=""; im.dismissRequested() }
            } else if (result.ok && sameInput && im.presenting) closeAfter.restart()
            im.pendingApp = null
        }
    }
    Timer { id:closeAfter; interval:900; onTriggered:{ im.text=""; im.dismissRequested() } }
    Timer { id:modeDeadline; interval:5000; onTriggered:{ if(im.pendingMode){ im.pendingMode="";im.failed=true;im.message="Martin did not confirm the mode change. Try again." } } }
    Connections {
        target:Brain
        function onModeChanged() {
            if (im.pendingMode && Brain.mode === im.pendingMode) {
                im.pendingMode="";modeDeadline.stop();im.message="Listening mode updated."
                if (im.presenting && im.text === im.pendingText && im.category === im.pendingCategory) closeAfter.restart()
            }
        }
        function onOnlineChanged() {
            if (!Brain.online && im.pendingMode) { im.pendingMode="";modeDeadline.stop();im.failed=true;im.message="Disconnected before the mode change was confirmed." }
            if (Brain.online && im.offlineRequest) im.message="Martin is back. Press Enter to send this request."
        }
    }
    function effect(item) {
        if (!item) return ""
        if(item.resource)return "Preview "+item.resource.sub+". "+(item.resource.stale ? "Indexed excerpt may be older than the current file." : "Read the source before choosing an action.")
        if (item.contextSource) return item.sub
        if (item.kind === "app") return "Launch app"
        if (item.kind === "ask") return "Ask " + Brain.name + " · " + (Brain.online ? "agent request" : "reconnecting")
        if (item.kind === "mission") return "Go to mission · keep your apps open"
        if (item.kind === "begin") return "Create a new mission"
        if (item.confirmation) return "Review and confirm before running"
        if(item.catalogRow && item.catalogRow.parameters)return "Edit parameters · review before running"
        if (item.catalogRow) return "Run installed command · local action"
        if (["Quiet mode", "Listening mode", "Auto mode"].includes(item.title)) return "Change Martin’s listening mode"
        if (["Lock", "Sleep", "Logout"].includes(item.title)) return item.title === "Logout" ? "Review before leaving your session" : item.title === "Sleep" ? "Lock the screen, then sleep" : "Lock the screen"
        return "Open " + item.title.toLowerCase()
    }
    readonly property string q: text.trim()
    readonly property bool question: /\?$/.test(q) || q.split(/\s+/).length >= 4
        || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e|play|write|draft|research|plan|book)\b/i.test(q)
    readonly property var commands: [
        { kind: "cmd", title: "Open apps", sub: "Find an app and open it", run: () => im.shell.openApps() },
        { kind: "cmd", title: "Your space", sub: "Help, files, and power actions", run: () => im.shell.openExplore() },
        { kind: "cmd", title: "Your open windows", sub: "See, return, or move apps between missions", run: () => im.shell.openWindows() },
        { kind: "cmd", title: "Getting started", sub: "A short guide to your space", run: () => im.shell.openGuide() },
        { kind: "cmd", title: "Lock", sub: "Lock the screen", glyph: "\u{F033E}", run: () => im.shell.lock() },
        { kind: "cmd", title: "Quiet mode", sub: "Martin won't speak up", glyph: "\u{F075F}", run: () => Brain.setMode("quiet") },
        { kind: "cmd", title: "Listening mode", sub: "Keep listening after each reply", glyph: "\u{F036C}", run: () => Brain.setMode("engaged") },
        { kind: "cmd", title: "Auto mode", sub: "Martin decides when to listen", glyph: "\u{F0E09}", run: () => Brain.setMode("auto") },
        { kind: "cmd", title: "Change realm", sub: "Seven ways to inhabit your work", glyph: "\u{F0E09}", run: () => im.shell.openPicker() },
        { kind: "cmd", title: "Missions", sub: "See every mission", glyph: "\u{F0570}", run: () => im.shell.openMissions() },
        { kind: "cmd", title: "Connections & controls", sub: "Wi-Fi, Bluetooth, network, sound, brightness, battery", glyph: "\u{F0954}", run: () => im.shell.openControls() },
        { kind: "cmd", title: "Sleep", sub: "Lock and put the computer to sleep", glyph: "\u{F0904}", run: () => im.shell.sleep() },
        { kind: "cmd", title: "Logout", aliases:["log out","sign out"], sub: "Save your work, then leave your space", glyph: "\u{F0425}", run: () => im.shell.confirmPower("logout") },
        { kind: "cmd", title: "Wi-Fi", sub:"Wireless networks", run:()=>im.shell.openControls() },
        { kind: "cmd", title: "Bluetooth", sub:"Pair and connect devices", run:()=>im.shell.openControls() },
        { kind: "cmd", title: "Network", sub:"Ethernet, connections, and VPN", run:()=>im.shell.openControls() },
        { kind: "cmd", title: "Voice & transcript", aliases:["edit transcript","voice","spoken request"], sub:"Listen, interrupt, or edit your spoken request", run:()=>im.shell.openVoice() },
        {kind:"cmd",title:"Notifications",aliases:["alerts","notification history"],sub:"Grouped app messages and live actions",run:()=>im.shell.openNotifications()},
        {kind:"cmd",title:"Saved routines",aliases:["routines","saved actions","automation"],sub:"Review and reuse stored action sequences",run:()=>im.shell.openRoutines("")},
        {kind:"cmd",title:"Window bundles",aliases:["bundles","window groups","group windows"],sub:"Move, hide and restore related windows together",run:()=>im.shell.openBundles()},
        {kind:"cmd",title:ClearDesk.active ? "Return to desk" : "Clear desk",aliases:["clear desk","return to desk","focus window"],sub:"Temporarily enlarge your window and preserve the desktop layout",run:()=>im.shell.clearDesk()},
        {kind:"cmd",title:"App pockets",aliases:["pockets","pull out apps","scratchpad"],sub:"Keep a terminal, notes or other apps within reach across missions",run:()=>im.shell.openPockets()},
        {kind:"cmd",title:"File peek",aliases:["quick look","file preview"],sub:"Preview local files without opening an app",run:()=>im.shell.openPeek("")},
        {kind:"cmd",title:"Desktop behavior modes",aliases:["focus desktop", "calm desktop"],sub:"Pause interruptions and return previous choices",run:()=>im.shell.openDesktopTools("behavior")},
        {kind:"cmd",title:"Battery planning",aliases:["battery runtime", "power reserve"],sub:"Plan a session above a battery reserve",run:()=>im.shell.openDesktopTools("battery")},
        {kind:"cmd",title:"Recovery timeline",aliases:["system recovery", "recent changes"],sub:"Inspect recorded changes and review supported undo",run:()=>im.shell.openDesktopTools("recovery")},
        {kind:"cmd",title:"Precision & accessibility",aliases:["magnification", "larger text", "reduce motion"],sub:"Adjust reading and cursor magnification",run:()=>im.shell.openDesktopTools("precision")},
        {kind:"cmd",title:"Presentation mode",aliases:["presenting", "hide banners"],sub:"Temporarily hide banners and keep the display awake",run:()=>im.shell.openDesktopTools("presentation")},
        {kind:"cmd",title:"Phone companion",aliases:["pair phone","remote devices","revoke phone"],sub:"Manage the HTTPS companion and paired devices",run:()=>im.shell.openPhoneCompanion()},
        {kind:"cmd",title:"Capture access",aliases:["microphone access","recording indicator","screen sharing access"],sub:"Inspect observed audio and video capture streams",run:()=>im.shell.openCaptureAccess()},
        {kind:"cmd",title:"Network profiles",aliases:["saved wifi","switch network","network trial"],sub:"Try saved connections with automatic return",run:()=>im.shell.openNetworkProfiles()},
        {kind:"cmd",title:"Device dock",aliases:["usb drive","removable storage","mount volume","unmount volume"],sub:"Open removable storage and review mount changes",run:()=>im.shell.openDeviceDock()},
        {kind:"cmd",title:"Audio patchbay",aliases:["audio routing","connect audio","disconnect audio"],sub:"Review explicit audio channel connections",run:()=>im.shell.openAudioPatchbay()},
        {kind:"cmd",title:"Capture studio",aliases:["screenshot","screen capture","capture region"],sub:"Capture, review, copy and export local screenshots",run:()=>im.shell.openCaptureStudio()},
        {kind:"cmd",title:"Mission folder",aliases:["folder portal","mission files","project folder"],sub:"Browse the folder linked to this mission",run:()=>im.shell.openMissionFolder(null)},
        {kind:"cmd",title:"Review file changes",aliases:["bulk file operations","batch rename","move files","copy files"],sub:"Preview exact file paths before applying",run:()=>im.shell.openFileReview([])},
        {kind:"cmd",title:"Staging shelf",aliases:["file shelf","drop shelf","file collections"],sub:"Stage files and drag them between apps",run:()=>im.shell.openShelf()},
        {kind:"cmd",title:"Desktop map",aliases:["mission map","overview","spatial desktop"],sub:"See displays, missions and live window positions",run:()=>im.shell.openMap()},
        {kind:"cmd",title:"Display setups",aliases:["monitor setups","monitor profiles","docking","display profiles"],sub:"Save and restore display layouts with automatic rollback",run:()=>im.shell.openDisplays()},
        {kind:"cmd",title:"Your memory",aliases:["memory library","correct memory","forget memory","pinned memories"],sub:"Inspect, correct, pin and exclude saved context",run:()=>im.shell.openMemory()},
        {kind:"cmd",title:"Mission results",aliases:["results shelf","saved outputs","saved results"],sub:"Read saved outcomes offline and file them in a mission",run:()=>im.shell.openResults()},
        {kind:"cmd",title:"Reading & motion",aliases:["accessibility","text size","reduced motion"],sub:"Text size, comfortable motion and keyboard guidance",run:()=>im.shell.openReading()}].concat(Routines.items.map(item=>({kind:"cmd",commandId:"routine:"+item.id,title:"Run "+item.name,aliases:[item.name,"routine "+item.name],sub:item.steps.length+" saved actions · review before running",run:()=>im.shell.openRoutines(item.id)})))
    readonly property var paths: Context.build({missionName:Missions.currentName,goal:Missions.goalOf(Missions.current),windowCount:Missions.windowsOf(Missions.current).length,jobs:Brain.recentJobs},[commands[0], commands[2], commands[9], commands[10], commands[8], commands[1]]).map(item=>{
        if (item.route === "windows") item.run=()=>im.shell.openWindows("mission")
        if (item.route === "decision" || item.route === "result") item.run=()=>im.shell.openWork(item.jobId)
        return item
    })
    readonly property var items: category==="all" ? matches : matches.filter(item=>bucket(item)===category)
    readonly property var matches: {
        const out = []
        if (!q) return paths
        const ql = Rank.query(q)
        const apps = Apps.search(q.replace(/^(please )?(open|launch|start)\s+/i,""))
        const ms = Missions.list.filter(w => Missions.label(w).toLowerCase().indexOf(ql) >= 0)
        const cmds = commands.filter(c => Rank.score(q,[c.title].concat(c.aliases || []),c.sub)>0).map(c=>Object.assign({},c,{commandId:c.commandId || ({Lock:"system.lock",Sleep:"system.suspend",Logout:"system.logout"})[c.title] || "native:"+Rank.normalize(c.title)}))
        paths.filter(item=>item.contextSource && Rank.score(q,[item.title],item.sub)>0).forEach(item=>cmds.push(item))
        const parameterHit=/^(?:set )?(volume|brightness)(?: to)? (\d{1,4})%?$/i.exec(q)
        const timerHit=/^(?:set )?timer (\d{1,4})(?:m|min| minutes?)?(?: (.+))?$/i.exec(q)
        const parameterId=parameterHit ? "os."+parameterHit[1].toLowerCase() : timerHit ? "os.timer" : ""
        const parameterRow=Commands.rows.find(row=>row.id===parameterId)
        if(parameterRow){const values=parameterHit ? {percent:parameterHit[2]} : {minutes:timerHit[1],label:timerHit[2] || "Timer done"};const row=Object.assign({},parameterRow,{values:values});cmds.push({kind:"cmd",title:row.title,sub:"Review "+(parameterHit ? values.percent+" percent" : values.minutes+" minutes · "+values.label),matchScore:100,catalogRow:row,run:()=>im.shell.runCatalog(row)})}
        Commands.search(q).forEach(row=> { cmds.push({kind:"cmd",title:row.title,sub:row.sub,confirmation:row.confirmation,catalogRow:row,glyph:"\u{F0493}",run:()=>im.shell.runCatalog(row)}) })
        const ask = { kind: "ask", title: q, sub: "Ask " + Brain.name + (Brain.online ? "" : " (resting)"), glyph: "\u{F0B79}" }
        const lead = !apps.length && !ms.length && !cmds.length
        if (lead) out.push(ask)
        const matches=[]
        apps.forEach(e => matches.push({ kind: "app", title: e.name, sub: e.genericName || e.comment || "Open", matchScore:Apps.matchScore(e,q), icon: Quickshell.iconPath(e.icon, "application-x-executable"), entry: e }))
        ms.forEach(w => matches.push({ kind: "mission", title: Missions.label(w), sub: "Go to mission · " + Missions.windowsOf(w).length + " windows", glyph: "\u{F0570}", ws: w }))
        cmds.forEach(c => matches.push(c))
        if(presenting && ResourceSearch.query===text)ResourceSearch.items.forEach(resource=>matches.push({kind:resource.kind,resource:resource,resourceId:resource.id,title:resource.title,sub:resource.sub,matchScore:Math.min(90,Rank.score(q,[resource.title],resource.sub+" "+resource.preview) || 20),glyph:resource.kind==="file" ? "\u{F0214}" : resource.kind==="memory" ? "\u{F09D1}" : "\u{F0224}"}))
        Rank.order(matches,q).forEach(item=>out.push(item))
        out.push({ kind: "begin", title: "Start mission “" + q + "”", sub: "A fresh space; " + Brain.name + " can set it up", glyph: "\u{F0415}" })
        if (!lead) out.push(ask)
        return out
    }
    function run(it) {
        if (!it) return false
        if (busy) { message = "This action is still starting."; return false }
        failed = false; offlineRequest=false; message = ""; closeAfter.stop()
        if (it.requiresOnline && !Brain.online) { failed=true;message="Martin is reconnecting. Your saved result remains available when he returns.";return false }
        pendingText = text
        pendingCategory = category
        if(it.resource){text="";shell.inspectResource(it.resource);return true}
        if (it.kind === "app") {
            shell.sound("launch")
            if (Quickshell.env("MARTIN_OS_TEST") === "1") { Apps.launch(it.entry); text = ""; return true }
            const id = it.entry.id.endsWith(".desktop") ? it.entry.id : it.entry.id + ".desktop"
            pendingRequest = Commands.execute({id:"app:" + id, title:it.title})
            if (!pendingRequest) { failed = true; message = "Another action is still starting. Try again shortly."; return false }
            pendingApp = it.entry; message = "Launching " + it.title + "…"; return false
        }
        if (it.kind === "ask") {
            if (!Brain.online) { failed=true;offlineRequest=true;message="Martin is reconnecting. This request has not been sent.";return false }
            shell.sound("ask"); Brain.ask(it.request || it.title)
        } else if (it.kind === "mission") { shell.sound("focus"); Missions.resume(it.ws) }
        else if (it.kind === "begin") {
            if (Missions.list.some(place => Missions.label(place).toLowerCase() === q.toLowerCase())) { failed=true;message="That mission already exists. Choose it to return to your work.";return false }
            shell.sound("launch")
            if (!Missions.begin(q,q)) { failed=true;message="Choose a mission name without reserved names or command punctuation.";return false }
        } else if (it.kind === "cmd") {
            if (["Quiet mode","Listening mode","Auto mode"].includes(it.title) && !Brain.online) { failed=true;message="Martin is reconnecting. The mode has not changed.";return false }
            shell.sound("press")
            const mode = ({"Quiet mode":"quiet","Listening mode":"engaged","Auto mode":"auto"})[it.title]
            if (mode) {
                if (Brain.mode === mode) { message="Already in " + it.title.toLowerCase() + ".";closeAfter.restart();return false }
                pendingMode=mode;message="Changing listening mode…";modeDeadline.restart();it.run();return false
            }
            const request = it.run()
            if (typeof request === "string" && request) { pendingRequest=request;message="Starting " + it.title + "…";return false }
            if (request === false) { failed=true;message="Another action is still starting. Try again shortly.";return false }
        }
        text = ""
        return true
    }
}
