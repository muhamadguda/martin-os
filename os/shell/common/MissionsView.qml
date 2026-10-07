// Missions (Super+Tab): every goal you're working on, as places. Each card carries its
// windows, its goal, and how long it has been going. ←/→ to move, Enter to go, Delete to
// close a mission (its windows go Home), type to start a new one.
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../services"

Scope {
    id: mv
    property var screenModel:Quickshell.screens[0]
    property var shell
    property bool open: false
    property bool creating:false
    property var testGeometry:({})
    function create() { creating=true;open=true }
    function toggle() { open = !open; shell.sound(open ? "open" : "close") }

    LazyLoader {
        active: mv.open
        PanelWindow {
            screen:mv.screenModel
            id: win
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-missions"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            property real t: 0
            Component.onCompleted: { tIn.start(); if(mv.creating)newName.forceActiveFocus(); else keys.forceActiveFocus(); sel = Math.max(0, Missions.list.indexOf(Missions.current)) }
            property string error:""
            function createMission() {
                const name=newName.text.trim()
                if(!name) { error="Give your mission a name first.";newName.forceActiveFocus();return }
                if(!Missions.validName(name)) { error="Use a name with words. Avoid commas and semicolons.";newName.forceActiveFocus();return }
                if(Missions.begin(name,"")) { error="";mv.creating=false;mv.open=false }
            }
            NumberAnimation { id: tIn; target: win; property: "t"; from: 0; to: 1; duration: Theme.slow; easing.type: Easing.OutQuint }
            property int sel: 0
            readonly property int pageSize: Math.max(1, Math.floor((win.width - 80) / 298)-1)
            readonly property int pageStart:Math.min(Math.floor(sel/pageSize)*pageSize,Math.max(0,(Math.ceil(Missions.list.length/pageSize)-1)*pageSize))
            onCountChanged: sel = Math.min(sel, count - 1)
            readonly property int count: Missions.list.length + 1

            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg, 0.95); opacity: win.t }
            MouseArea { anchors.fill: parent; onClicked: mv.open = false }

            Column {
                anchors.centerIn: parent
                spacing: 26
                opacity: win.t
                transform: Translate { y: (1 - win.t) * 30 }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: Theme.label("Missions")
                    font.family: Theme.display; font.pixelSize: Theme.font(34); font.weight: Theme.id === "halo" ? Font.DemiBold : Font.Normal
                    font.letterSpacing: Theme.upper ? 4 : -0.6
                    color: Theme.ink
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "Click a mission to enter it, or name a new one below."
                    font.family: Theme.ui; font.pixelSize: Theme.font(12)
                    color: Theme.dim
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 18
                    Repeater {
                        model: Missions.list.slice(win.pageStart, win.pageStart + win.pageSize)
                        delegate: SelectionHover {
                            id: card
                            required property var modelData
                            required property int index
                            readonly property int missionIndex: win.pageStart + index
                            readonly property bool on: win.sel === missionIndex
                            readonly property var wins: Missions.windowsOf(modelData)
                            width: 280; height: 200
                            hoverEnabled: true
                            onPointerMoved: { win.sel = missionIndex; mv.shell.sound("hover") }
                            onClicked: { Missions.resume(modelData); mv.open = false }
                            scale: on ? 1.04 : 1
                            Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                            Glass {
                                anchors.fill: parent
                                radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : 24
                                sx: card.mapToItem(null, 0, 0).x; sy: card.mapToItem(null, 0, 0).y
                                screenW: win.width; screenH: win.height
                                glow: Theme.accent; glowAmount: card.on ? 0.5 : 0
                                tint: 0.55
                            }
                            Column {
                                x: 20; y: 18; width: parent.width - 40
                                spacing: 8
                                Row {
                                    spacing: 8
                                    Rectangle { width: 8; height: 8; radius: 4; anchors.verticalCenter: parent.verticalCenter; color: card.modelData === Missions.current ? Theme.accent : Theme.a(Theme.ink, 0.3) }
                                    Text { text: card.modelData === Missions.current ? "Here now" : card.wins.length + (card.wins.length === 1 ? " window" : " windows"); font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.dim }
                                }
                                Text {
                                    width: parent.width; elide: Text.ElideRight
                                    text: Missions.label(card.modelData)
                                    font.family: Theme.display; font.pixelSize: Theme.font(22); font.weight: Theme.id === "halo" ? Font.DemiBold : Font.Medium
                                    color: Theme.ink
                                }
                                Text {
                                    width: parent.width; height: 34
                                    wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                                    text: Missions.goalOf(card.modelData) || (card.wins.length ? card.wins.map(t => t.title).slice(0, 2).join(" · ") : "Empty")
                                    font.family: Theme.ui; font.pixelSize: Theme.font(12)
                                    color: Theme.soft
                                }
                            }
                            Row {
                                x: 20; anchors.bottom: parent.bottom; anchors.bottomMargin: 18
                                spacing: 8
                                Repeater {
                                    model: card.wins.slice(0, 7)
                                    IconImage { implicitSize: 26; source: Apps.iconFor(modelData.wayland ? modelData.wayland.appId : "") }
                                }
                            }
                        }
                    }
                    // a new mission
                    Item {
                        visible:true
                        width: 280; height: 200
                        readonly property bool on: win.sel === Missions.list.length
                        scale: on ? 1.04 : 1
                        Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutCubic } }
                        Rectangle {
                            anchors.fill: parent
                            radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : 24
                            color: "transparent"
                            border.width: 1.5
                            border.color: parent.on ? Theme.accent : Theme.a(Theme.ink, 0.3)
                        }
                        Column {
                            anchors.centerIn: parent
                            width: parent.width - 40
                            spacing: 12
                            Text { anchors.horizontalCenter: parent.horizontalCenter; text: "+"; font.family: Theme.ui; font.pixelSize: Theme.font(34); font.weight: Font.Light; color: Theme.accent }
                            TextInput {
                                id: newName
                                width: parent.width
                                height:34
                                horizontalAlignment: Text.AlignHCenter
                                clip: true
                                activeFocusOnPress: true
                                onAccepted:win.createMission()
                                onTextEdited:win.error=""
                                font.family: Theme.display; font.pixelSize: Theme.font(17)
                                color: Theme.ink
                                Text { anchors.fill: parent; horizontalAlignment: Text.AlignHCenter; visible: !newName.text; text: "Name a new mission"; font: newName.font; color: Theme.dim }
                            }
                            ActionButton { id:createButton; anchors.horizontalCenter: parent.horizontalCenter; text: "Create mission"; primary:true; onClicked:win.createMission() }
                            Text { width:parent.width; horizontalAlignment:Text.AlignHCenter; visible:!!win.error; text:win.error; wrapMode:Text.WordWrap; font.family:Theme.ui; font.pixelSize:Theme.font(11); color:Theme.neg }
                        }
                    }
                }
                Row {
                    anchors.horizontalCenter:parent.horizontalCenter; spacing:16
                    ActionButton { text:"Previous"; enabled:win.pageStart>0; onClicked:win.sel=Math.max(0,win.pageStart-win.pageSize) }
                    Text { anchors.verticalCenter:parent.verticalCenter; text:Math.floor(win.pageStart/win.pageSize)+1+" / "+Math.max(1,Math.ceil(Missions.list.length/win.pageSize)); font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.dim }
                    ActionButton { text:"Next"; enabled:win.pageStart+win.pageSize<Missions.list.length; onClicked:win.sel=win.pageStart+win.pageSize }
                }
            }
            ActionButton { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; text: "Close"; onClicked: mv.open=false }
            Timer {
                interval:200;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1" && mv.open
                onTriggered: {
                    const field=newName.mapToItem(null,0,0),button=createButton.mapToItem(null,0,0)
                    mv.testGeometry={name:{x:field.x+newName.width/2,y:field.y+newName.height/2},create:{x:button.x+createButton.width/2,y:button.y+createButton.height/2},error:win.error}
                }
            }
            Item {
                id: keys
                focus: true
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) { mv.open = false }
                    else if (e.key === Qt.Key_Right || (e.key === Qt.Key_Tab && !(e.modifiers & Qt.ShiftModifier))) { win.sel = (win.sel + 1) % win.count; mv.shell.sound("select") }
                    else if (e.key === Qt.Key_Left || e.key === Qt.Key_Backtab) { win.sel = (win.sel - 1 + win.count) % win.count; mv.shell.sound("select") }
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                        if (win.sel < Missions.list.length) Missions.resume(Missions.list[win.sel])
                        else { win.createMission();e.accepted=true;return }
                        mv.open = false
                    } else if (e.key === Qt.Key_Delete && win.sel < Missions.list.length && Missions.list[win.sel].id !== 1) {
                        Missions.end(Missions.list[win.sel]); mv.shell.sound("close")
                    } else if (e.key === Qt.Key_Backspace) { newName.text = newName.text.slice(0, -1) }
                    else if (e.text && e.text.length === 1 && e.text >= " ") { win.sel = Missions.list.length; newName.text += e.text }
                    e.accepted = true
                }
            }
        }
    }
}
