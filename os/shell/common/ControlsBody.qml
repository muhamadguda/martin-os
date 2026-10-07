pragma ComponentBehavior: Bound
import QtQuick
import ".."
import "../services"

Column {
    id:body
    spacing:24
    ActionButton {text:"Reading & motion";onClicked:UiPreferences.show()}
                        Grid {
                            id:sections; width:parent.width; columns:body.width<640 ? 1 : 2; spacing:24
                            Column {
                                width:(sections.width-sections.spacing*(sections.columns-1))/sections.columns; spacing:14
                                Row {
                                    width:parent.width
                                    Text { width:parent.width-125; text:"Wi-Fi"; font.family:Theme.ui; font.pixelSize:Theme.font(20); color:Theme.ink }
                                    ActionButton { text:SystemState.wifiEnabled ? "Turn off" : "Turn on"; enabled:!SystemState.testing; onClicked:SystemState.toggleWifi() }
                                }
                                Text { width:parent.width; text:SystemState.wifiEnabled ? "Ready for wireless connections" : SystemState.testing ? "Preview · hardware controls disabled" : "Wireless is off"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:Theme.font(12); wrapMode:Text.WordWrap }
                                Repeater {
                                    model:SystemState.networks
                                    Column {
                                        required property var modelData
                                        width:parent.width; spacing:4
                                        Text { width:parent.width; text:modelData.name; color:Theme.ink; font.family:Theme.ui; font.pixelSize:Theme.font(14); elide:Text.ElideRight }
                                        Text { text:modelData.kind+" · "+modelData.state; color:Theme.dim; font.family:Theme.ui; font.pixelSize:Theme.font(11) }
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
                                    Text { width:parent.width-125; text:"Bluetooth"; font.family:Theme.ui; font.pixelSize:Theme.font(20); color:Theme.ink }
                                    ActionButton { text:SystemState.adapter && SystemState.adapter.enabled ? "Turn off" : "Turn on"; enabled:!!SystemState.adapter && !SystemState.testing; onClicked:SystemState.toggleBluetooth() }
                                }
                                Text { width:parent.width; text:SystemState.adapter ? SystemState.adapter.enabled ? "Headphones, keyboards, and nearby devices" : "Bluetooth is off" : "No Bluetooth adapter available"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:Theme.font(12); wrapMode:Text.WordWrap }
                                Repeater {
                                    model:SystemState.paired
                                    Row {
                                        required property var modelData
                                        width:parent.width
                                        Text { width:parent.width-125; text:modelData.name || "Paired device"; color:Theme.ink; font.family:Theme.ui; font.pixelSize:Theme.font(13); elide:Text.ElideRight; anchors.verticalCenter:parent.verticalCenter }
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
                                Text { text:"Sound · "+Math.round(Now.volume*100)+"%"+(Now.muted ? " · muted" : ""); color:Theme.ink; font.family:Theme.ui; font.pixelSize:Theme.font(18) }
                                ControlSlider { width:parent.width; value:Now.volume; label:"Volume"; enabled:!SystemState.testing; onMoved:value=>Now.setVolume(value) }
                                Flow {
                                    width:parent.width; spacing:8
                                    ActionButton { text:Now.muted ? "Unmute" : "Mute"; enabled:!SystemState.testing; onClicked:Now.toggleMute() }
                                    ActionButton { text:"Audio devices"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_pulseaudio") }
                                }
                            }
                            Column {
                                width:(environment.width-environment.spacing*(environment.columns-1))/environment.columns; spacing:10
                                Text { text:"Brightness · "+Math.round(Now.brightness*100)+"%"; color:Theme.ink; font.family:Theme.ui; font.pixelSize:Theme.font(18) }
                                ControlSlider { width:parent.width; value:Now.brightness; label:"Brightness"; enabled:!SystemState.testing; onMoved:value=>Now.setBrightness(value) }
                                Text { text:Now.batteryPct>=0 ? "Battery · "+Math.round(Now.batteryPct)+"%"+(Now.charging ? " · charging" : "") : "Power connected"; color:Theme.soft; font.family:Theme.ui; font.pixelSize:Theme.font(13) }
                                ActionButton { text:"Battery & power"; enabled:!SystemState.testing; onClicked:SystemState.settings("kcm_powerdevilprofilesconfig") }
                            }
                        }
                        Text { visible:!!SystemState.message; width:parent.width; wrapMode:Text.WordWrap; text:SystemState.message; font.family:Theme.ui; font.pixelSize:Theme.font(13); color:Theme.neg }
}
