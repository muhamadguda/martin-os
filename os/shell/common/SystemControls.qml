pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id:controls
    property bool open:false
    property var shell
    onOpenChanged:SystemState.watching=open
    function toggle() { open=!open }
    LazyLoader {
        active:controls.open
        PanelWindow {
            id:window
            anchors { top:true; bottom:true; left:true; right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay; WlrLayershell.namespace:"martin-controls"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive; color:"transparent"
            Rectangle { anchors.fill:parent; color:Theme.a(Theme.bg,0.86) }
            MouseArea { anchors.fill:parent; onClicked:controls.open=false }
            SurfaceDetail { anchors.fill:room;radius:room.radius }
            Rectangle {
                id:room
                SurfaceDetail { anchors.fill:parent;radius:room.radius;raised:false }
                anchors.centerIn:parent; width:Math.min(900,parent.width-48); height:Math.min(700,parent.height-48)
                radius:Theme.upper ? 2 : Theme.id==="tide" ? 36 : 24; color:Theme.surface
                border.width:1; border.color:Theme.a(Theme.accent,0.3)
                focus:true; Component.onCompleted:forceActiveFocus(); Keys.onEscapePressed:controls.open=false
                MouseArea { anchors.fill:parent }
                Flickable {
                    anchors.fill:parent; anchors.margins:30; contentHeight:content.implicitHeight; clip:true
                    Column {
                        id:content; width:parent.width; spacing:24
                        Row {
                            width:parent.width
                            Column {
                                width:parent.width-100; spacing:5
                                Text { text:Theme.id==="atlas" ? "Connections / base camp" : Theme.id==="tide" ? "Keep your world connected." : Theme.id==="observatory" ? "Signals & atmosphere" : "Connections & controls"; font.family:Theme.display; font.pixelSize:28; color:Theme.ink }
                                Text { text:SystemState.connection; font.family:Theme.ui; font.pixelSize:13; color:Theme.dim }
                            }
                            ActionButton { text:"Return"; onClicked:controls.open=false }
                        }
                        Grid {
                            id:sections; width:parent.width; columns:room.width<700 ? 1 : 2; spacing:24
                            Column {
                                width:(sections.width-sections.spacing*(sections.columns-1))/sections.columns; spacing:14
                                Row {
                                    width:parent.width
                                    Text { width:parent.width-125; text:"Wi-Fi"; font.family:Theme.ui; font.pixelSize:20; color:Theme.ink }
                                    ActionButton { text:SystemState.wifiEnabled ? "Turn off" : "Turn on"; enabled:!SystemState.testing; onClicked:SystemState.toggleWifi() }
                                }
                                Text { width:parent.width; text:SystemState.wifiEnabled ? "Ready for wireless connections" : SystemState.testing ? "Preview · hardware controls disabled" : "Wireless is off"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:12; wrapMode:Text.WordWrap }
                                Repeater {
                                    model:SystemState.networks
                                    Column {
                                        required property var modelData
                                        width:parent.width; spacing:4
                                        Text { width:parent.width; text:modelData.name; color:Theme.ink; font.family:Theme.ui; font.pixelSize:14; elide:Text.ElideRight }
                                        Text { text:modelData.kind+" · "+modelData.state; color:Theme.dim; font.family:Theme.ui; font.pixelSize:11 }
                                    }
                                }
                                Flow {
                                    width:parent.width; spacing:8
                                    ActionButton { text:"Find Wi-Fi"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_mobile_wifi") }
                                    ActionButton { text:"Network & VPN"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_networkmanagement") }
                                }
                            }
                            Column {
                                width:(sections.width-sections.spacing*(sections.columns-1))/sections.columns; spacing:14
                                Row {
                                    width:parent.width
                                    Text { width:parent.width-125; text:"Bluetooth"; font.family:Theme.ui; font.pixelSize:20; color:Theme.ink }
                                    ActionButton { text:SystemState.adapter && SystemState.adapter.enabled ? "Turn off" : "Turn on"; enabled:!!SystemState.adapter && !SystemState.testing; onClicked:SystemState.toggleBluetooth() }
                                }
                                Text { width:parent.width; text:SystemState.adapter ? SystemState.adapter.enabled ? "Headphones, keyboards, and nearby devices" : "Bluetooth is off" : "No Bluetooth adapter available"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:12; wrapMode:Text.WordWrap }
                                Repeater {
                                    model:SystemState.paired
                                    Row {
                                        required property var modelData
                                        width:parent.width
                                        Text { width:parent.width-125; text:modelData.name || "Paired device"; color:Theme.ink; font.family:Theme.ui; font.pixelSize:13; elide:Text.ElideRight; anchors.verticalCenter:parent.verticalCenter }
                                        ActionButton { text:parent.modelData.connected ? "Disconnect" : "Connect"; enabled:!SystemState.testing; onClicked:parent.modelData.connected ? parent.modelData.disconnect() : parent.modelData.connect() }
                                    }
                                }
                                ActionButton { text:"Pair a device"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_bluetooth") }
                            }
                        }
                        Rectangle { width:parent.width; height:1; color:Theme.a(Theme.line,0.20) }
                        Grid {
                            id:environment; width:parent.width; columns:sections.columns; spacing:24
                            Column {
                                width:(environment.width-environment.spacing*(environment.columns-1))/environment.columns; spacing:10
                                Text { text:"Sound · "+Math.round(Now.volume*100)+"%"+(Now.muted ? " · muted" : ""); color:Theme.ink; font.family:Theme.ui; font.pixelSize:18 }
                                ControlSlider { width:parent.width; value:Now.volume; label:"Volume"; enabled:!SystemState.testing; onMoved:value=>Now.setVolume(value) }
                                Flow {
                                    width:parent.width; spacing:8
                                    ActionButton { text:Now.muted ? "Unmute" : "Mute"; enabled:!SystemState.testing; onClicked:Now.toggleMute() }
                                    ActionButton { text:"Audio devices"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_pulseaudio") }
                                }
                            }
                            Column {
                                width:(environment.width-environment.spacing*(environment.columns-1))/environment.columns; spacing:10
                                Text { text:"Brightness · "+Math.round(Now.brightness*100)+"%"; color:Theme.ink; font.family:Theme.ui; font.pixelSize:18 }
                                ControlSlider { width:parent.width; value:Now.brightness; label:"Brightness"; enabled:!SystemState.testing; onMoved:value=>Now.setBrightness(value) }
                                Text { text:Now.batteryPct>=0 ? "Battery · "+Math.round(Now.batteryPct)+"%"+(Now.charging ? " · charging" : "") : "Power connected"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:13 }
                                ActionButton { text:"Battery & power"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_powerdevilprofilesconfig") }
                            }
                        }
                        Text { visible:!!SystemState.message; width:parent.width; wrapMode:Text.WordWrap; text:SystemState.message; font.family:Theme.ui; font.pixelSize:13; color:Theme.neg }
                        Flow {
                            width:parent.width; spacing:12
                            ActionButton { text:"Your space & power actions"; onClicked: { controls.open=false; controls.shell.openExplore() } }
                            ActionButton { text:"Getting started"; onClicked: { controls.open=false; controls.shell.openGuide() } }
                            ActionButton { text:"Change realm"; onClicked: { controls.open=false; controls.shell.openPicker() } }
                            ActionButton { text:"Windows · free or tiled"; onClicked: { controls.open=false; controls.shell.openWindows() } }
                        }
                    }
                }
            }
        }
    }
}
