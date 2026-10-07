// The picker (Super+T): choose how you live with MARTIN. Seven realms as posters, each in
// its own type and light. Hover or click to preview; double-click or Enter to travel.
// Preview resources stay resident, with only two full-screen backdrop textures.
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../services"

Scope {
    id: pk
    property var screenModel:Quickshell.screens[0]
    property var shell
    property bool open: false
    function previewState() { return {open: open, selected: win.sel, backdropPending: backdrop.pending, imageCount: 2} }
    function toggle() { open = !open; shell.sound(open ? "open" : "close") }
    readonly property string base: Theme.root + "/identity/themes/"
    readonly property var realms: [
        { id: "halo", kname: "MartinOS-Halo", how: "Talk. Everything is a conversation.",
          lines: ["One floating halo is the whole interface", "Ask, open, or begin a mission in one line", "Liquid glass; the light rises when he speaks"] },
        { id: "monolith", kname: "MartinOS-Monolith", how: "Your day is a line. MARTIN marks it.",
          lines: ["A spine of the day: done · now · next", "Black, white, one red signal for live", "Dot-matrix time, mono type, exact motion"] },
        { id: "solace", kname: "MartinOS-Solace", how: "Nothing, until it matters.",
          lines: ["A sentence and the time; the rest waits", "Warm paper, serif voice, soft motion", "Protects your focus; counts interruptions"] },
        { id: "vanguard", kname: "MartinOS-Vanguard", how: "Your agents are crew. You give the orders.",
          lines: ["Crew channels with live telemetry", "Dispatch missions, clear approvals", "Amber phosphor, cut corners, command line"] },
        { id:"atlas", kname:"MartinOS-Atlas", how:"Your work has a geography.", lines:["Drag missions into a personal map", "Live apps inside each place", "Cartographic light; teal and brass"] },
        { id:"tide", kname:"MartinOS-Tide", how:"One intention. Room to breathe.", lines:["A quiet interval for your current goal", "Activity gathers at the shore", "Sea glass, soft horizons, serif type"] },
        { id:"observatory", kname:"MartinOS-Observatory", how:"A constellation of things becoming.", lines:["Travel between mission stars", "Hover to read their purpose", "Violet night; warm celestial signals"] }]

    // Resident previews avoid asynchronous FileView/Loader teardown on every open.
    PanelWindow {
            screen:pk.screenModel
        id: win
        visible: pk.open || t > 0
        anchors { top: true; bottom: true; left: true; right: true }
        exclusionMode: ExclusionMode.Ignore
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "martin-picker"
        WlrLayershell.keyboardFocus: pk.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        color: "transparent"
        property int sel: Math.max(0, pk.realms.findIndex(r => r.id === Theme.id))
        property real t: 0
        readonly property real cardWidth: Math.min(264, (width - 128 - 60) / 4)
        readonly property real cardHeight: Math.min(264, (height - 274) / 2)
        Connections {
            target: pk
            function onOpenChanged() {
                if (pk.open) {
                    tOut.stop()
                    win.sel = Math.max(0, pk.realms.findIndex(r => r.id === Theme.id))
                    tIn.restart()
                    keys.forceActiveFocus()
                } else {
                    tIn.stop()
                    tOut.restart()
                }
            }
        }
        NumberAnimation { id: tIn; target: win; property: "t"; to: 1; duration: Theme.motion(360); easing.type: Easing.OutCubic }
        NumberAnimation { id: tOut; target: win; property: "t"; to: 0; duration: Theme.motion(160); easing.type: Easing.InCubic }
        function select(index) {
            if (sel === index) return
            sel = index
            pk.shell.sound("select")
        }
        function apply(index) {
            const realm = pk.realms[index]
            if (realm.id !== Theme.id) {
                pk.shell.sound("launch")
                Quickshell.execDetached([Theme.root + "/os/bin/martin-experience", realm.id])
            }
            pk.open = false
        }
        Rectangle { anchors.fill: parent; color: "#08090d"; opacity: win.t }
        // Two bounded textures crossfade only after the next wallpaper is decoded.
        // Brief hover intent prevents rapid pointer travel queuing seven decodes.
        Item {
            id: backdrop
            anchors.fill: parent
            opacity: win.t
            property int front: 0
            property bool pending: false
            property bool transitioning: false
            function path(index) {
                const realm = pk.realms[index]
                return "file://" + pk.base + realm.id + "/wallpaper/" + realm.kname + "/contents/images/1920x1080.png"
            }
            function prepare() {
                if (transitioning) return
                const next = front === 0 ? backgroundB : backgroundA
                pending = true
                next.source = path(win.sel)
                if (next.status === Image.Ready) ready(next)
            }
            function ready(next) {
                if (!pending || next.source.toString() !== path(win.sel)) return
                pending = false
                front = next === backgroundA ? 0 : 1
                transitioning = true
                fadeComplete.restart()
            }
            Connections { target: win; function onSelChanged() { previewIntent.restart() } }
            Timer { id: previewIntent; interval: 90; onTriggered: backdrop.prepare() }
            Timer {
                id: fadeComplete; interval: 430
                onTriggered: {
                    backdrop.transitioning = false
                    const current = backdrop.front === 0 ? backgroundA : backgroundB
                    if (current.source.toString() !== backdrop.path(win.sel)) backdrop.prepare()
                }
            }
            Image {
                id: backgroundA
                anchors.fill: parent
                source: backdrop.path(Math.max(0, pk.realms.findIndex(r => r.id === Theme.id)))
                fillMode: Image.PreserveAspectCrop; asynchronous: true
                sourceSize.width: Math.min(1920, Math.max(1, win.width))
                opacity: backdrop.front === 0 ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.motion(420); easing.type: Easing.InOutCubic } }
                onStatusChanged: if (status === Image.Ready) backdrop.ready(backgroundA)
            }
            Image {
                id: backgroundB
                anchors.fill: parent
                fillMode: Image.PreserveAspectCrop; asynchronous: true
                sourceSize.width: Math.min(1920, Math.max(1, win.width))
                opacity: backdrop.front === 1 ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: Theme.motion(420); easing.type: Easing.InOutCubic } }
                onStatusChanged: if (status === Image.Ready) backdrop.ready(backgroundB)
            }
        }
        Rectangle {
            anchors.fill: parent
            opacity: win.t
            gradient: Gradient {
                GradientStop { position: 0; color: "#cc08090d" }
                GradientStop { position: .5; color: "#8508090d" }
                GradientStop { position: 1; color: "#e608090d" }
            }
        }
        Column {
            anchors.centerIn: parent
            spacing: 22
            opacity: win.t
            transform: Translate { y: (1 - win.t) * 12 }
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 6
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "MARTIN  /  REALMS"
                    font.family: "Geist Mono"; font.pixelSize: Theme.font(10); font.letterSpacing: 2.5
                    color: "#9299ab"
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "Choose your realm"
                    font.family: "Geist"; font.pixelSize: Theme.font(30); font.weight: Font.Medium; font.letterSpacing: -.8
                    color: "#f4f5fa"
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "A different atmosphere. The same work, right where you left it."
                    font.family: "Geist"; font.pixelSize: Theme.font(12); color: "#a6acbb"
                }
            }
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 20
                Repeater {
                    model: [4, 3]
                    Row {
                        id: posterRow
                        required property int index
                        required property int modelData
                        anchors.horizontalCenter: parent.horizontalCenter
                        spacing: 20
                        Repeater {
                            model: posterRow.modelData
                            delegate: Poster {
                                required property int index
                                readonly property int realmIndex: posterRow.index * 4 + index
                                width: win.cardWidth; height: win.cardHeight
                                realm: pk.realms[realmIndex]; idx: realmIndex
                                selected: win.sel === realmIndex; current: Theme.id === realm.id
                                appear: 1
                                onHoveredIn: win.select(realmIndex)
                                onSelectedIn: win.select(realmIndex)
                                onChosen: win.apply(realmIndex)
                            }
                        }
                    }
                }
            }
            Column {
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 14
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(760, win.width - 100)
                    horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight
                    text: pk.realms[win.sel].lines[0] + "  ·  " + pk.realms[win.sel].lines[1]
                    font.family: "Geist"; font.pixelSize: Theme.font(12); color: "#bdc2cf"
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 20
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        text: "← →  preview   ·   double-click to enter   ·   Esc  close"
                        font.family: "Geist Mono"; font.pixelSize: Theme.font(10); color: "#858da0"
                    }
                    ActionButton {
                        text: pk.realms[win.sel].id === Theme.id ? "Keep " + Theme.name : "Enter " + pk.realms[win.sel].id.charAt(0).toUpperCase() + pk.realms[win.sel].id.slice(1) + "  ↵"
                        onClicked: win.apply(win.sel)
                    }
                }
            }
        }
        ActionButton { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 18; opacity: win.t; enabled: pk.open; text: "Close  ×"; onClicked: pk.open = false }
        Item {
            id: keys
            focus: true
            Keys.onPressed: event => {
                if (event.key === Qt.Key_Escape) pk.open = false
                else if (event.key === Qt.Key_Right) win.select((win.sel + 1) % pk.realms.length)
                else if (event.key === Qt.Key_Left) win.select((win.sel + pk.realms.length - 1) % pk.realms.length)
                else if (event.key === Qt.Key_Down) win.select(Math.min(pk.realms.length - 1, win.sel + 4))
                else if (event.key === Qt.Key_Up) win.select(Math.max(0, win.sel - 4))
                else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) win.apply(win.sel)
                else return
                event.accepted = true
            }
        }
    }

    component Poster: MouseArea {
        id: p
        property var realm
        property int idx
        property bool selected
        property bool current
        property real appear: 1
        signal hoveredIn()
        signal chosen()
        signal selectedIn()
        property var tk: ({})
        readonly property var c: tk.c || ({})
        readonly property var ty: tk.type || ({})
        function fade(a) { const b = Qt.lighter(c.bg || "#000", 1); return Qt.rgba(b.r, b.g, b.b, a) }
        FileView {
            path: pk.base + p.realm.id + "/shell/theme.json"
            onLoaded: { try { p.tk = JSON.parse(text()) } catch (e) { } }
        }
        Accessible.role: Accessible.Button
        Accessible.name: (p.tk.name || p.realm.id) + ". " + p.realm.how + (p.current ? ". Current realm" : "")
        Accessible.description: "Click to preview. Double-click or press Enter to enter this realm."
        Accessible.onPressAction: p.selectedIn()
        hoverEnabled: true
        onContainsMouseChanged: if (containsMouse) p.hoveredIn()
        onClicked: p.selectedIn()
        onDoubleClicked: p.chosen()
        cursorShape: Qt.PointingHandCursor
        opacity: appear
        transform: Translate { y: p.selected ? -4 : 0; Behavior on y { NumberAnimation { duration: Theme.motion(220); easing.type: Easing.OutCubic } } }

        scale: p.selected ? 1.012 : 1
        Behavior on scale { NumberAnimation { duration: Theme.motion(260); easing.type: Easing.OutCubic } }

        RectangularShadow {
            anchors.fill: parent
            radius: frame.radius; blur: 28; spread: -6; offset.y: 12
            color: Qt.rgba(0, 0, 0, p.selected ? 0.7 : 0.45)
        }
        ClippingRectangle {
            id: frame
            anchors.fill: parent
            radius: p.realm.id === "monolith" ? 0 : p.realm.id === "vanguard" ? 4 : 28
            color: p.c.bg || "#000"
            Image {
                anchors.fill: parent
                source: "file://" + pk.base + p.realm.id + "/wallpaper/" + p.realm.kname + "/contents/images/1920x1080.png"
                fillMode: Image.PreserveAspectCrop
                sourceSize.width: 512
                asynchronous: true
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "transparent" }
                    GradientStop { position: p.realm.id === "monolith" ? 0.3 : 0.45; color: Qt.rgba(0, 0, 0, 0) }
                    GradientStop { position: 0.6; color: p.fade(p.realm.id === "monolith" ? 0.85 : 0.72) }
                    GradientStop { position: 1.0; color: p.fade(0.96) }
                }
            }
            // a glimpse of each realm's interface, in its own language
            Loader {
                anchors { top: parent.top; left: parent.left; right: parent.right; bottom: info.top; bottomMargin: 6 }
                clip: true
                sourceComponent: ["atlas","tide","observatory"].indexOf(p.realm.id)>=0 ? newGlimpse : p.realm.id === "halo" ? haloGlimpse : p.realm.id === "monolith" ? monoGlimpse : p.realm.id === "solace" ? solaceGlimpse : vanguardGlimpse
            }
            Column {
                id: info
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 18
                spacing: 6
                Text {
                    height: 38
                    verticalAlignment: Text.AlignVCenter
                    text: p.realm.id === "monolith" || p.realm.id === "vanguard" ? (p.tk.name || "").toUpperCase() : p.tk.name || ""
                    font.family: p.ty.display || "Geist"
                    width: parent.width
                    fontSizeMode: Text.Fit; minimumPixelSize: 20
                    font.pixelSize: Theme.font(p.realm.id === "monolith" ? 32 : p.realm.id === "vanguard" ? 26 : 30)
                    font.weight: p.realm.id === "halo" ? Font.DemiBold : p.realm.id === "monolith" ? Font.Black : Font.Normal
                    font.letterSpacing: p.realm.id === "vanguard" ? 4 : p.realm.id === "halo" ? -0.8 : 0
                    color: p.c.ink || "#fff"
                }
                Text {
                    width: parent.width; height: 32; wrapMode: Text.WordWrap
                    text: p.realm.how
                    font.family: p.realm.id === "solace" ? (p.ty.display || "Fraunces") : (p.ty.ui || "Geist")
                    font.italic: p.realm.id === "solace"
                    font.pixelSize: Theme.font(12)
                    color: p.c.accent || "#fff"
                }
                Text {
                    height: 14
                    text: p.current ? "● Current realm" : ["Conversation", "Timeline", "Focus", "Command", "Map", "Flow", "Constellation"][p.idx]
                    opacity: p.current ? 1 : .65
                    font.family: p.ty.ui || "Geist"; font.pixelSize: Theme.font(11); font.weight: Font.DemiBold
                    color: p.c.accent || "#fff"
                }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: frame.radius
            color: "transparent"
            border.width: 1
            border.color: p.selected ? (p.c.accent || "#fff") : Qt.rgba(1, 1, 1, 0.14)
            Behavior on border.color { ColorAnimation { duration: Theme.motion(200) } }
        }

        Component {
            id:newGlimpse
            Canvas {
                anchors.fill:parent
                onPaint: {
                    const g=getContext("2d");g.reset();g.strokeStyle=p.c.accent || "#fff";g.fillStyle=g.strokeStyle;g.lineWidth=1;g.globalAlpha=0.55
                    if(p.realm.id==="atlas") {
                        const pts=[[30,40],[110,68],[210,35],[150,100]]
                        g.beginPath();pts.forEach((a,i)=>i===0 ? g.moveTo(a[0],a[1]) : g.lineTo(a[0],a[1]));g.stroke()
                        pts.forEach(a=>g.strokeRect(a[0]-12,a[1]-8,24,16))
                    } else if(p.realm.id==="tide") {
                        for(let n=0;n<4;n++){g.beginPath();for(let x=0;x<width;x+=4){const y=42+n*14+Math.sin(x/70+n*0.6)*9; x===0 ? g.moveTo(x,y) : g.lineTo(x,y)}g.stroke()}
                    } else {
                        const x=width/2,y=Math.max(30,height/2);g.beginPath();g.ellipse(x-44,y-44,88,88);g.stroke()
                        for(let n=0;n<5;n++){const a=n*Math.PI*2/5;g.beginPath();g.ellipse(x+Math.cos(a)*44-2,y+Math.sin(a)*44-2,4,4);g.fill()}
                    }
                }
            }
        }
        Component {
            id: haloGlimpse
            Item {
                Rectangle {
                    anchors.centerIn: parent
                    width: Math.min(200, parent.width - 28); height: 36; radius: 18
                    color: Qt.rgba(0.06, 0.07, 0.12, 0.7)
                    border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.18)
                    Rectangle { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 12; color: "#3b5bdb"; border.width: 1; border.color: p.c.accent || "#9aaaff" }
                    Text { x: 40; anchors.verticalCenter: parent.verticalCenter; text: "Good morning."; font.family: "Geist"; font.pixelSize: Theme.font(12); color: "#fff" }
                }
                Rectangle { x: 14; y: 14; width: 70; height: 22; radius: 11; color: Qt.rgba(0.06, 0.07, 0.12, 0.7); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
                    Text { anchors.centerIn: parent; text: "● Home"; font.family: "Geist"; font.pixelSize: Theme.font(9); color: "#fff" } }
            }
        }
        Component {
            id: monoGlimpse
            Item {
                Rectangle { x: 18; y: 18; width: 2; height: parent.height - 18; color: Qt.rgba(1, 1, 1, 0.5) }
                Repeater {
                    model: [[30, 1], [60, 1], [92, 2], [130, 0], [170, 0]]
                    Rectangle { x: 15; y: 18 + modelData[0]; width: 8; height: 8; radius: 4; color: modelData[1] === 2 ? "#ff3b30" : modelData[1] ? "#f2f2f2" : "transparent"; border.width: 1; border.color: "#f2f2f2" }
                }
                Text { x: 34; y: 105; text: "NOW"; font.family: "Space Mono"; font.pixelSize: Theme.font(9); font.letterSpacing: 1.5; color: "#ff3b30" }
                Text { x: 34; y: 18; text: "08\n42"; font.family: "Doto"; font.pixelSize: Theme.font(26); font.weight: Font.Black; lineHeight: 0.8; color: "#f2f2f2"; visible: false }
            }
        }
        Component {
            id: solaceGlimpse
            Item {
                Column {
                    x: 22; anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text { text: "8:42"; font.family: "Fraunces"; font.pixelSize: Theme.font(46); font.weight: Font.Light; color: "#2a211d" }
                    Text { text: "A quiet morning. Nothing needs you."; font.family: "Fraunces"; font.italic: true; font.pixelSize: Theme.font(12); color: "#4f433c" }
                }
            }
        }
        Component {
            id: vanguardGlimpse
            Item {
                Rectangle { x: 0; y: 0; width: parent.width; height: 26; color: Qt.rgba(0.06, 0.05, 0.03, 0.85)
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#ffb000" }
                    Row { x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 12
                        Repeater { model: ["CLAUDE ●", "CODEX ○", "JOBS 02", "WATCH 13:50"]; Text { text: modelData; font.family: "IBM Plex Mono"; font.pixelSize: Theme.font(8); font.letterSpacing: 1; color: index === 0 ? "#ffb000" : "#cdbfa6" } } } }
                Text { x: 14; anchors.bottom: parent.bottom; anchors.bottomMargin: 6; text: "> dispatch horus-audit_"; font.family: "Share Tech Mono"; font.pixelSize: Theme.font(13); color: "#ffb000" }
            }
        }
    }
}
