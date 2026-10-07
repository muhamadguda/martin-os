pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Bluetooth

Singleton {
    id:system
    property bool watching:false
    readonly property bool testing:Quickshell.env("MARTIN_OS_TEST")==="1"
    property bool wifiEnabled:false
    property var networks:[]
    property string message:""
    readonly property var adapter:testing ? null : Bluetooth.defaultAdapter
    readonly property var paired:adapter ? adapter.devices.values.filter(device=>device.paired) : []
    readonly property string connection:networks.filter(device=>device.state==="connected").map(device=>device.name).join(" · ") || "Not connected"
    function refresh() { if(!testing) { devices.running=true; radio.running=true } }
    function toggleWifi() {
        if(testing || change.running)return
        message=""; change.command=["nmcli","radio","wifi",wifiEnabled ? "off" : "on"]; change.running=true
    }
    function toggleBluetooth() { if(!testing && adapter)adapter.enabled=!adapter.enabled }
    function settings(module) { if(!testing)Quickshell.execDetached(["uwsm","app","--","kcmshell6",module]) }
    Timer { interval:10000; repeat:true; running:system.watching; triggeredOnStart:true; onTriggered:system.refresh() }
    Timer { id:afterChange; interval:700; onTriggered:system.refresh() }
    Process {
        id:devices; command:["nmcli","-t","-f","DEVICE,TYPE,STATE,CONNECTION","device","status"]
        stdout:StdioCollector { onStreamFinished: {
            system.networks=text.trim().split("\n").filter(Boolean).map(line=> {
                const parts=line.replace(/\\:/g,"\u0001").split(":").map(part=>part.replace(/\u0001/g,":"))
                return {device:parts[0],kind:parts[1],state:parts[2],name:parts[3] || parts[0]}
            }).filter(device=>device.kind!=="loopback")
        } }
    }
    Process { id:radio; command:["nmcli","radio","wifi"]; stdout:StdioCollector { onStreamFinished:system.wifiEnabled=text.trim()==="enabled" } }
    Process {
        id:change
        stderr:StdioCollector { onStreamFinished:if(text.trim())system.message="The change could not be applied. Open network settings to check it." }
        onExited:afterChange.restart()
    }
}
