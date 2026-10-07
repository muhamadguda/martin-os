pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

Scope {
    id:world
    property bool open:false
    property string filter:"mission"
    property string search:""
    property var draggedWindow:null
    property bool dragging:false
    property bool cycling:false
    property int selected:0
    property var frozenOrder:[]
    onOpenChanged: { if(open)frozenOrder=windows.slice();else frozenOrder=[] }
    property var testGeometry:({})
    onWindowsChanged:selected=Math.max(0,Math.min(selected,windows.length-1))
    function toggle() { open=!open;filter="mission";search="";selected=0;cycling=false }
    function cycle(back) {filter="all";search="";if(!windows.length)return;selected=open ? (selected+(back ? -1 : 1)+windows.length)%windows.length : back ? windows.length-1 : Math.min(1,windows.length-1);cycling=true;open=true}
    function hidden(window) { return window.workspace && window.workspace.name==="special:martin-hidden" }
    function appId(window) { return window.wayland ? window.wayland.appId : (window.lastIpcObject.class || "") }
    property var pendingWindow:null
    function enter(window) { pendingWindow=window;open=false;focusReturn.restart() }
    Timer { id:focusReturn;interval:100;onTriggered: {WindowMode.focus(world.pendingWindow);world.pendingWindow=null} }
    readonly property var windows:Hyprland.toplevels.values.slice().sort((a,b)=> {
        if(world.open && world.frozenOrder.length) {
            const ai=world.frozenOrder.indexOf(a),bi=world.frozenOrder.indexOf(b)
            return (ai<0 ? 999 : ai)-(bi<0 ? 999 : bi)
        }
        if(a.activated!==b.activated)return a.activated ? -1 : 1
        const ca=WindowMode.clients.find(c=>c.address===Missions.address(a).slice(8)),cb=WindowMode.clients.find(c=>c.address===Missions.address(b).slice(8))
        return (ca ? ca.focusHistoryID : 999)-(cb ? cb.focusHistoryID : 999)
    }).filter(window=> {
        if(search && !(window.title+" "+appId(window)).toLowerCase().includes(search.toLowerCase()))return false
        if(filter==="minimized")return hidden(window)
        if(filter==="all")return true
        return window.workspace && Missions.current && window.workspace.id===Missions.current.id
    })
}
