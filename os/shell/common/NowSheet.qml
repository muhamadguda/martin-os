// Now (Super+N): the present, from the right edge. The time large; what's next; today as
// MARTIN lived it (the stream: what you asked, what he did, what he made); and the few
// controls an OS really needs (volume, brightness, how much MARTIN may speak up).
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id: ns
    property var screenModel:Quickshell.screens[0]
    property var shell
    property bool open: false
    function toggle() { open = !open; shell.sound(open ? "open" : "close") }

    LazyLoader {
        active: ns.open
        PanelWindow {
            screen:ns.screenModel
            id: win
            anchors { top: true; bottom: true; right: true; left: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-now-sheet"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            property real t: 0
            Component.onCompleted: { tIn.start(); sheet.forceActiveFocus() }
            NumberAnimation { id: tIn; target: win; property: "t"; from: 0; to: 1; duration: Theme.slow; easing.type: Easing.OutQuint }
            MouseArea { anchors.fill: parent; onClicked: ns.open = false }
            Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.25); opacity: win.t }

            Item {
                id: sheet
                width: Math.min(400, parent.width - 28)
                height: parent.height - 28
                y: 14
                x: parent.width - width - 14 + (1 - win.t) * 60
                opacity: win.t
                focus: true
                property int selected: 0
                function revealControl() {
                    const item = selected < 3 ? modes : selected === 3 ? volumeControl : brightnessControl
                    const point = item.mapToItem(col, 0, 0)
                    scroll.contentY = Math.max(0, Math.min(point.y - 30, scroll.contentHeight - scroll.height))
                }
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) ns.open = false
                    else if (e.key === Qt.Key_Down || e.key === Qt.Key_Tab) { selected = (selected + 1) % 5; revealControl() }
                    else if (e.key === Qt.Key_Up || e.key === Qt.Key_Backtab) { selected = (selected + 4) % 5; revealControl() }
                    else if (e.key === Qt.Key_Left || e.key === Qt.Key_Right) {
                        const delta = e.key === Qt.Key_Right ? 0.05 : -0.05
                        if (selected === 3) Now.setVolume(Now.volume + delta)
                        else if (selected === 4) Now.setBrightness(Math.max(0.03, Math.min(1, Now.brightness + delta)))
                        else selected = (selected + (delta > 0 ? 1 : 2)) % 3
                    } else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) {
                        if (selected < 3) Brain.setMode(["auto", "engaged", "quiet"][selected])
                        else if (selected === 3) Now.toggleMute()
                    } else return
                    e.accepted = true
                }
                Glass {
                    anchors.fill: parent
                    radius: Theme.id === "monolith" ? 0 : Theme.id === "vanguard" ? 3 : 28
                    sx: win.width - 414; sy: 14
                    screenW: win.width; screenH: win.height
                    tint: 0.62
                }
                MouseArea { anchors.fill: parent }
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id: scroll
                    anchors.fill: parent; anchors.margins: 24
                    contentHeight: col.implicitHeight
                    clip: true
                    boundsBehavior: Flickable.StopAtBounds
                    Column {
                        id: col
                        width: parent.width
                        spacing: 22
                        Column {
                            spacing: 0
                            Text {
                                text: Now.hhmm
                                font.family: Theme.display; font.pixelSize: Theme.font(64); font.weight: Theme.id === "monolith" ? Font.Black : Font.Light
                                font.features: { "tnum": 1 }
                                color: Theme.ink
                            }
                            Text { text: Qt.formatDate(Now.now, "dddd, d MMMM"); font.family: Theme.ui; font.pixelSize: Theme.font(15); color: Theme.soft }
                        }
                        ActionButton { text: "Close"; onClicked: ns.open=false }
                        ActionButton { text:"Agent activity & decisions"; onClicked:ns.shell.openWork() }
                        ActionButton {text:"Notifications · "+Notifs.activeRecords.length;onClicked:ns.shell.openNotifications()}
                        ActionButton { text:"Connections & controls"; onClicked:ns.shell.openControls() }
                        // MARTIN, and how much he may speak up (the autonomy dial)
                        Column {
                            width: parent.width; spacing: 10
                            SectionTitle { text: Brain.name }
                            Row {
                                id: modes
                                spacing: 6
                                Repeater {
                                    model: [["auto", "Auto"], ["engaged", "Listening"], ["quiet", "Quiet"]]
                                    MouseArea {
                                        readonly property bool on: Brain.mode === modelData[0]
                                        width: mt.implicitWidth + 26; height: 32
                                        hoverEnabled: true
                                        onClicked: { ns.shell.sound("toggle"); Brain.setMode(modelData[0]) }
                                        Rectangle {
                                            anchors.fill: parent; radius: Theme.id === "monolith" || Theme.id === "vanguard" ? 0 : 16
                                            color: parent.on ? Theme.a(Theme.accent, 0.24) : parent.containsMouse ? Theme.a(Theme.ink, 0.08) : Theme.a(Theme.ink, 0.04)
                                            border.width: 1; border.color: sheet.selected === index ? Theme.accent : parent.on ? Theme.a(Theme.accent, 0.6) : "transparent"
                                        }
                                        Text { id: mt; anchors.centerIn: parent; text: modelData[1]; font.family: Theme.ui; font.pixelSize: Theme.font(12); font.weight: Font.Medium; color: parent.on ? Theme.ink : Theme.soft }
                                    }
                                }
                            }
                            Repeater {
                                model: Brain.jobs
                                Row {
                                    width: col.width; spacing: 10
                                    readonly property bool waits: (modelData.pending || []).length > 0
                                    Rectangle { width: 3; height: 34; radius: 1.5; color: parent.waits ? Theme.neu : Theme.accent }
                                    Column {
                                        width: parent.width - 13
                                        Text { width: parent.width; elide: Text.ElideRight; text: modelData.title || "Job"; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.ink }
                                        Text { width: parent.width; elide: Text.ElideRight; text: parent.parent.waits ? "Needs your OK" : (modelData.activity || "Working"); font.family: Theme.ui; font.pixelSize: Theme.font(11); color: parent.parent.waits ? Theme.neu : Theme.dim }
                                    }
                                }
                            }
                        }
                        // what's next
                        Column {
                            width: parent.width; spacing: 8
                            visible: Now.next.length > 0
                            SectionTitle { text: "Next" }
                            Repeater {
                                model: Now.next.slice(0, 4)
                                Row {
                                    spacing: 14
                                    Text { width: 46; text: modelData.at; font.family: Theme.mono; font.pixelSize: Theme.font(12); color: Theme.accent }
                                    Text { width: col.width - 60; elide: Text.ElideRight; text: modelData.title; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.ink }
                                }
                            }
                        }
                        // controls
                        Column {
                            width: parent.width; spacing: 12
                            SectionTitle { text: "Sound & light" }
                            Text { text: "Volume"; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft }
                            Ctl { id: volumeControl; selected: sheet.selected === 3; glyph: Now.muted ? "\u{F075F}" : "\u{F057E}"; value: Now.muted ? 0 : Now.volume; onMoved: v => Now.setVolume(v); onGlyphClicked: Now.toggleMute() }
                            Text { text: "Brightness"; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft }
                            Ctl { id: brightnessControl; selected: sheet.selected === 4; glyph: "\u{F00DF}"; value: Now.brightness; onMoved: v => Now.setBrightness(v) }
                            Row {
                                spacing: 10
                                Text { text: Now.online ? "\u{F0928}  Online" : "\u{F092D}  Offline"; font.family: Theme.glyphs; font.pixelSize: Theme.font(12); color: Now.online ? Theme.soft : Theme.neu }
                                Text { visible: Now.batteryPct >= 0; text: "\u{F0079}  " + Math.round(Now.batteryPct) + "%" + (Now.charging ? " · charging" : ""); font.family: Theme.glyphs; font.pixelSize: Theme.font(12); color: Theme.soft }
                            }
                        }
                        // today
                        Column {
                            width: parent.width; spacing: 10
                            SectionTitle { text: "Today" }
                            Repeater {
                                model: Stream.events.slice(-14).reverse()
                                Row {
                                    width: col.width; spacing: 12
                                    Text { width: 40; text: Stream.time(modelData.ts); font.family: Theme.mono; font.pixelSize: Theme.font(11); color: Theme.dim }
                                    Rectangle {
                                        width: 7; height: 7; radius: 3.5; y: 5
                                        color: modelData.kind === "talk" ? Theme.a(Theme.ink, 0.5) : modelData.kind === "done" ? Theme.pos : modelData.kind === "made" ? Theme.accent : modelData.kind === "alert" ? Theme.accent2 : modelData.kind === "fail" ? Theme.neg : Theme.neu
                                    }
                                    Column {
                                        width: col.width - 70
                                        Text { width: parent.width; elide: Text.ElideRight; text: modelData.kind === "talk" ? "“" + modelData.title + "”" : modelData.title; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.ink }
                                        Text { width: parent.width; elide: Text.ElideRight; maximumLineCount: 2; wrapMode: Text.WordWrap; text: modelData.body; font.family: Theme.ui; font.pixelSize: Theme.font(11); color: Theme.dim }
                                    }
                                    MouseArea {
                                        visible: modelData.kind === "made"
                                        width: 1; height: 1
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    component SectionTitle: Text {
        font.family: Theme.upper ? Theme.mono : Theme.ui
        font.pixelSize: Theme.font(Theme.upper ? 10 : 12)
        font.weight: Font.DemiBold
        font.letterSpacing: Theme.upper ? 2 : 0.4
        color: Theme.dim
    }
    component Ctl: Row {
        id: ctl
        property string glyph
        property real value: 0
        property bool selected: false
        signal moved(real v)
        signal glyphClicked()
        spacing: 12
        Text {
            text: ctl.glyph; font.family: Theme.glyphs; font.pixelSize: Theme.font(17); color: Theme.ink
            anchors.verticalCenter: parent.verticalCenter
            MouseArea { anchors.fill: parent; onClicked: ctl.glyphClicked() }
        }
        Item {
            width: 300; height: 28
            anchors.verticalCenter: parent.verticalCenter
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 8; radius: Theme.id === "monolith" ? 0 : 4; color: Theme.a(Theme.ink, 0.12) }
            Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width * ctl.value; height: 8; radius: Theme.id === "monolith" ? 0 : 4; color: Theme.id === "monolith" ? Theme.ink : Theme.accent }
            Rectangle {
                x: parent.width * ctl.value - 9; anchors.verticalCenter: parent.verticalCenter
                width: 18; height: 18; radius: Theme.id === "monolith" ? 0 : 9
                color: Theme.ink; border.width: ctl.selected ? 3 : 1; border.color: ctl.selected ? Theme.accent : Theme.a(Theme.bg, 0.3)
            }
            MouseArea {
                anchors.fill: parent
                onPressed: m => ctl.moved(Math.max(0, Math.min(1, m.x / width)))
                onPositionChanged: m => { if (pressed) ctl.moved(Math.max(0, Math.min(1, m.x / width))) }
                onWheel: w => ctl.moved(Math.max(0, Math.min(1, ctl.value + (w.angleDelta.y > 0 ? 0.05 : -0.05))))
            }
        }
    }
}
