pragma Singleton
import QtQuick
import Quickshell
Singleton {
    id:present
    property bool active:false
    property real expires:0
    property real clock:Date.now()/1000
    property string receipt:""
    readonly property int seconds:active ? Math.max(0,Math.ceil(expires-clock)) : 0
    function start(minutes){if(!Number.isInteger(minutes) || minutes<15 || minutes>180)return;expires=Date.now()/1000+minutes*60;clock=Date.now()/1000;active=true;receipt="Presentation active. Banners and agent cards are hidden; app content stays visible."}
    function stop(){active=false;expires=0;receipt="Presentation ended. Normal banners and agent cards return."}
    Timer {interval:1000;repeat:true;running:present.active;onTriggered:{present.clock=Date.now()/1000;if(present.seconds<=0)present.stop()}}
}
