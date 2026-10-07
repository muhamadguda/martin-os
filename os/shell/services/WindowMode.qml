pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import "WindowArrange.js" as Arrangement

Singleton {
    id:mode
    property var styles:({})
    readonly property string style:styles[Missions.currentName] || "tiles"
    property var clients:[]
    property var minimized:({})
    property var maximized:({})
    property var placed:({})
    property var arrangementTestGeometry:({})
    property string arrangementMessage:""
    property var arrangementUndo:null
    property bool undoPending:false
    property bool bundleBusy:false
    property var lastFocus:({})
    property var focusBeforeTravel:null
    function rememberFocus() {
        const current=Hyprland.toplevels.values.find(w=>w.activated && w.workspace && Missions.current && w.workspace.id===Missions.current.id && !String(w.workspace.name).startsWith("special:"))
        if(!current)return
        const c=clients.find(client=>client.address===Missions.address(current).slice(8))
        if(c)lastFocus[Missions.label(current.workspace)]={address:c.address,pid:c.pid}
    }
    function continueMission(mission) {
        rememberFocus();focusBeforeTravel=lastFocus[Missions.label(mission)] || null
        Missions.go(mission);travelFocus.restart()
    }
    Timer {id:travelFocus;interval:120;onTriggered: {
        const saved=mode.focusBeforeTravel;mode.focusBeforeTravel=null
        if(!saved)return
        const c=mode.clients.find(client=>client.address===saved.address && client.pid===saved.pid)
        const w=Hyprland.toplevels.values.find(window=>Missions.address(window)==="address:"+saved.address && window.workspace && Missions.current && window.workspace.id===Missions.current.id)
        if(c && w)Hyprland.dispatch("focuswindow address:"+saved.address)
    }}
    function displaySignature(){return JSON.stringify(Quickshell.screens.map(screen=>({name:screen.name,x:screen.x,y:screen.y,width:screen.width,height:screen.height,scale:screen.devicePixelRatio})).sort((a,b)=>a.name.localeCompare(b.name)))}
    function arrange() {
        if(dragging || settleArrangement.running || undoPending)return false
        const windows=Missions.windowsOf(Missions.current)
        const eligible=windows.map(w=>({window:w,client:clients.find(c=>c.address===Missions.address(w).slice(8))})).filter(entry=>entry.client && !entry.client.fullscreen)
        if(!eligible.length){arrangementMessage="No windows to arrange in this mission.";return false}
        const groups={}
        eligible.forEach(entry=>{const s=screenFor(entry.window);if(s){if(!groups[s.name])groups[s.name]={screen:s,entries:[]};groups[s.name].entries.push(entry)}})
        const planned=[]
        for(const key of Object.keys(groups)) {
            const group=groups[key],positions=Arrangement.grid(group.entries.length,group.screen)
            if(positions.length!==group.entries.length){arrangementMessage="Too many windows for this display. Move some to another mission first.";return false}
            group.entries.forEach((entry,i)=>planned.push({before:entry.client,position:positions[i]}))
        }
        if(!planned.length)return false
        const oldStyle=style,next=Object.assign({},styles);next[Missions.currentName]="free";styles=next
        arrangementUndo={layout:displaySignature(),mission:Missions.currentName,style:oldStyle,windows:planned.map(entry=>JSON.parse(JSON.stringify(entry.before))),after:[]}
        planned.forEach(entry=> {
            const address="address:"+entry.before.address;placed[address]=Missions.currentName
            Hyprland.dispatch("setfloating "+address)
            Hyprland.dispatch("resizewindowpixel exact "+entry.position.size.join(" ")+","+address)
            Hyprland.dispatch("movewindowpixel exact "+entry.position.at.join(" ")+","+address)
        })
        save();arrangementMessage="Arranged "+planned.length+" windows in "+Missions.currentName+(windows.length>planned.length ? ". Fullscreen windows stay in place." : ".")
        settleArrangement.restart();return true
    }
    Timer {id:settleArrangement;interval:900;onTriggered: {
        if(!mode.arrangementUndo)return
        const receipt=Object.assign({},mode.arrangementUndo)
        receipt.after=receipt.windows.map(before=>mode.clients.find(c=>c.address===before.address)).filter(c=>!!c).map(c=>JSON.parse(JSON.stringify(c)))
        mode.arrangementUndo=receipt
    }}
    readonly property bool canUndoArrangement:!!arrangementUndo && arrangementUndo.mission===Missions.currentName && arrangementUndo.after.length===arrangementUndo.windows.length
    function undoArrangement() {
        if(!canUndoArrangement)return false
        undoPending=true;arrangementMessage="Checking the current windows…";undoQuery.running=true;return false
    }
    Process {
        id:undoQuery;command:["hyprctl","clients","-j"]
        stdout:StdioCollector { onStreamFinished: {try {mode.finishUndo(JSON.parse(text))}catch(e){mode.arrangementMessage="Could not check the windows. Try again."}mode.undoPending=false} }
    }
    function finishUndo(fresh) {
        const receipt=arrangementUndo
        if(!receipt || receipt.mission!==Missions.currentName)return false
        if(receipt.layout!==displaySignature()){arrangementMessage="Displays changed since arranging. Arrange again for this layout.";return false}
        if(receipt.after.some(after=>!Arrangement.unchanged(fresh.find(c=>c.address===after.address),after))) {arrangementMessage="Windows changed since arranging. Keep this layout or arrange again.";return false}
        receipt.windows.forEach(before=> {
            const address="address:"+before.address
            Hyprland.dispatch("setfloating "+address)
            Hyprland.dispatch("resizewindowpixel exact "+before.size.join(" ")+","+address)
            Hyprland.dispatch("movewindowpixel exact "+before.at.join(" ")+","+address)
            if(!before.floating)Hyprland.dispatch("settiled "+address)
        })
        const next=Object.assign({},styles);next[receipt.mission]=receipt.style;styles=next;arrangementUndo=null;save();refresh()
        arrangementMessage="Previous window arrangement restored.";return true
    }
    property bool dragging:false
    property var gesture:null
    property bool finishingGesture:false
    function screenFor(window) { return Quickshell.screens.find(s=>window.monitor && s.name===window.monitor.name) || Quickshell.screens[0] }
    function beginGesture(window,kind,point) {
        const address=Missions.address(window),client=clients.find(c=>c.address===address.slice(8))
        if(!client)return
        dragging=true;finishingGesture=false
        gesture={address:address,kind:kind,start:point,at:client.at.slice(),size:client.size.slice(),screen:screenFor(window)}
        if(!cursorQuery.running)cursorQuery.running=true
    }
    function finishGesture() { if(!gesture)return;finishingGesture=true;if(!cursorQuery.running)cursorQuery.running=true }
    function updateGesture(point) {
        if(!gesture)return
        const g=gesture,s=g.screen,dx=Math.round(point.x-g.start.x),dy=Math.round(point.y-g.start.y)
        let at=g.at.slice(),size=g.size.slice()
        if(g.kind==="move") {
            const w=Math.min(size[0],s.width-24),h=Math.min(size[1],s.height-136)
            if(w!==size[0] || h!==size[1]) {size=[w,h];Hyprland.dispatch("resizewindowpixel exact "+w+" "+h+","+g.address)}
            at=[Math.max(s.x+12,Math.min(s.x+s.width-size[0]-12,g.at[0]+dx)),Math.max(s.y+46,Math.min(s.y+s.height-size[1]-90,g.at[1]+dy))]
            Hyprland.dispatch("movewindowpixel exact "+at[0]+" "+at[1]+","+g.address)
        } else {
            size=[Math.max(230,Math.min(s.x+s.width-at[0]-12,g.size[0]+dx)),Math.max(120,Math.min(s.y+s.height-at[1]-90,g.size[1]+dy))]
            Hyprland.dispatch("resizewindowpixel exact "+size[0]+" "+size[1]+","+g.address)
        }
        clients=clients.map(c=>c.address===g.address.slice(8) ? Object.assign({},c,{at:at,size:size}) : c)
        if(finishingGesture) { gesture=null;finishingGesture=false;dragging=false;refresh() }
    }
    Process {
        id:cursorQuery;command:["hyprctl","cursorpos","-j"]
        stdout:StdioCollector { onStreamFinished: { try { mode.updateGesture(JSON.parse(text)) } catch(e) {mode.gesture=null;mode.dragging=false} } }
    }
    Timer { interval:20;repeat:true;running:mode.gesture!==null;onTriggered:if(!cursorQuery.running)cursorQuery.running=true }
    function focus(window) {
        if(!window)return
        if(window.workspace && window.workspace.name==="special:martin-hidden") {restore(window);return}
        Missions.go(window.workspace);Hyprland.dispatch("focuswindow "+Missions.address(window))
        recover(window)
    }
    function recover(window) {
        const c=clients.find(c=>c.address===Missions.address(window).slice(8)),s=screenFor(window)
        if(c && s && c.floating && !c.fullscreen && (c.at[0]+c.size[0]>s.x+s.width || c.at[1]+c.size[1]>s.y+s.height-78 || c.at[0]<s.x || c.at[1]<s.y+34)) {
            const w=Math.min(c.size[0],Math.round(s.width*0.8)),h=Math.min(c.size[1],Math.round(s.height*0.7))
            Hyprland.dispatch("resizewindowpixel exact "+w+" "+h+","+Missions.address(window))
            Hyprland.dispatch("movewindowpixel exact "+Math.round(s.x+(s.width-w)/2)+" "+Math.round(s.y+(s.height-h)/2)+","+Missions.address(window))
        }
    }
    function recoverAll() { Hyprland.toplevels.values.forEach(window=>recover(window));refresh() }
    function moveTo(window,mission) {
        if(!window || !mission)return
        Hyprland.dispatch("movetoworkspacesilent "+Missions.selector(mission)+","+Missions.address(window))
        refresh()
    }
    FileView {
        id:saved
        path:Quickshell.env("HOME")+"/.config/martin/os/windows.json"
        onLoaded: { try { const state=JSON.parse(text());mode.styles=state.missions || {};mode.minimized=state.minimized || {};mode.maximized=state.maximized || {} } catch(e) {} }
    }
    function renameMission(oldName,newName) {
        const next=Object.assign({},styles)
        if(next[oldName])next[newName]=next[oldName]
        delete next[oldName];styles=next
        const hidden=Object.assign({},minimized)
        Object.keys(hidden).forEach(key=>{if(hidden[key]==="name:"+oldName)hidden[key]="name:"+newName})
        minimized=hidden
        if(lastFocus[oldName]) {lastFocus[newName]=lastFocus[oldName];delete lastFocus[oldName]}
        if(arrangementUndo && arrangementUndo.mission===oldName)arrangementUndo=Object.assign({},arrangementUndo,{mission:newName})
        save()
    }
    function forgetMission(name) {
        const next=Object.assign({},styles);delete next[name];styles=next
        const hidden=Object.assign({},minimized)
        Object.keys(hidden).forEach(key=>{if(hidden[key]==="name:"+name)hidden[key]="1"})
        minimized=hidden;delete lastFocus[name]
        if(arrangementUndo && arrangementUndo.mission===name)arrangementUndo=null
        save()
    }
    function save() { saved.setText(JSON.stringify({missions:styles,minimized:minimized,maximized:maximized})) }
    function choose(style) {
        const next=Object.assign({},styles)
        next[Missions.currentName]=style==="free" ? "free" : "tiles"
        styles=next
        save()
        apply(true)
    }
    function refresh() { if(!query.running && !dragging)query.running=true }
    function maximize(window) {
        const address=Missions.address(window),client=clients.find(c=>c.address===address.slice(8))
        if(!client)return
        const next=Object.assign({},maximized),old=next[address]
        const screen=Quickshell.screens.find(s=>window.monitor && s.name===window.monitor.name) || Quickshell.screens[0]
        if(!screen)return
        Hyprland.dispatch("setfloating "+address)
        if(old) {
            Hyprland.dispatch("resizewindowpixel exact "+old.size[0]+" "+old.size[1]+","+address)
            Hyprland.dispatch("movewindowpixel exact "+old.at[0]+" "+old.at[1]+","+address)
            delete next[address]
        } else {
            next[address]={at:client.at.slice(),size:client.size.slice()}
            Hyprland.dispatch("resizewindowpixel exact "+Math.max(200,screen.width-24)+" "+Math.max(120,screen.height-136)+","+address)
            Hyprland.dispatch("movewindowpixel exact "+(screen.x+12)+" "+(screen.y+46)+","+address)
        }
        maximized=next;save();refresh()
    }
    function minimize(window) {
        const address=Missions.address(window), next=Object.assign({},minimized)
        next[address]=window.workspace ? Missions.selector(window.workspace) : "1"
        minimized=next
        save()
        Hyprland.dispatch("movetoworkspacesilent special:martin-hidden,"+address)
        refresh()
    }
    function restore(window) {
        const address=Missions.address(window)
        Hyprland.dispatch("movetoworkspacesilent "+(minimized[address] || (Missions.current ? Missions.selector(Missions.current) : "1"))+","+address)
        Hyprland.dispatch("workspace "+(minimized[address] || (Missions.current ? Missions.selector(Missions.current) : "1")))
        Hyprland.dispatch("focuswindow "+address)
        recover(window)
        const next=Object.assign({},minimized);delete next[address];minimized=next;save()
        refresh()
    }
    Process {
        id:query; command:["hyprctl","clients","-j"]
        stdout:StdioCollector { onStreamFinished: { try { if(!mode.dragging) { mode.clients=JSON.parse(text);mode.rememberFocus();if(mode.style==="free")Qt.callLater(mode.apply) } } catch(e){} } }
    }
    Timer { interval:600;repeat:true;running:true;triggeredOnStart:true;onTriggered:mode.refresh() }
    function apply(force) {
        if(bundleBusy || ClearDesk.active || ClearDesk.busy)return
        Missions.windowsOf(Missions.current).forEach(window=> {
            const address=Missions.address(window)
            if(Pockets.isPocket(address))return
            const client=clients.find(c=>c.address===address.slice(8))
            if(style==="free") {
                if(client && !client.floating && (force || placed[address]!==Missions.currentName)) {
                    Hyprland.dispatch("setfloating "+address)
                    const screen=Quickshell.screens.find(s=>window.monitor && s.name===window.monitor.name) || Quickshell.screens[0]
                    if(screen) {
                        const w=Math.round(screen.width*0.7),h=Math.round(screen.height*0.65)
                        Hyprland.dispatch("resizewindowpixel exact "+w+" "+h+","+address)
                        Hyprland.dispatch("movewindowpixel exact "+Math.round(screen.x+(screen.width-w)/2)+" "+Math.round(screen.y+(screen.height-h)/2)+","+address)
                    }
                }
                if(client)placed[address]=Missions.currentName
            } else Hyprland.dispatch("settiled "+address)
        })
    }
    Connections { target:Hyprland.toplevels; function onValuesChanged() { if(mode.style==="free")Qt.callLater(mode.apply) } }
    Connections { target:Hyprland; function onFocusedWorkspaceChanged() { if(mode.style==="free")Qt.callLater(mode.apply) } }
}
