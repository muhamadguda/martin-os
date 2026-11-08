/*
    VANGUARD: your agents are crew; you give the orders.

      crew rail (top)     MARTIN's callsign and live state, then channels with telemetry:
                          BRAIN · JOBS · WAITING · NEXT WATCH · MODE · LINK · PWR, the time
                          and the mission day. While he transmits, his words crawl across it.
      command bar (bot.)  missions as named channels (click to switch), then an inline
                          prompt: "> " (Super+Space). Results open above it.
      approvals (right)   when a job waits on you: amber cards, [APPROVE] [DENY]
    Amber phosphor on graphite, cut corners, mono everything; red-orange only for alerts.
*/
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"
import "../realms"

Scope {
    id: deck
    required property var screen
    required property var shell
    VanguardSheet {screenModel:deck.screen;shell:deck.shell}
    readonly property color amber: Theme.accent
    readonly property color alert: Theme.accent2
    function closeIntent() { cmdBar.active = false }
    function openIntent() { cmdBar.focusPrompt() }

    component Chamfer: Canvas {
        property color fill: "transparent"
        property color edge: "transparent"
        property real k: 7
        onFillChanged: requestPaint(); onEdgeChanged: requestPaint(); onWidthChanged: requestPaint(); onHeightChanged: requestPaint()
        onPaint: {
            const g = getContext("2d"), w = width, h = height
            g.reset()
            g.beginPath(); g.moveTo(k, 0); g.lineTo(w, 0); g.lineTo(w, h - k); g.lineTo(w - k, h); g.lineTo(0, h); g.lineTo(0, k); g.closePath()
            g.fillStyle = fill; g.fill()
            g.strokeStyle = edge; g.lineWidth = 1; g.stroke()
        }
    }
    component Channel: Column {
        id: chn
        property string label
        property string value
        property color tint: deck.amber
        property bool blink: false
        spacing: 1
        Text { text: parent.label; font.family: Theme.mono; font.pixelSize: Theme.font(8); font.letterSpacing: 1.6; color: Theme.dim }
        Text {
            text: parent.value; font.family: Theme.display; font.pixelSize: Theme.font(13); font.letterSpacing: 1; color: parent.tint
            font.features: { "tnum":1 }
            SequentialAnimation on opacity { running:( chn.blink) && !Theme.reducedMotion; loops: Animation.Infinite
                NumberAnimation { to: 0.2; duration: Theme.motion(380) } NumberAnimation { to: 1; duration: Theme.motion(380) } }
        }
    }

    // ---------------- crew rail ----------------
    PanelWindow {
        id: top
        screen: deck.screen
        anchors { top: true; left: true; right: true }
        implicitHeight: 44
        exclusiveZone: 44
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.namespace: "martin-crew"
        Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg, 0.96) }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.a(deck.amber, 0.7) }
        Canvas {      // scanlines
            anchors.fill: parent; opacity: 0.6
            property color tone:Theme.accent
            onToneChanged:requestPaint();onWidthChanged:requestPaint()
            onPaint: { const g = getContext("2d");g.reset(); g.fillStyle = Theme.a(tone,0.035); for (let y = 0; y < height; y += 3) g.fillRect(0, y, width, 1) }
        }
        Row {
            id: callsign
            x: 12; anchors.verticalCenter: parent.verticalCenter
            spacing: 10
            OrbSeat { shelfTarget:shelf; anchors.verticalCenter: parent.verticalCenter; size: 30; onActivated:deck.shell.openIntent(); onTalk: { deck.shell.dismiss(); Brain.listen() } }

            Column {
                anchors.verticalCenter: parent.verticalCenter
                spacing: 0
                Text { text: (Brain.name + "  //  " + (Brain.live ? (Brain.state === "speaking" ? "TX" : Brain.state === "listening" ? "RX" : "PROC") : Brain.online ? "NOMINAL" : "LINK DOWN")).toUpperCase(); font.family: Theme.display; font.pixelSize: Theme.font(13); font.letterSpacing: 2; color: Brain.live ? deck.amber : Theme.ink }
                Text {
                    width: Math.max(120, channels.x - callsign.x - 120)
                    elide: Text.ElideLeft
                    text: Brain.live ? Brain.line.toUpperCase() : Missions.currentName.toUpperCase() + " · " + Missions.windowsOf(Missions.current).length + " WIN"
                    font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 1.2
                    color: Theme.soft
                }
            }
        }
        Wave { visible: Brain.live; x: callsign.x + 42; y: top.height - 8; bars: 40; height: 6; color: deck.amber }
        Row {
            id: channels
            anchors.right: clock.left; anchors.rightMargin: 26
            anchors.verticalCenter: parent.verticalCenter
            spacing: 22
            CaptureAccessControl {shell:deck.shell;compact:true;anchors.verticalCenter:parent.verticalCenter}
            ShelfControl { id:shelf; shell:deck.shell; compact:true; anchors.verticalCenter:parent.verticalCenter }
            Channel { label: "BRAIN"; value: String(Brain.link.brain || "-").toUpperCase() + (Brain.online ? " ●" : " ○"); tint: Brain.online ? deck.amber : Theme.dim }
            Channel { label: "JOBS"; value: Now.pad(Brain.jobs.length) }
            Channel { label: "WAITING"; value: Now.pad(Brain.waiting.length); tint: Brain.waiting.length ? deck.alert : Theme.dim; blink: Brain.waiting.length > 0 }
            Channel { label: "NEXT WATCH"; value: Now.next.length ? Now.next[0].at + " " + Now.next[0].title.split(" ")[0].toUpperCase() : "--"; tint: Theme.ink }
            Channel { label: "MODE"; value: Brain.mode.toUpperCase(); tint: Brain.mode === "quiet" ? Theme.dim : deck.amber }
            Channel { label: "LINK"; value: Now.online ? "UP" : "DOWN"; tint: Now.online ? Theme.pos : deck.alert }
            Channel { visible: Now.batteryPct >= 0; label: "PWR"; value: Math.round(Now.batteryPct) + (Now.charging ? "+" : "%"); tint: Now.batteryPct < 15 && !Now.charging ? deck.alert : Theme.pos }
        }
        Column {
            id: clock
            anchors.right: parent.right; anchors.rightMargin: 14
            anchors.verticalCenter: parent.verticalCenter
            Row {
                anchors.right: parent.right; spacing: 3
                Text { text: Now.hhmm; font.family: Theme.display; font.pixelSize: Theme.font(20); color: Theme.ink }
                Text { anchors.baseline: parent.children[0].baseline; text: Now.pad(Now.now.getSeconds()); font.family: Theme.display; font.pixelSize: Theme.font(10); color: deck.amber }
            }
            Text {
                anchors.right: parent.right
                text: { const d = Now.now, s = new Date(d.getFullYear(), 0, 0); return "DAY " + Math.floor((d - s) / 864e5) }
                font.family: Theme.mono; font.pixelSize: Theme.font(8); font.letterSpacing: 1.8; color: Theme.dim
            }
        }
        MouseArea { anchors.fill: parent; z: -1; onClicked: deck.shell.openWork() }
    }

    // ---------------- command bar ----------------
    PanelWindow {
        id: cmdBar
        screen: deck.screen
        anchors { bottom: true; left: true; right: true }
        implicitHeight: 420
        exclusiveZone: 40
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Top
        WlrLayershell.namespace: "martin-command"
        WlrLayershell.keyboardFocus: active ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        mask: Region { item: bar; Region { item: results } }
        property bool active: false
        function focusPrompt() { active = !active; deck.shell.sound(active ? "open" : "close"); if (active) { prompt.text = IntentDraft.text; im.text=prompt.text; prompt.forceActiveFocus(); prompt.cursorPosition=prompt.text.length; sel = 0 } }
        property int sel: 0
        Connections { target:im; function onDismissRequested(){cmdBar.active=false} function onCategoryChanged(){cmdBar.sel=0} function onRestoreSelection(index){cmdBar.sel=index} }
        IntentModel { id: im; shell: deck.shell; presenting:cmdBar.active;selectionView:results }
        Item {
            id: bar
            anchors.bottom: parent.bottom
            width: parent.width; height: 40
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg, 0.96) }
            Rectangle { width: parent.width; height: 1; color: Theme.a(deck.amber, 0.7) }
            Row {
                x: 8; height: parent.height
                spacing: 3
                Repeater {
                    model: Missions.preview(Math.max(1, Math.floor((cmdBar.width * 0.6 - 56) / 203)))
                    MouseArea {
                        id: ch
                        readonly property bool here: modelData === Missions.current
                        width: 200; height: 32
                        anchors.verticalCenter: parent.verticalCenter
                        hoverEnabled: true
                        onClicked: { deck.shell.sound("select"); Missions.go(modelData) }
                        Chamfer { anchors.fill: parent; k: 6; fill: ch.here ? Theme.a(deck.amber, 0.16) : ch.containsMouse ? Theme.a(deck.amber, 0.07) : "transparent"; edge: Theme.a(deck.amber, ch.here ? 0.9 : 0.25) }
                        Rectangle { x:8;y:2;width:parent.width-16;height:1;color:Theme.a(deck.amber,ch.here ? 0.35 : ch.containsMouse ? 0.2 : 0) }
                        Text {
                            id: lab
                            anchors.centerIn: parent
                            width: parent.width - 20; elide: Text.ElideRight
                            text: Now.pad(index + 1) + "  " + Missions.label(modelData).toUpperCase() + "  " + Missions.windowsOf(modelData).length
                            font.family: Theme.display; font.pixelSize: Theme.font(12); font.letterSpacing: 1.4
                            color: ch.here ? Theme.ink : Theme.soft
                        }
                    }
                }
                MouseArea {
                    width: 32; height: 32; anchors.verticalCenter: parent.verticalCenter
                    hoverEnabled: true
                    onClicked: deck.shell.openMissions()
                    Chamfer { anchors.fill: parent; k: 6; edge: Theme.a(deck.amber, parent.containsMouse ? 0.9 : 0.3) }
                    Text { anchors.centerIn: parent; text: "+"; font.family: Theme.display; font.pixelSize: Theme.font(16); color: deck.amber }
                }
            }
            // the prompt
            MouseArea {
                anchors.right: parent.right; anchors.rightMargin: 8
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(520, parent.width * 0.4); height: 30
                onClicked: if (!cmdBar.active) cmdBar.focusPrompt()
                Chamfer { anchors.fill: parent; k: 6; fill: Theme.a(Theme.view, 0.9); edge: Theme.a(deck.amber, cmdBar.active ? 0.95 : 0.35) }
                Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: ">"; font.family: Theme.display; font.pixelSize: Theme.font(15); color: deck.amber }
                TextInput {
                    id: prompt
                    Accessible.name:"Search and ask Martin";Accessible.searchEdit:true
                    clip: true
                    x: 30; width: parent.width - 40
                    anchors.verticalCenter: parent.verticalCenter
                    font.family: Theme.display; font.pixelSize: Theme.font(14); font.letterSpacing: 0.8
                    color: Theme.ink
                    onTextChanged: { im.text = text; cmdBar.sel = 0; deck.shell.sound("type") }
                    cursorDelegate: Rectangle { width: 8; height: 16; color: deck.amber; visible: prompt.cursorVisible }
                    Text { visible: !prompt.text; text: cmdBar.active ? "DISPATCH, OPEN, OR ASK…" : "SUPER+SPACE"; font.family: Theme.display; font.pixelSize: Theme.font(13); font.letterSpacing: 1.6; color: Theme.faint }
                    Keys.onPressed: e => {
                        if(im.handleCategoryKey(e))return
                        const next=im.navigationIndex(e,cmdBar.sel,im.items.length,true);if(next!==null){cmdBar.sel=next;return}
                        if (e.key === Qt.Key_Escape) { cmdBar.focusPrompt(); e.accepted = true }
                        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { const it = im.items[cmdBar.sel]; if (im.run(it)) cmdBar.active = false; e.accepted = true }
                    }
                }
            }

        }
        IntentCategories {windowNamespace:"martin-command";id:categories;visible:cmdBar.active && !!im.q;intentModel:im;width:Math.min(520,parent.width*0.4);anchors {right:parent.right;rightMargin:8;bottom:bar.top;bottomMargin:6}}
        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
            id: results
            visible: cmdBar.active
            anchors.right: parent.right; anchors.rightMargin: 8
            anchors.bottom: categories.visible ? categories.top : bar.top; anchors.bottomMargin: 6
            width: Math.min(520, parent.width * 0.4)
            spacing: 2
            height: Math.min(contentHeight, 300)
            clip: true
            verticalLayoutDirection: ListView.BottomToTop
            currentIndex: cmdBar.sel
            onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
            model: im.items
            header: IntentFeedback { width:results.width; intentModel:im; selectedItem:im.items[cmdBar.sel] || null }
            delegate: SelectionHover {
                    id: rr
                    Accessible.role:Accessible.Button;Accessible.name:modelData.title+". "+im.effect(modelData);Accessible.selectable:true;Accessible.selected:cmdBar.sel===realIndex
                    Accessible.onPressAction:{if(im.run(modelData))cmdBar.active=false}
                    readonly property int realIndex: index
                    readonly property bool on: cmdBar.sel === realIndex
                    width: results.width; height: 36
                    hoverEnabled: true
                    onPointerMoved: cmdBar.sel = realIndex
                    onClicked: { if (im.run(modelData)) cmdBar.active = false }
                    Chamfer { anchors.fill: parent; k: 5; fill: rr.on ? deck.amber : Theme.a(Theme.bg, 0.97); edge: Theme.a(deck.amber, 0.5) }
                    IconImage { visible: !!modelData.icon; x: 10; anchors.verticalCenter: parent.verticalCenter; implicitSize: 18; source: modelData.icon || "" }
                    Text {
                        x: modelData.icon ? 36 : 12; anchors.verticalCenter: parent.verticalCenter
                        width: rr.width - 50; elide: Text.ElideRight
                        text: (modelData.kind === "ask" ? "ASK  " : modelData.kind === "begin" ? "DISPATCH  " : modelData.kind === "mission" ? "GOTO  " : modelData.kind === "app" ? "RUN  " : "EXEC  ") + String(modelData.title).toUpperCase()
                        font.family: Theme.display; font.pixelSize: Theme.font(12); font.letterSpacing: 1
                        color: rr.on ? Theme.accentInk : Theme.ink
                    }
                }
        }
    }

    // ---------------- approvals queue ----------------
    PanelWindow {
        screen: deck.screen
        visible: Brain.waiting.length > 0 || cards.shown.length > 0
        anchors { top: true; right: true }
        margins { top: 54; right: 10 }
        implicitWidth: 340; implicitHeight: 600
        exclusiveZone: 0
        color: "transparent"
        WlrLayershell.namespace: "martin-queue"
        mask: Region { item: cards }
        AgentCards { id: cards; width: 340; shell: deck.shell; screenW: deck.screen.width; screenH: deck.screen.height; originX: deck.screen.width - 350; originY: 54 }
    }
}
