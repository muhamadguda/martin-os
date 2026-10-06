// The picker (Super+T): choose how you live with MARTIN. Seven realms as posters, each in
// its own type and light. Hovering one turns the whole screen into it (its wallpaper, its
// sound); Enter or a click moves the OS there, live (shell, engine physics, apps).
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
    property var shell
    property bool open: false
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

    LazyLoader {
        active: pk.open
        PanelWindow {
            id: win
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-picker"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "black"
            property int sel: Math.max(0, pk.realms.findIndex(r => r.id === Theme.id))
            property real t: 0
            Component.onCompleted: { tIn.start(); keys.forceActiveFocus() }
            NumberAnimation { id: tIn; target: win; property: "t"; from: 0; to: 1; duration: 520; easing.type: Easing.OutQuint }
            function apply(i) {
                const r = pk.realms[i]
                pk.shell.sound("launch")
                Quickshell.execDetached([Theme.root + "/os/bin/martin-experience", r.id])
                pk.open = false
            }

            // the realm under the pointer fills the screen
            Repeater {
                model: pk.realms
                Image {
                    anchors.fill: parent
                    source: "file://" + pk.base + modelData.id + "/wallpaper/" + modelData.kname + "/contents/images/1920x1080.png"
                    fillMode: Image.PreserveAspectCrop
                    asynchronous: true
                    sourceSize.width: 1920
                    opacity: win.sel === index ? 1 : 0
                    Behavior on opacity { NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
                }
            }
            Rectangle { anchors.fill: parent; color: Qt.rgba(0, 0, 0, 0.45) }

            Column {
                anchors.centerIn: parent
                spacing: 34
                opacity: win.t
                Column {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 8
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "How do you want to live with " + Brain.name + "?"
                        font.family: "Geist"; font.pixelSize: 30; font.weight: Font.DemiBold; font.letterSpacing: -0.6
                        color: "#ffffff"
                    }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Seven ways to inhabit your work. Click a realm to move there. Your apps stay open."
                        font.family: "Geist"; font.pixelSize: 13
                        color: Qt.rgba(1, 1, 1, 0.72)
                    }
                }
                Grid {
                    anchors.horizontalCenter: parent.horizontalCenter
                    columns:4
                    spacing: 22
                    Repeater {
                        model: pk.realms
                        delegate: Poster {
                            width: Math.min(280, (win.width - 160) / 4)
                            height: Math.min(270, (win.height - 240)/2)
                            realm: modelData
                            idx: index
                            selected: win.sel === index
                            current: Theme.id === modelData.id
                            appear: Math.max(0, Math.min(1, win.t * 1.6 - index * 0.15))
                            onHoveredIn: { if (win.sel !== index) { win.sel = index; pk.shell.sound("hover") } }
                            onChosen: win.apply(index)
                        }
                    }
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(900, win.width - 120); horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap
                    text: pk.realms[win.sel].lines.join("   ·   ")
                    font.family: "Geist"; font.pixelSize: 14
                    color: Qt.rgba(1, 1, 1, 0.86)
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "← →  choose     Enter  move there     Esc  stay"
                    font.family: "Geist Mono"; font.pixelSize: 11; font.letterSpacing: 1
                    color: Qt.rgba(1, 1, 1, 0.55)
                }
            }
            ActionButton { anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 20; text: "Close"; onClicked: pk.open=false }
            Item {
                id: keys
                focus: true
                Keys.onPressed: e => {
                    if (e.key === Qt.Key_Escape) pk.open = false
                    else if (e.key === Qt.Key_Right) { win.sel = (win.sel + 1) % pk.realms.length; pk.shell.sound("select") }
                    else if (e.key === Qt.Key_Left) { win.sel = (win.sel + pk.realms.length-1) % pk.realms.length; pk.shell.sound("select") }
                    else if (e.key === Qt.Key_Down) win.sel=Math.min(pk.realms.length-1,win.sel+4)
                    else if (e.key === Qt.Key_Up) win.sel=Math.max(0,win.sel-4)
                    else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) win.apply(win.sel)
                    e.accepted = true
                }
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
        property var tk: ({})
        readonly property var c: tk.c || ({})
        readonly property var ty: tk.type || ({})
        function fade(a) { const b = Qt.lighter(c.bg || "#000", 1); return Qt.rgba(b.r, b.g, b.b, a) }
        FileView {
            path: pk.base + p.realm.id + "/shell/theme.json"
            onLoaded: { try { p.tk = JSON.parse(text()) } catch (e) { } }
        }
        hoverEnabled: true
        onContainsMouseChanged: if (containsMouse) p.hoveredIn()
        onClicked: p.chosen()
        opacity: appear
        transform: Translate { y: (1 - p.appear) * 40 - (p.selected ? 10 : 0) }
        scale: p.selected ? 1.04 : 1
        Behavior on scale { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

        RectangularShadow {
            anchors.fill: parent
            radius: frame.radius; blur: 50; spread: -6; offset.y: 18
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
                sourceSize.width: 900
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
                anchors.margins: 22
                spacing: 8
                Text {
                    text: p.realm.id === "monolith" || p.realm.id === "vanguard" ? (p.tk.name || "").toUpperCase() : p.tk.name || ""
                    font.family: p.ty.display || "Geist"
                    width: parent.width
                    fontSizeMode: Text.Fit; minimumPixelSize: 20
                    font.pixelSize: p.realm.id === "monolith" ? 40 : p.realm.id === "vanguard" ? 30 : 34
                    font.weight: p.realm.id === "halo" ? Font.DemiBold : p.realm.id === "monolith" ? Font.Black : Font.Normal
                    font.letterSpacing: p.realm.id === "vanguard" ? 4 : p.realm.id === "halo" ? -0.8 : 0
                    color: p.c.ink || "#fff"
                }
                Text {
                    width: parent.width; wrapMode: Text.WordWrap
                    text: p.realm.how
                    font.family: p.realm.id === "solace" ? (p.ty.display || "Fraunces") : (p.ty.ui || "Geist")
                    font.italic: p.realm.id === "solace"
                    font.pixelSize: 14
                    color: p.c.accent || "#fff"
                }
                Text {
                    visible: p.current
                    text: p.realm.id === "monolith" || p.realm.id === "vanguard" ? "● CURRENT" : "● You're here"
                    font.family: p.ty.ui || "Geist"; font.pixelSize: 11; font.weight: Font.DemiBold
                    color: p.c.accent || "#fff"
                }
            }
        }
        Rectangle {
            anchors.fill: parent
            radius: frame.radius
            color: "transparent"
            border.width: p.selected ? 2 : 1
            border.color: p.selected ? (p.c.accent || "#fff") : Qt.rgba(1, 1, 1, 0.14)
            Behavior on border.color { ColorAnimation { duration: 200 } }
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
                    Text { x: 40; anchors.verticalCenter: parent.verticalCenter; text: "Good morning."; font.family: "Geist"; font.pixelSize: 12; color: "#fff" }
                }
                Rectangle { x: 14; y: 14; width: 70; height: 22; radius: 11; color: Qt.rgba(0.06, 0.07, 0.12, 0.7); border.width: 1; border.color: Qt.rgba(1, 1, 1, 0.14)
                    Text { anchors.centerIn: parent; text: "● Home"; font.family: "Geist"; font.pixelSize: 9; color: "#fff" } }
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
                Text { x: 34; y: 105; text: "NOW"; font.family: "Space Mono"; font.pixelSize: 9; font.letterSpacing: 1.5; color: "#ff3b30" }
                Text { x: 34; y: 18; text: "08\n42"; font.family: "Doto"; font.pixelSize: 26; font.weight: Font.Black; lineHeight: 0.8; color: "#f2f2f2"; visible: false }
            }
        }
        Component {
            id: solaceGlimpse
            Item {
                Column {
                    x: 22; anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text { text: "8:42"; font.family: "Fraunces"; font.pixelSize: 46; font.weight: Font.Light; color: "#2a211d" }
                    Text { text: "A quiet morning. Nothing needs you."; font.family: "Fraunces"; font.italic: true; font.pixelSize: 12; color: "#4f433c" }
                }
            }
        }
        Component {
            id: vanguardGlimpse
            Item {
                Rectangle { x: 0; y: 0; width: parent.width; height: 26; color: Qt.rgba(0.06, 0.05, 0.03, 0.85)
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#ffb000" }
                    Row { x: 10; anchors.verticalCenter: parent.verticalCenter; spacing: 12
                        Repeater { model: ["CLAUDE ●", "CODEX ○", "JOBS 02", "WATCH 13:50"]; Text { text: modelData; font.family: "IBM Plex Mono"; font.pixelSize: 8; font.letterSpacing: 1; color: index === 0 ? "#ffb000" : "#cdbfa6" } } } }
                Text { x: 14; anchors.bottom: parent.bottom; anchors.bottomMargin: 6; text: "> dispatch horus-audit_"; font.family: "Share Tech Mono"; font.pixelSize: 13; color: "#ffb000" }
            }
        }
    }
}
