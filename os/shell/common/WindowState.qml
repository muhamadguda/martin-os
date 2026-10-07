pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Scope {
    id:world
    property var shell
    property bool open:false
    property string filter:"mission"
    property string search:""
    property var draggedWindow:null
    property bool dragging:false
    property bool cycling:false
    property int selected:0
    property var frozenOrder:[]
    property string selectedAddress:""
    property bool reconciling:false
    Connections {target:world;function onOpenChanged() {
        if(world.open) {
            world.testGeometry={}
            if(!world.cycling)world.selectedAddress=""
            world.frozenOrder=world.liveOrder.map(window=>Missions.address(window))
            if(!world.cycling)Qt.callLater(()=>{
                if(!world.open || world.cycling)return
                world.selectedAddress="";world.selected=0
                world.selectedAddress=world.windows[0] ? Missions.address(world.windows[0]) : ""
            })
        } else {world.frozenOrder=[];world.cycling=false}
    }}
    onSelectedChanged:if(!reconciling)selectedAddress=windows[selected] ? Missions.address(windows[selected]) : ""
    onSearchChanged:{selectedAddress="";selected=0}
    onFilterChanged:{selectedAddress="";selected=0}
    property var testGeometry:({})
    onWindowsChanged: {
        const retained=windows.findIndex(window=>Missions.address(window)===selectedAddress)
        reconciling=true;selected=retained>=0 ? retained : Math.max(0,Math.min(selected,windows.length-1));reconciling=false
        selectedAddress=windows[selected] ? Missions.address(windows[selected]) : ""
    }
    function toggle() { open=!open;filter="mission";search="";selected=0;cycling=false }
    function cycle(back) {
        const wasOpen=open
        filter="all";search="";if(!windows.length)return
        cycling=true;open=true
        selected=wasOpen ? (selected+(back ? -1 : 1)+windows.length)%windows.length : back ? windows.length-1 : Math.min(1,windows.length-1)
        selectedAddress=windows[selected] ? Missions.address(windows[selected]) : ""
    }

    function hidden(window) { return window.workspace && window.workspace.name==="special:martin-hidden" }
    function appId(window) { return window.wayland ? window.wayland.appId : (window.lastIpcObject.class || "") }
    property var pendingWindow:null
    function enter(window) { if(!window || !Hyprland.toplevels.values.includes(window))return false;pendingWindow=window;open=false;focusReturn.restart();return true }
    Timer { id:focusReturn;interval:100;onTriggered: {WindowMode.focus(world.pendingWindow);world.pendingWindow=null} }
    readonly property var liveOrder:Hyprland.toplevels.values.slice().sort((a,b)=> {
        if(a.activated!==b.activated)return a.activated ? -1 : 1
        const ca=WindowMode.clients.find(c=>c.address===Missions.address(a).slice(8)),cb=WindowMode.clients.find(c=>c.address===Missions.address(b).slice(8))
        return (ca ? ca.focusHistoryID : 999)-(cb ? cb.focusHistoryID : 999)
    })
    readonly property var windows:liveOrder.slice().sort((a,b)=> {
        if(!world.open || !world.frozenOrder.length)return 0
        const ai=world.frozenOrder.indexOf(Missions.address(a)),bi=world.frozenOrder.indexOf(Missions.address(b))
        return (ai<0 ? 999 : ai)-(bi<0 ? 999 : bi)
    }).filter(window=> {
        if(window.workspace && window.workspace.name.startsWith("special:martin-pocket-"))return false
        if(search && !(window.title+" "+appId(window)).toLowerCase().includes(search.toLowerCase()))return false
        if(filter==="minimized")return hidden(window)
        if(filter==="all")return true
        return window.workspace && Missions.current && window.workspace.id===Missions.current.id
    })
}
