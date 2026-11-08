pragma ComponentBehavior: Bound
// Observatory's own sheets. Missions, windows and controls are not panels here: they are
// three lenses on one sky. The chart (missions as stars, an unborn star to name), orbits
// (every open app circles its mission's star) and atmosphere (signals and dials around the
// light). The shell routes its verbs here while Observatory is the realm.
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Scope {
    id: sky
    required property var screenModel
    required property var shell
    property string mode: ""            // "" | missions | windows | controls
    property int sel: 0                 // chart: a star, or stars.length for the unborn one
    property var focusWin: null         // orbits: the app under the pointer
    property var dragged: null
    property bool dragging: false
    property string error: ""
    property string confirm: ""
    property bool creating: false
    property var testGeometry: ({})
    property var navigationGeometry:({})
    property int chartPage:0
    readonly property int pageCount:Math.max(1,Math.ceil(Missions.list.length/8))
    readonly property var stars:Missions.list.slice(chartPage*8,chartPage*8+8)
    readonly property var places:Missions.list
    readonly property var selected:sel<stars.length ? stars[sel] : null
    property string selectedName:Missions.currentName
    property alias windowState:state
    onSelChanged: {if(mode==="missions"){creating=sel>=stars.length;selectedName=selected ? Missions.label(selected) : ""}}
    WindowState {id:state;onOpenChanged:if(!open && sky.mode==="windows")sky.hide()}
    Connections {target:state;function onSelectedAddressChanged() {if(sky.mode==="windows"){sky.focusWin=state.windows[state.selected] || null;sky.reveal(sky.focusWin)}}}
    function showApps() {show("apps")}
    function pageTo(p) {chartPage=Math.max(0,Math.min(pageCount-1,p));sel=0;creating=false;selectedName=selected ? Missions.label(selected) : "";confirm=""}
    function reveal(t) {if(!t)return;const i=Missions.list.findIndex(w=>Missions.windowsOf(w).includes(t) || sky.hidden(t) && WindowMode.minimized[Missions.address(t)]===Missions.selector(w));if(i>=0)chartPage=Math.floor(i/8)}
    function cycle(back) {state.cycle(back);mode="windows";SystemState.watching=false;focusWin=state.windows[state.selected] || null;reveal(focusWin)}

    function show(m, opts) {
        const was = mode
        mode = m; confirm = ""; error = ""; focusWin = null
        chartPage=Math.floor(Math.max(0,Missions.list.findIndex(w=>Missions.label(w)===Missions.currentName))/8)
        creating = !!(opts && opts.create)
        sel = creating ? stars.length : Math.max(0, stars.indexOf(Missions.current))
        selectedName=selected ? Missions.label(selected) : ""
        state.open=m==="windows";state.filter=opts && opts.filter || "all";state.selected=0;state.cycling=false
        if(m==="windows")focusWin=state.windows[0] || null
        SystemState.watching = m === "controls"
        if (!was) shell.sound("open")
    }
    function hide() { if (!mode) return; mode = ""; state.open=false; creating = false; SystemState.watching = false; shell.sound("close") }
    function hidden(t) { return !!t.workspace && t.workspace.name === "special:martin-hidden" }
    function appId(t) { return t.wayland ? t.wayland.appId : (t.lastIpcObject.class || "") }
    function satellites(s) {
        const home = Missions.selector(s)
        return Missions.windowsOf(s).concat(Hyprland.toplevels.values.filter(t => hidden(t) && WindowMode.minimized[Missions.address(t)] === home)).filter(t=>mode!=="windows" || state.windows.includes(t))
    }
    readonly property var orbiting: Missions.list.reduce((all, s) => all.concat(satellites(s)), [])
    property var pending: null
    function enter(t) { pending = t; hide(); returnTo.restart() }
    Timer { id: returnTo; interval: 100; onTriggered: { WindowMode.focus(sky.pending); sky.pending = null } }
    function travel(s) { Missions.resume(s); hide() }

    Component.onCompleted:shell.registerRealmSheet(sky)
    Component.onDestruction:if(shell)shell.unregisterRealmSheet(sky)

    LazyLoader {
        active: sky.mode !== ""
        PanelWindow {
            id: win
            screen: sky.screenModel
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-sky"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"

            property real t: 0
            NumberAnimation on t { from: 0; to: 1; duration: Theme.slow * 1.4; easing.type: Easing.OutQuint }
            Component.onCompleted: { if(sky.mode!=="apps")keys.forceActiveFocus(); if (sky.creating) Qt.callLater(() => nameField.focusIt()) }

            // the sky's geometry; the atmosphere lens brings the light to the centre
            // narrow screens: the sky centres, the lens switch drops under the title, details go below
            readonly property bool compact: width < 1100
            property real cx: sky.mode === "controls" || compact ? width * 0.5 : width * 0.40
            Behavior on cx { enabled: win.t > 0.3; NumberAnimation { duration: Theme.slow; easing.type: Easing.InOutCubic } }
            readonly property real cy: compact ? (sky.mode === "controls" ? height * 0.58 : 190 + r + (sky.mode === "windows" ? 80 : 40)) : height * 0.57
            readonly property real r: (compact ? Math.min(width * 0.30, sky.mode === "controls" ? height * 0.30 : (height - 280) / 2 - (sky.mode === "windows" ? 75 : 40)) : Math.min(width * 0.25, height * 0.29)) * (0.86 + 0.14 * t)
            readonly property int slots: Math.max(5, sky.stars.length + (sky.mode === "missions" ? 1 : 0))
            function at(i) { const a = i * 2 * Math.PI / slots - Math.PI / 2; return Qt.point(cx + Math.cos(a) * r, cy + Math.sin(a) * r) }

            Rectangle { anchors.fill: parent; color: Theme.bg; opacity: win.t }
            Canvas {           // a still field of faint stars, the same every time
                anchors.fill: parent; opacity: win.t
                onWidthChanged: requestPaint(); onHeightChanged: requestPaint()
                onPaint: {
                    const g = getContext("2d"); g.reset(); let s = 7
                    const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647 }
                    for (let n = 0; n < 220; n++) {
                        g.globalAlpha = 0.08 + rnd() * 0.35; g.fillStyle = rnd() > 0.85 ? Theme.accent2 : Theme.ink
                        const z = rnd() > 0.95 ? 1.6 : 0.9
                        g.beginPath(); g.ellipse(rnd() * width, rnd() * height, z, z); g.fill()
                    }
                }
            }
            MouseArea { anchors.fill: parent; onClicked: sky.confirm ? sky.confirm = "" : sky.hide() }

            // orbits, constellation lines, and the threads from the light to each instrument
            Canvas {
                id: lines
                anchors.fill: parent; opacity: win.t
                property string lens: sky.mode
                onLensChanged: requestPaint()
                Connections { target: win; function onRChanged() { lines.requestPaint() } function onCxChanged() { lines.requestPaint() } }
                Connections { target: Missions; function onListChanged() { lines.requestPaint() } }
                onPaint: {
                    const g = getContext("2d"); g.reset(); g.strokeStyle = Theme.accent; g.lineWidth = 1
                    if (sky.mode === "controls") {
                        g.globalAlpha = 0.22; g.setLineDash([2, 6])
                        instruments.forEach(p => { g.beginPath(); g.moveTo(win.cx, win.cy); g.lineTo(win.cx + p[0] * win.r * 1.18, win.cy + p[1] * win.r * 0.62); g.stroke() })
                        g.setLineDash([])
                        for (let n = 0; n < 2; n++) { const rr = 132 + n * 22; g.globalAlpha = 0.10; g.beginPath(); g.ellipse(win.cx - rr, win.cy - rr, rr * 2, rr * 2); g.stroke() }
                        return
                    }
                    for (let n = 0; n < 3; n++) { const rr = win.r + n * 26; g.globalAlpha = 0.12 - n * 0.03; g.beginPath(); g.ellipse(win.cx - rr, win.cy - rr, rr * 2, rr * 2); g.stroke() }
                    g.globalAlpha = 0.14
                    for (let n = 0; n < 72; n++) {
                        const a = n * Math.PI / 36, rr = win.r + 64, k = n % 6 === 0 ? 10 : 4
                        g.beginPath(); g.moveTo(win.cx + Math.cos(a) * rr, win.cy + Math.sin(a) * rr); g.lineTo(win.cx + Math.cos(a) * (rr + k), win.cy + Math.sin(a) * (rr + k)); g.stroke()
                    }
                    g.globalAlpha = 0.28; g.beginPath()
                    for (let i = 0; i < sky.stars.length; i++) { const p = win.at(i); i === 0 ? g.moveTo(p.x, p.y) : g.lineTo(p.x, p.y) }
                    // close the figure only when no slot is empty, so no line cuts through the light
                    if (sky.stars.length > 2 && sky.stars.length === win.slots) { const p = win.at(0); g.lineTo(p.x, p.y) }
                    g.stroke()
                    if (sky.mode === "windows") {
                        g.globalAlpha = 0.16
                        for (let i = 0; i < sky.stars.length; i++) { const p = win.at(i); g.beginPath(); g.ellipse(p.x - 56, p.y - 56, 112, 112); g.stroke() }
                    }
                }
                readonly property var instruments: [[-1, -1], [1, -1], [-1, 1], [1, 1]]
            }

            // ---- the light at the centre --------------------------------------------------------
            Item {
                x: win.cx - 90; y: win.cy - 90; width: 180; height: 180
                scale: 0.7 + 0.3 * win.t
                Text { visible: sky.mode === "controls" || !win.compact; anchors.horizontalCenter: parent.horizontalCenter; y: sky.mode === "controls" ? -58 : -30; text: sky.mode === "controls" ? "ATMOSPHERE" : "YOUR SKY"; font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 2.5; color: Theme.dim }
                Canvas {        // battery as the light's own ring
                    id: charge
                    anchors.centerIn: parent; width: 236; height: 236; visible: sky.mode === "controls" && Now.batteryPct >= 0
                    property real pct: Now.batteryPct
                    onPctChanged: requestPaint()
                    onPaint: {
                        const g = getContext("2d"); g.reset(); g.lineWidth = 3; g.lineCap = "round"
                        g.strokeStyle = Theme.a(Theme.ink, 0.12); g.beginPath(); g.arc(118, 118, 110, 0, Math.PI * 2); g.stroke()
                        g.strokeStyle = pct < 20 ? Theme.neg : Theme.accent2; g.beginPath(); g.arc(118, 118, 110, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * pct / 100); g.stroke()
                    }
                }
                Orb {reducedMotion:Theme.reducedMotion; anchors.fill: parent; themeColors: Theme.c; showHud: false; sphereScale: 0.62; mode: Brain.live ? Brain.state : "idle"; level: Brain.link.level }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: sky.hide(); Accessible.role: Accessible.Button; Accessible.name: "Return to your sky" }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter; y: parent.height + (sky.mode === "controls" ? 46 : 10)
                    text: sky.mode === "controls" ? (Now.batteryPct >= 0 ? Math.round(Now.batteryPct) + "%" + (Now.charging ? " · charging" : "") : "Power connected") : Missions.currentName
                    font.family: Theme.display; font.pixelSize: Theme.font(sky.mode === "controls" ? 18 : 24); color: Theme.ink
                }
            }

            // ---- stars (chart and orbits) -------------------------------------------------------
            Repeater {
                id:starRepeater
                model: ["controls","apps"].includes(sky.mode) ? [] : sky.stars
                delegate: Item {
                    id: star
                    required property var modelData
                    required property int index
                    readonly property point p: win.at(index)
                    function rows() {let rows=[];for(let i=0;i<moonRepeater.count;i++){const moon=moonRepeater.itemAt(i);const p=moon.mapToItem(null,moon.width/2,moon.height/2);rows.push({address:Missions.address(moon.modelData),point:{x:p.x,y:p.y}})}return rows}
                    readonly property var moons: sky.satellites(modelData)
                    readonly property bool here: modelData === Missions.current
                    readonly property bool lit: (sky.mode === "missions" && sky.sel === index) || hover.containsMouse || drop.containsDrag
                    x: p.x; y: p.y
                    opacity: Math.max(0, Math.min(1, win.t * 2 - index * 0.08))
                    Rectangle {      // halo
                        anchors.centerIn: parent; width: star.lit ? 44 : 30; height: width; radius: width / 2
                        color: "transparent"; border.width: 1; border.color: Theme.a(star.here ? Theme.accent2 : Theme.accent, star.lit ? 0.8 : 0.25)
                        Behavior on width { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
                    }
                    Rectangle {      // the star; it grows with what orbits it
                        anchors.centerIn: parent; width: 10 + Math.min(10, star.moons.length * 2); height: width; radius: width / 2
                        color: star.here ? Theme.accent2 : Theme.accent
                        scale: star.lit ? 1.35 : 1
                        Behavior on scale { NumberAnimation { duration: Theme.base; easing.type: Easing.OutBack } }
                    }
                    Rectangle { anchors.centerIn: parent; width: 64; height: 64; radius: 32; color: Theme.accent; opacity: drop.containsDrag ? 0.18 : 0 }
                    MouseArea {
                        id: hover
                        anchors.centerIn: parent; width: 56; height: 56; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onContainsMouseChanged:if(containsMouse)sky.shell.sound("hover")
                        onClicked: {sky.sel=star.index;sky.creating=false;sky.selectedName=Missions.label(star.modelData);sky.confirm="";keys.forceActiveFocus()}
                        onDoubleClicked:sky.travel(star.modelData)
                        Accessible.role: Accessible.Button; Accessible.name: "Travel to " + Missions.label(star.modelData)
                    }
                    DropArea { id: drop; anchors.centerIn: parent; width: 120; height: 120; keys: ["martin-window"]; onDropped: e => { WindowMode.moveTo(sky.dragged, star.modelData); e.acceptProposedAction() } }
                    Column {
                        anchors.horizontalCenter: parent.horizontalCenter; y: sky.mode === "windows" ? 64 : 30; spacing: 3
                        Behavior on y { NumberAnimation { duration: Theme.base } }
                        Text { anchors.horizontalCenter: parent.horizontalCenter; text: Missions.label(star.modelData);width:170;elide:Text.ElideRight;horizontalAlignment:Text.AlignHCenter; font.family: Theme.display; font.pixelSize: Theme.font(16); color: Theme.ink }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: drop.containsDrag ? "RELEASE TO MOVE HERE" : star.here ? "YOU ARE HERE" : star.moons.length ? star.moons.length + " IN ORBIT" : "QUIET"
                            font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 1.5; color: star.here || drop.containsDrag ? Theme.accent2 : Theme.dim
                        }
                    }
                    // moons: every app this mission holds
                    Repeater {
                        id:moonRepeater
                        model: sky.mode === "windows" ? star.moons : []
                        delegate: Item {
                            id: moon
                            required property var modelData
                            required property int index
                            readonly property real a: index * 2 * Math.PI / Math.max(5, star.moons.length) - Math.PI / 2
                            readonly property bool away: sky.hidden(modelData)
                            readonly property bool on: sky.focusWin === modelData
                            x: Math.cos(a) * 56 - 19; y: Math.sin(a) * 56 - 19; width: 38; height: 38
                            scale: on ? 1.25 : 1
                            Behavior on scale { NumberAnimation { duration: Theme.fast; easing.type: Easing.OutBack } }
                            Rectangle {
                                anchors.fill: parent; radius: 19; color: Theme.surface
                                border.width: moon.on ? 2 : 1; border.color: moon.on ? Theme.accent : Theme.a(Theme.accent, moon.away ? 0.25 : 0.5)
                                opacity: moon.away ? 0.55 : 1
                            }
                            IconImage { anchors.centerIn: parent; implicitSize: 22; source: Apps.iconFor(sky.appId(moon.modelData)); opacity: moon.away ? 0.5 : 1 }
                            Rectangle { visible: moon.modelData.activated; anchors.right: parent.right; anchors.top: parent.top; width: 9; height: 9; radius: 4.5; color: Theme.accent2 }
                            SelectionHover {
                                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                drag.target: ghost; drag.threshold: 8
                                onPointerMoved: if (!state.cycling) { sky.focusWin = moon.modelData; sky.shell.sound("hover") }
                                onPressed: m => { sky.dragged = moon.modelData; const q = mapToItem(win.contentItem, m.x, m.y); ghost.x = q.x - 22; ghost.y = q.y - 22 }
                                onPositionChanged:event=> {trackPointer(event);if (drag.active) sky.dragging = true}
                                onReleased: { if (sky.dragging) ghost.Drag.drop(); sky.dragging = false }
                                onCanceled: sky.dragging = false
                                onClicked: sky.enter(moon.modelData)
                                Accessible.role: Accessible.Button; Accessible.name: (moon.away ? "Restore " : "Return to ") + (moon.modelData.title || "app")
                            }
                        }
                    }
                }
            }
            Item {         // the unborn star: name it and it begins
                id: unborn
                visible: sky.mode === "missions"
                readonly property point p: win.at(sky.stars.length)
                readonly property bool lit: sky.sel === sky.stars.length || pick.containsMouse
                x: p.x; y: p.y; opacity: win.t
                Canvas {
                    anchors.centerIn: parent; width: 48; height: 48
                    property bool lit: unborn.lit
                    onLitChanged: requestPaint()
                    onPaint: { const g = getContext("2d"); g.reset(); g.strokeStyle = Theme.accent; g.globalAlpha = lit ? 0.9 : 0.45; g.setLineDash([3, 4]); g.beginPath(); g.arc(24, 24, lit ? 21 : 14, 0, Math.PI * 2); g.stroke() }
                }
                Text { anchors.centerIn: parent; text: "+"; font.family: Theme.ui; font.pixelSize: Theme.font(18); color: Theme.accent }
                MouseArea { id: pick; anchors.centerIn: parent; width: 56; height: 56; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { sky.sel = sky.stars.length; sky.creating=true; nameField.focusIt() } }
                Text { anchors.horizontalCenter: parent.horizontalCenter; y: 30; text: "A NEW STAR"; font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 1.5; color: Theme.accent }
            }

            // ---- atmosphere: four instruments around the light ----------------------------------
            Repeater {
                model: sky.mode === "controls" ? ["wifi", "bluetooth", "sound", "light"] : []
                delegate: Item {
                    id: inst
                    required property string modelData
                    required property int index
                    readonly property var dir: lines.instruments[index]
                    x: win.cx + dir[0] * win.r * 1.18 - width / 2; y: win.cy + dir[1] * win.r * 0.62 - height / 2
                    width: 230; height: 200
                    opacity: Math.max(0, Math.min(1, win.t * 2 - index * 0.12))
                    Loader { anchors.fill: parent; sourceComponent: inst.modelData === "wifi" || inst.modelData === "bluetooth" ? signal : dial; property string kind: inst.modelData }
                }
            }
            Component {
                id: signal
                Column {
                    spacing: 8
                    readonly property bool wifi: parent.kind === "wifi"
                    readonly property bool on: wifi ? SystemState.wifiEnabled : !!SystemState.adapter && SystemState.adapter.enabled
                    readonly property bool can: !SystemState.testing && (wifi || !!SystemState.adapter)
                    MouseArea {
                        id: glyph
                        anchors.horizontalCenter: parent.horizontalCenter; width: 104; height: 104
                        hoverEnabled: true; cursorShape: parent.can ? Qt.PointingHandCursor : Qt.ArrowCursor; enabled: parent.can
                        onClicked: parent.wifi ? SystemState.toggleWifi() : SystemState.toggleBluetooth()
                        Accessible.role: Accessible.Button; Accessible.name: (parent.on ? "Turn off " : "Turn on ") + (parent.wifi ? "Wi-Fi" : "Bluetooth")
                        Rectangle { anchors.fill: parent; radius: 52; color: Theme.a(Theme.surface, 0.8); border.width: 1; border.color: Theme.a(Theme.accent, glyph.containsMouse ? 0.8 : parent.parent.on ? 0.5 : 0.2) }
                        Canvas {
                            anchors.fill: parent
                            property bool on: parent.parent.on
                            property bool wifi: parent.parent.wifi
                            onOnChanged: requestPaint()
                            onPaint: {
                                const g = getContext("2d"); g.reset(); g.strokeStyle = on ? Theme.accent : Theme.faint; g.fillStyle = g.strokeStyle; g.lineWidth = 2; g.lineCap = "round"
                                if (wifi) {
                                    for (let n = 1; n <= 3; n++) { g.globalAlpha = on ? 1 - n * 0.18 : 0.6; g.beginPath(); g.arc(52, 66, n * 11, -Math.PI * 0.78, -Math.PI * 0.22); g.stroke() }
                                    g.beginPath(); g.ellipse(49, 63, 6, 6); g.fill()
                                } else {
                                    g.globalAlpha = on ? 0.9 : 0.6; g.beginPath(); g.arc(52, 52, 22, 0, Math.PI * 2); g.stroke()
                                    for (let n = 0; n < 3; n++) { const a = n * 2.09 - 1.57; g.beginPath(); g.ellipse(52 + Math.cos(a) * 22 - 3.5, 52 + Math.sin(a) * 22 - 3.5, 7, 7); g.fill() }
                                    g.globalAlpha = on ? 0.35 : 0.2; g.beginPath(); g.arc(52, 52, 34, 0, Math.PI * 2); g.stroke()
                                }
                            }
                        }
                    }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: parent.wifi ? "Wi-Fi" : "Bluetooth"; font.family: Theme.display; font.pixelSize: Theme.font(20); color: Theme.ink }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter; width: 230; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                        text: SystemState.testing ? "Preview · hardware untouched"
                            : parent.wifi ? (SystemState.wifiEnabled ? SystemState.connection : "Off · click the signal to turn on")
                            : !SystemState.adapter ? "No Bluetooth adapter" : SystemState.adapter.enabled ? (SystemState.paired.filter(d => d.connected).map(d => d.name).join(" · ") || "On · nothing connected") : "Off · click the signal to turn on"
                        font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft
                    }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter; spacing: 14
                        Repeater {
                            model: parent.parent.wifi ? [["Find Wi-Fi", "kcm_mobile_wifi"], ["Network & VPN", "kcm_networkmanagement"]] : [["Pair a device", "kcm_bluetooth"]]
                            Link { required property var modelData; text: modelData[0]; onClicked: SystemState.settings(modelData[1]) }
                        }
                    }
                }
            }
            Component {
                id: dial
                Column {
                    spacing: 8
                    readonly property bool sound: parent.kind === "sound"
                    readonly property real value: sound ? Now.volume : Now.brightness
                    function set(v) { if (SystemState.testing) return; v = Math.max(0, Math.min(1, v)); sound ? Now.setVolume(v) : Now.setBrightness(v) }
                    MouseArea {
                        id: knob
                        anchors.horizontalCenter: parent.horizontalCenter; width: 104; height: 104
                        hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        function pick(m) {        // 270° of travel, starting bottom-left
                            let a = Math.atan2(m.y - 52, m.x - 52) * 180 / Math.PI - 135
                            while (a < 0) a += 360
                            if (a <= 270) parent.set(a / 270)
                        }
                        onPressed: m => pick(m)
                        onPositionChanged: m => { if (pressed) pick(m) }
                        onWheel: w => parent.set(parent.value + (w.angleDelta.y > 0 ? 0.05 : -0.05))
                        Accessible.role: Accessible.Slider; Accessible.name: parent.sound ? "Volume" : "Brightness"
                        Canvas {
                            anchors.fill: parent
                            property real v: parent.parent.value
                            property bool muted: parent.parent.sound && Now.muted
                            onVChanged: requestPaint(); onMutedChanged: requestPaint()
                            onPaint: {
                                const g = getContext("2d"); g.reset(); g.lineCap = "round"; g.lineWidth = 4
                                const s = Math.PI * 0.75, e = s + Math.PI * 1.5
                                g.strokeStyle = Theme.a(Theme.ink, 0.12); g.beginPath(); g.arc(52, 52, 44, s, e); g.stroke()
                                g.strokeStyle = muted ? Theme.faint : Theme.accent; g.beginPath(); g.arc(52, 52, 44, s, s + Math.PI * 1.5 * v); g.stroke()
                                const k = s + Math.PI * 1.5 * v; g.fillStyle = muted ? Theme.faint : Theme.accent2
                                g.beginPath(); g.ellipse(52 + Math.cos(k) * 44 - 5, 52 + Math.sin(k) * 44 - 5, 10, 10); g.fill()
                            }
                        }
                        Text { anchors.centerIn: parent; text: parent.parent.sound && Now.muted ? "muted" : Math.round(parent.parent.value * 100) + "%"; font.family: Theme.display; font.pixelSize: Theme.font(parent.parent.sound && Now.muted ? 15 : 22); color: Theme.ink }
                    }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: parent.sound ? "Sound" : "Light"; font.family: Theme.display; font.pixelSize: Theme.font(20); color: Theme.ink }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: SystemState.testing ? "Preview · hardware untouched" : "Drag around the dial, or scroll"; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft }
                    Row {
                        anchors.horizontalCenter: parent.horizontalCenter; spacing: 14
                        Link { visible: parent.parent.sound; text: Now.muted ? "Unmute" : "Mute"; onClicked: if (!SystemState.testing) Now.toggleMute() }
                        Link { text: parent.parent.sound ? "Audio devices" : "Battery & power"; onClicked: SystemState.settings(parent.parent.sound ? "kcm_pulseaudio" : "kcm_powerdevilprofilesconfig") }
                    }
                }
            }

            // ---- header and lens switch ---------------------------------------------------------
            Column {
                x: 48; y: 40; spacing: 10; opacity: win.t
                Text { text: sky.mode === "missions" ? "T H E   C H A R T" : sky.mode === "windows" ? "I N   O R B I T" : sky.mode==="apps" ? "T O O L S" : "A T M O S P H E R E"; font.family: Theme.mono; font.pixelSize: Theme.font(11); color: Theme.accent }
                Text { text: sky.mode === "missions" ? "Your sky, up close." : sky.mode === "windows" ? "What's in orbit." : sky.mode==="apps" ? "Tools for exploration." : "Signals & atmosphere."; font.family: Theme.display; font.pixelSize: Theme.font(38); color: Theme.ink }
                Text {
                    width: win.width - 96; wrapMode: Text.WordWrap
                    text: sky.mode === "missions" ? "Each star is a mission. Click to inspect, double-click to travel, or name the empty one to begin."
                        : sky.mode === "windows" ? "Every open app circles its mission. Click one to return; drag it to another star to move it."
                        : sky.mode==="apps" ? "Find an application by name or capability." : "What connects you to the world, gathered around the light."
                    font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.dim
                }
            }
            Row {
                x: win.compact ? 48 : win.width - width - 40; y: win.compact ? 150 : 40; spacing: 26; opacity: win.t
                Repeater {
                    model: [["missions", "Chart"], ["windows", "Orbits"], ["apps","Tools"], ["controls", "Atmosphere"]]
                    delegate: MouseArea {
                        id: lens
                        required property var modelData
                        readonly property bool on: sky.mode === modelData[0]
                        width: lensText.implicitWidth; height: 40; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: if (!on) { sky.show(modelData[0]); sky.shell.sound("select") }
                        Accessible.role: Accessible.Button; Accessible.name: modelData[1]
                        Text { id: lensText; anchors.verticalCenter: parent.verticalCenter; text: "✦  " + lens.modelData[1]; font.family: Theme.ui; font.pixelSize: Theme.font(14); color: lens.on ? Theme.ink : lens.containsMouse ? Theme.soft : Theme.dim }
                        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1.5; color: Theme.accent2; opacity: lens.on ? 1 : 0; Behavior on opacity { NumberAnimation { duration: Theme.fast } } }
                    }
                }
                ActionButton { text:"Bundles";visible:sky.mode==="windows";onClicked:sky.shell.openBundles() }
                ActionButton { text: "Return"; onClicked: sky.hide() }
            }

            // ---- the reading on the right (chart and orbits) ------------------------------------
            Item {
                id: reading
                Keys.onEscapePressed:sky.confirm ? sky.confirm="" : sky.hide()
                // on a narrow screen the reading floats up as a card only when it is needed
                readonly property bool needed: (sky.mode === "missions") || (sky.mode === "windows" && !!sky.focusWin) || sky.confirm === "fade"
                visible: !["controls","apps"].includes(sky.mode) && (!win.compact || needed)
                readonly property real need: starCol.visible ? starCol.implicitHeight : newCol.visible ? newCol.implicitHeight : orbitCol.implicitHeight
                x: win.compact ? 44 : win.width * 0.70; y: win.compact ? win.height - need - 44 : win.height * 0.25
                width: win.compact ? win.width - 88 : win.width * 0.25; height: win.compact ? need : win.height * 0.62
                Rectangle { visible: win.compact; z: -1; anchors.fill: parent; anchors.margins: -22; radius: 20; color: Theme.surface; border.width: 1; border.color: Theme.a(Theme.accent, 0.3) }
                opacity: win.t
                readonly property var star: sky.sel < sky.stars.length ? sky.stars[sky.sel] : null
                MissionEditor {
                    id:starCol;width:parent.width;height:win.compact ? Math.min(450,win.height-230) : win.height*.62
                    implicitHeight:height
                    visible:sky.mode==="missions" && !!reading.star
                    host:sky;noun:"star"
                }
                Column {     // the unborn star
                    id: newCol
                    width: parent.width; spacing: 16
                    visible: sky.mode === "missions" && !reading.star
                    Text { text: "A NEW STAR"; color: Theme.accent2; font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 2 }
                    Text { width: parent.width; text: "Name what you're becoming."; color: Theme.ink; font.family: Theme.display; font.pixelSize: Theme.font(win.compact ? 24 : 32); wrapMode: Text.WordWrap }
                    Field { id: nameField; width: parent.width; hint: "Name it…"; big: true; onAccepted: win.create(); onEdited: sky.error = "" }
                    Field { id: goalField; width: parent.width; hint: "What is it for? (optional)"; onAccepted: win.create() }
                    ActionButton { id: lightIt; text: "Light it"; primary: true; onClicked: win.create() }
                    Text { width: parent.width; visible: !!sky.error; text: sky.error; wrapMode: Text.WordWrap; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.neg }
                }
                Column {     // orbits: the app under the pointer, or the whole field
                    id: orbitCol
                    width: parent.width; spacing: 14
                    visible: sky.mode === "windows"
                    readonly property var w: sky.focusWin
                    Text { text: !parent.w ? "ORBITS" : sky.hidden(parent.w) ? "RESTING" : parent.w.activated ? "IN FOCUS" : "IN ORBIT"; color: Theme.accent2; font.family: Theme.mono; font.pixelSize: Theme.font(10); font.letterSpacing: 2 }
                    Rectangle {
                        visible: !!parent.w; width: parent.width; height: width * 0.6; radius: 12; color: Theme.view; clip: true
                        border.width: 1; border.color: Theme.a(Theme.accent, 0.3)
                        ScreencopyView {
                            id: shot; anchors.centerIn: parent
                            width: sourceSize.width > 0 ? Math.min(parent.width, parent.height * sourceSize.width / sourceSize.height) : parent.width
                            height: sourceSize.height > 0 ? Math.min(parent.height, parent.width * sourceSize.height / sourceSize.width) : parent.height
                            captureSource: sky.focusWin ? sky.focusWin.wayland : null; live: true; paintCursor: false
                        }
                        IconImage { anchors.centerIn: parent; implicitSize: 48; visible: !shot.hasContent && !!sky.focusWin; source: sky.focusWin ? Apps.iconFor(sky.appId(sky.focusWin)) : "" }
                    }
                    Text { visible: !!parent.w; width: parent.width; text: parent.w ? parent.w.title || "Untitled app" : ""; elide: Text.ElideRight; font.family: Theme.display; font.pixelSize: Theme.font(20); color: Theme.ink }
                    Text { visible: !!parent.w; text: parent.w ? (sky.hidden(parent.w) ? "Resting, away from " : "Circling ") + Missions.label(parent.w.workspace && !sky.hidden(parent.w) ? parent.w.workspace : sky.stars.find(s => Missions.selector(s) === WindowMode.minimized[Missions.address(parent.w)])) : ""; font.family: Theme.ui; font.pixelSize: Theme.font(12); color: Theme.soft }
                    Row {
                        visible: !!parent.w; spacing: 8
                        ActionButton { text: parent.parent.w && sky.hidden(parent.parent.w) ? "Bring it back" : "Return to it"; primary: true; onClicked: sky.enter(parent.parent.w) }
                        ActionButton { visible: !!parent.parent.w && !sky.hidden(parent.parent.w); text: "Rest"; onClicked: WindowMode.minimize(parent.parent.w) }
                        ActionButton { text: "Close"; onClicked: { Hyprland.dispatch("closewindow " + Missions.address(parent.parent.w)); sky.focusWin = null } }
                    }
                    Text { visible: !parent.w; width: parent.width; wrapMode: Text.WordWrap; text: sky.orbiting.length ? sky.orbiting.length + (sky.orbiting.length === 1 ? " app" : " apps") + " in orbit across your sky." : "Nothing in orbit yet."; font.family: Theme.display; font.pixelSize: Theme.font(26); color: Theme.ink }
                    Text { visible: !parent.w; width: parent.width; wrapMode: Text.WordWrap; text: sky.orbiting.length ? "Hover an app to see it live. Faint ones are resting; click to bring them back." : "Open an app and it will circle the star you're on."; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.soft }
                    ActionButton { visible: !parent.w && !sky.orbiting.length; text: "Open an app"; primary: true; onClicked: { sky.hide(); sky.shell.openApps() } }
                    Rectangle { visible: !parent.w; width: parent.width; height: 1; color: Theme.a(Theme.line, 0.22) }
                    Text { visible: !parent.w; text: "HOW " + Missions.currentName.toUpperCase() + " HOLDS ITS APPS"; font.family: Theme.mono; font.pixelSize: Theme.font(9); font.letterSpacing: 1.5; color: Theme.dim }
                    Row {
                        visible: !parent.w; spacing: 8
                        ActionButton { text: "Tiles"; primary: WindowMode.style === "tiles"; onClicked: WindowMode.choose("tiles") }
                        ActionButton { text: "Free windows"; primary: WindowMode.style === "free"; onClicked: WindowMode.choose("free") }
                    }
                }
            }

            Row {        // narrow screens: the star in the light, as one line
                visible: win.compact && sky.mode !== "controls" && !reading.needed
                anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 30; spacing: 14
                Text { anchors.verticalCenter: parent.verticalCenter; text: sky.mode === "windows" ? (sky.orbiting.length + " in orbit") : Missions.label(reading.star); font.family: Theme.display; font.pixelSize: Theme.font(20); color: Theme.ink }
                ActionButton { visible: sky.mode === "missions"; text: reading.star === Missions.current ? "Stay here" : "Travel here"; primary: true; onClicked: sky.travel(reading.star) }
                ActionButton { visible: sky.mode === "missions"; text: "See its orbit"; onClicked: sky.show("windows") }
                ActionButton { visible: sky.mode === "windows"; text: WindowMode.style === "free" ? "Free windows" : "Tiles"; onClicked: WindowMode.choose(WindowMode.style === "free" ? "tiles" : "free") }
            }

            WindowArrangement {
                visible:sky.mode==="windows"
                width:win.compact ? Math.min(500,win.width-80) : win.width*0.28
                x:win.compact ? (win.width-width)/2 : win.width*0.66
                y:win.height-height-(win.compact ? 80 : 28)
            }
            // ---- atmosphere footer: the rest of your space --------------------------------------
            Column {
                visible: sky.mode === "controls"
                anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 34
                spacing: 12; opacity: win.t
                Flow {
                    width:Math.min(win.width-80,1040)
                    anchors.horizontalCenter: parent.horizontalCenter; spacing: 22; visible: !sky.confirm
                    Link { text: "Lock"; onClicked: sky.shell.lock() }
                    Link { text: "Sleep"; onClicked: sky.confirm = "sleep" }
                    Link { text: "Log out"; onClicked: sky.confirm = "logout" }
                    Link { text: "Restart"; onClicked: sky.confirm = "reboot" }
                    Link { text: "Shut down"; onClicked: sky.confirm = "poweroff" }
                    Text { text: "·"; color: Theme.faint; font.pixelSize: Theme.font(13) }
                    Link { text: "Staging shelf"; onClicked: sky.shell.openShelf() }
                    Link { text: "Clipboard"; onClicked: sky.shell.openDeskTools("clipboard") }
                    Link { text: "Screenshot"; onClicked: sky.shell.openDeskTools("capture") }
                    Link { text: "Change realm"; onClicked: sky.shell.openPicker() }
                    Link { text: "Getting started"; onClicked: sky.shell.openGuide() }
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter; spacing: 12; visible: !!sky.confirm
                    Text { anchors.verticalCenter: parent.verticalCenter; text: sky.confirm === "sleep" ? "Lock and let the computer sleep?" : "Save your work first. Open apps will close."; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.neu }
                    ActionButton { text: "Cancel"; onClicked: sky.confirm = "" }
                    ActionButton {
                        text: "Continue"; primary: true
                        onClicked: {
                            const act = sky.confirm; sky.confirm = ""; sky.hide()
                            if (act === "logout") Quickshell.execDetached(["hyprctl", "dispatch", "exit"])
                            else if (act === "sleep") sky.shell.sleep()
                            else Quickshell.execDetached(["systemctl", act])
                        }
                    }
                }
            }

            Rectangle {      // a moon in your hand while you carry it to another star
                id: ghost
                width: 44; height: 44; radius: 22; visible: sky.dragging; z: 100
                color: Theme.surface; border.width: 2; border.color: Theme.accent2
                Drag.active: sky.dragging; Drag.source: sky.dragged; Drag.keys: ["martin-window"]; Drag.hotSpot.x: 22; Drag.hotSpot.y: 22
                IconImage { anchors.centerIn: parent; implicitSize: 24; source: sky.dragged ? Apps.iconFor(sky.appId(sky.dragged)) : "" }
            }

            function create() {
                const name = nameField.text.trim()
                if (!name) { sky.error = "Give your star a name first."; nameField.focusIt(); return }
                if (!Missions.validName(name)) { sky.error = "Use a name with words. Avoid commas and semicolons."; nameField.focusIt(); return }
                if(Missions.list.some(w=>Missions.label(w)===name)){sky.error="That star already exists. Choose another name.";return}
                if (Missions.begin(name, goalField.text.trim())) { sky.shell.sound("launch"); sky.hide() }
            }

            Item {
                id: keys
                focus: true
                Keys.onPressed: e => {
                    const total = sky.stars.length + 1
                    if (e.key === Qt.Key_Escape) { sky.confirm ? sky.confirm = "" : sky.hide() }
                    else if (sky.mode === "missions" && (e.key === Qt.Key_Right || e.key === Qt.Key_Down || e.key === Qt.Key_Tab)) { sky.sel = (sky.sel + 1) % total; sky.shell.sound("select") }
                    else if (sky.mode === "missions" && (e.key === Qt.Key_Left || e.key === Qt.Key_Up || e.key === Qt.Key_Backtab)) { sky.sel = (sky.sel - 1 + total) % total; sky.shell.sound("select") }
                    else if (sky.mode === "missions" && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)) { if (reading.star) sky.travel(reading.star); else nameField.focusIt() }
                    else if (sky.mode === "missions" && e.text && e.text.length === 1 && e.text > " ") { sky.sel = sky.stars.length; sky.creating=true; nameField.focusIt(); nameField.text += e.text }
                    else if (sky.mode === "windows" && (e.key===Qt.Key_Tab || e.key===Qt.Key_Backtab) && (e.modifiers & Qt.AltModifier)) {state.cycle(!!(e.modifiers & Qt.ShiftModifier));sky.focusWin=state.windows[state.selected] || null;sky.reveal(sky.focusWin)}
                    else if (sky.mode === "windows" && (e.key===Qt.Key_Home || e.key===Qt.Key_End)) {state.selected=e.key===Qt.Key_Home ? 0 : Math.max(0,state.windows.length-1);sky.focusWin=state.windows[state.selected] || null;sky.reveal(sky.focusWin)}
                    else if (sky.mode === "windows" && sky.orbiting.length && (e.key === Qt.Key_Right || e.key === Qt.Key_Left)) {
                        const i = state.windows.indexOf(sky.focusWin), n = state.windows.length
                        state.selected=((i<0 ? -1 : i)+(e.key===Qt.Key_Right ? 1 : -1)+n)%n;sky.focusWin=state.windows[state.selected];sky.reveal(sky.focusWin);sky.shell.sound("select")
                    }
                    else if (sky.mode === "windows" && sky.focusWin && (e.key === Qt.Key_Return || e.key === Qt.Key_Enter)) sky.enter(sky.focusWin)
                    e.accepted = true
                }
                Keys.onReleased:e=>{if(e.key===Qt.Key_Alt && state.cycling)sky.enter(state.windows[state.selected])}
            }
            Rectangle {
                visible:sky.mode==="apps";x:48;y:win.compact ? 210 : 170;width:win.width-96;height:win.height-y-48;radius:20;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.accent,.2)
                Loader {anchors.fill:parent;anchors.margins:24;active:sky.mode==="apps";sourceComponent:Component {AppLibrary {shell:sky.shell;onOpened:sky.hide()}}}
                Keys.onEscapePressed:sky.hide()
            }
            Row {
                visible:["missions","windows"].includes(sky.mode) && sky.pageCount>1;x:48;y:win.height-52;spacing:12
                ActionButton {id:previousStars;text:"Previous stars";enabled:sky.chartPage>0;onClicked:sky.pageTo(sky.chartPage-1)}
                Text {anchors.verticalCenter:parent.verticalCenter;text:"CHART "+(sky.chartPage+1)+" / "+sky.pageCount;font.family:Theme.mono;font.pixelSize:Theme.font(10);color:Theme.dim}
                ActionButton {id:nextStars;text:"Next stars";enabled:sky.chartPage+1<sky.pageCount;onClicked:sky.pageTo(sky.chartPage+1)}
            }
            Shortcut {sequence:"Escape";onActivated:sky.confirm ? sky.confirm="" : sky.hide()}
            Timer {
                interval:200;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                onTriggered: {
                    const point=item=> {const p=item.mapToItem(null,item.width/2,item.height/2);return {x:p.x,y:p.y}}
                    if(sky.creating)sky.testGeometry={name:point(nameField),goal:point(goalField),create:point(lightIt),error:sky.error,creating:true,mode:sky.mode,confirm:sky.confirm}
                    let rows=[];for(let i=0;i<starRepeater.count;i++)rows=rows.concat(starRepeater.itemAt(i).rows())
                    sky.windowState.testGeometry={ready:keys.activeFocus,rows:rows,page:sky.chartPage,pages:sky.pageCount,selected:state.selected,cycling:state.cycling,order:state.windows.map(w=>Missions.address(w)),focus:sky.focusWin ? Missions.address(sky.focusWin) : "",preview:shot.hasContent,selectedAddress:state.selectedAddress}
                    sky.navigationGeometry={page:sky.chartPage,pages:sky.pageCount,next:point(nextStars),previous:point(previousStars),names:sky.stars.map(s=>Missions.label(s))}
                }
            }
        }
    }

    component Link: DetailLink {}
    component Field: Item {
        id: field
        property string hint
        property bool big: false
        property alias text: input.text
        signal accepted()
        signal edited()
        function focusIt() { input.forceActiveFocus() }
        implicitHeight: big ? 48 : 38
        TextInput {
            id: input
            anchors.fill: parent; verticalAlignment: TextInput.AlignVCenter; clip: true; activeFocusOnPress: true
            font.family: field.big ? Theme.display : Theme.ui; font.pixelSize: Theme.font(field.big ? 24 : 14); color: Theme.ink
            selectByMouse: true
            onAccepted: field.accepted()
            onTextEdited: field.edited()
            Keys.onEscapePressed: sky.hide()
            Text { anchors.verticalCenter: parent.verticalCenter; visible: !input.text; text: field.hint; font: input.font; color: Theme.dim }
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: input.activeFocus ? Theme.accent : Theme.a(Theme.line, 0.3) }
    }
}
