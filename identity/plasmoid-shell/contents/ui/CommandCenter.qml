/*
    MARTIN command center, themed (rises from the orb in any MARTIN shell).

      header    greeting in the theme's display face | the theme's clock
      ask bar   the orb lives in the bar and pulses as you type; first result = Ask MARTIN
      index     Pinned, Recent, All apps, categories
      grid      app tiles; right click pins/unpins
      MARTIN    what he is doing now, his background jobs (waiting ones first), his attention
                mode, his last answer, quick asks
      footer    you, presence, talk, lock, sleep, power

    Keyboard first: type to search, arrows, Enter, Tab between Ask and Open, Esc.
    Motion: transform/opacity only, durations and springs from the theme.
*/
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.coreaddons as KCoreAddons
import org.kde.plasma.private.sessions

FocusScope {
    id: ui

    required property var tk
    required property var link
    required property var apps
    required property var favorites
    required property var runner
    signal askRequested(string text)
    signal talkRequested()
    signal closeRequested()
    property var sfx: null
    function sound(name) { if (sfx) sfx.play(name) }

    readonly property string th: tk.themeId
    readonly property string glyphs: "JetBrainsMono Nerd Font"
    readonly property color line: tk.a(tk.line, tk.dark ? 0.12 : 0.10)
    readonly property real rad: th === "monolith" ? 0 : th === "vanguard" ? 2 : tk.rItem
    readonly property real panelRad: th === "monolith" ? 0 : th === "vanguard" ? 2 : Math.max(tk.rItem, tk.rDialog - 8)

    Layout.preferredWidth: 1000
    Layout.preferredHeight: 680
    focus: true

    // ---- state ----------------------------------------------------------------------------
    readonly property string query: field.text.trim()
    readonly property bool searching: query.length > 0
    readonly property var results: runner.count > 0 ? runner.modelForRow(0) : null
    readonly property int resultCount: results ? results.count : 0
    readonly property bool looksLikeQuestion: /\?$/.test(query) || query.split(/\s+/).length >= 4
        || /^(martin|hey|what|why|how|who|when|where|can|could|should|please|tell|explain|find|remind|summari[sz]e)\b/i.test(query)
    property int sel: 0
    property int rail: -1
    property int stamp: 0
    Connections { target: ui.apps; function onRefreshed() { ui.stamp++ } function onCountChanged() { ui.stamp++ } }
    readonly property var content: { stamp; return rail < 0 ? favorites : apps.modelForRow(rail) }
    property real keyPulse: 0
    readonly property bool online: link && link.online
    readonly property string mName: link ? link.name : "Martin"

    onQueryChanged: {
        runner.query = query
        if (visible) sound("type")
        sel = searching && !looksLikeQuestion ? 1 : 0
        keyPulse = 0.8
        pulseDecay.restart()
    }
    onResultCountChanged: if (searching && !looksLikeQuestion && sel === 0 && resultCount > 0) sel = 1
    onContentChanged: gridIn.restart()
    NumberAnimation { id: pulseDecay; target: ui; property: "keyPulse"; to: 0; duration: 420; easing.type: Easing.OutCubic }

    function lab(s) { return tk.label(s) }
    function railLabel(row) {
        if (row < 0) return "Pinned"
        const l = apps.labelForRow(row)
        return l === "Recent Applications" ? "Recent" : l === "All Applications" ? "All apps" : l
    }
    function glyphFor(label) {
        const m = [["Pinned", "\u{F0403}"], ["Recent", "\u{F02DA}"], ["All", "\u{F003B}"], ["Develop", "\u{F0169}"],
                   ["Educat", "\u{F0474}"], ["Game", "\u{F0297}"], ["Graphic", "\u{F03D8}"], ["Internet", "\u{F059F}"],
                   ["Multimedia", "\u{F075A}"], ["Office", "\u{F0219}"], ["System", "\u{F0493}"], ["Setting", "\u{F0493}"],
                   ["Utilit", "\u{F1064}"], ["Help", "\u{F02D7}"], ["Science", "\u{F0093}"]]
        for (const [k, g] of m) if (label.indexOf(k) === 0) return g
        return "\u{F024B}"
    }
    function allRow() {
        for (let i = 0; i < apps.count; i++) if (apps.labelForRow(i) === "All Applications") return i
        return 0
    }
    function activate() {
        if (sel === 0 || !results || resultCount === 0) { sound("ask"); askRequested(query); return }
        sound("launch")
        if (results.trigger(sel - 1, "", null) !== false) closeRequested()
    }
    function launch(row) {
        const m = content
        sound("launch")
        if (m && m.trigger(row, "", null) !== false) closeRequested()
    }
    function togglePin(favoriteId) {
        if (!favoriteId) return
        sound("toggle")
        if (favorites.isFavorite(favoriteId)) favorites.removeFavorite(favoriteId)
        else favorites.addFavorite(favoriteId, -1)
    }
    function pad(n) { return n < 10 ? "0" + n : "" + n }

    onVisibleChanged: if (visible) reset()
    Component.onCompleted: reset()
    function reset() {
        field.text = ""
        sel = 0
        rail = favorites && favorites.count > 0 ? -1 : allRow()
        grid.positionViewAtBeginning()
        field.forceActiveFocus()
        intro.restart()
    }
    component Rise: SequentialAnimation {
        property Item item
        property Translate lift
        property int delay: 0
        property real rise: 12
        PauseAnimation { duration: delay }
        ParallelAnimation {
            NumberAnimation { target: lift; property: "y"; from: rise; to: 0; duration: tk.slow; easing.type: Easing.OutQuint }
            NumberAnimation { target: item; property: "opacity"; from: 0; to: 1; duration: tk.base; easing.type: Easing.OutCubic }
        }
    }
    ParallelAnimation {
        id: intro
        Rise { item: header; lift: headerLift; delay: 0 }
        Rise { item: askBar; lift: askLift; delay: 30 }
        Rise { item: railBox; lift: railLift; delay: 60 }
        Rise { item: gridBox; lift: gridLift; delay: 90; rise: 18 }
        Rise { item: martinBox; lift: martinLift; delay: 120; rise: 18 }
        Rise { item: footer; lift: footerLift; delay: 150; rise: 6 }
    }

    SessionManagement { id: sessions }
    KCoreAddons.KUser { id: kuser }

    // ---- primitives -------------------------------------------------------------------
    component Brackets: Item {
        property color color: tk.accent
        property real len: 9
        property real th: 1.5
        Rectangle { x: 0; y: 0; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: 0; y: 0; width: parent.th; height: parent.len; color: parent.color }
        Rectangle { x: parent.width - parent.len; y: 0; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: parent.width - parent.th; y: 0; width: parent.th; height: parent.len; color: parent.color }
        Rectangle { x: 0; y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: 0; y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
        Rectangle { x: parent.width - parent.len; y: parent.height - parent.th; width: parent.len; height: parent.th; color: parent.color }
        Rectangle { x: parent.width - parent.th; y: parent.height - parent.len; width: parent.th; height: parent.len; color: parent.color }
    }
    // A tile / row state frame: hover = faint wash; active = the theme's selection.
    component Frame: Item {
        property bool lit: false
        onLitChanged: if (lit && ui.visible) ui.sound("hover")
        property bool active: false
        property color accent: tk.accent
        property real fillAlpha: 0.0
        Rectangle {
            anchors.fill: parent
            radius: ui.rad
            color: parent.active ? (ui.th === "monolith" ? tk.a(tk.ink, 0.12) : tk.a(parent.accent, tk.dark ? 0.16 : 0.14))
                 : parent.lit ? tk.a(tk.ink, tk.dark ? 0.06 : 0.05) : tk.a(tk.view, parent.fillAlpha)
            border.width: 1
            border.color: parent.active ? (ui.th === "monolith" ? tk.a(tk.ink, 0.6) : tk.a(parent.accent, 0.45))
                        : parent.lit ? tk.a(tk.ink, 0.12) : "transparent"
            Behavior on color { ColorAnimation { duration: tk.fast } }
            Behavior on border.color { ColorAnimation { duration: tk.fast } }
        }
        Rectangle {    // Monolith: focus is a white edge bar
            visible: ui.th === "monolith" && parent.active
            width: 2; height: parent.height; color: tk.ink
        }
        Brackets {
            visible: tk.brackets
            anchors.fill: parent
            color: parent.active ? parent.accent : tk.a(parent.accent, 0.8)
            opacity: parent.lit || parent.active ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: tk.fast } }
        }
    }
    component Panel: Item {
        property string title
        Rectangle {
            anchors.fill: parent
            radius: ui.panelRad
            color: tk.dark ? tk.a(tk.view, ui.th === "halo" ? 0.42 : 0.6) : tk.a("#ffffff", 0.55)
            border.width: 1
            border.color: ui.line
            Rectangle {   // glass/paper: a light along the top
                visible: tk.spec > 0
                x: parent.radius; width: parent.width - 2 * parent.radius; height: 1; y: 1
                color: tk.a("#ffffff", tk.dark ? tk.spec * 0.5 : 0.9)
            }
        }
        Brackets { visible: tk.brackets; anchors.fill: parent; color: tk.a(tk.accent, 0.5); len: 12 }
        Text {
            visible: parent.title.length > 0
            x: 14; y: 11
            text: parent.title
            font.family: tk.upper ? tk.mono : tk.ui
            font.pixelSize: tk.upper ? 9 : 11
            font.weight: tk.upper ? Font.Normal : Font.DemiBold
            font.letterSpacing: tk.upper ? 2.2 : 0.2
            color: tk.dim
        }
    }
    component Label: Text {
        font.family: tk.upper ? tk.mono : tk.ui
        font.pixelSize: tk.upper ? 9 : 11
        font.letterSpacing: tk.upper ? 2.0 : 0.1
        color: tk.faint
    }

    // ---- backdrop: the theme's light, very faint --------------------------------------------
    Rectangle {
        anchors.fill: parent
        radius: tk.rDialog
        visible: ui.th === "halo" || ui.th === "solace"
        gradient: Gradient {
            GradientStop { position: 0.0; color: tk.a(ui.th === "halo" ? tk.accent : tk.accent2, ui.th === "halo" ? 0.10 : 0.10) }
            GradientStop { position: 0.45; color: tk.a(tk.accent, 0.0) }
        }
    }
    // Monolith: a dot grid. Vanguard: phosphor scanlines. Painted once, cached.
    Canvas {
        visible: ui.th === "monolith" || ui.th === "vanguard"
        anchors.fill: parent
        renderStrategy: Canvas.Cooperative
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const g = getContext("2d")
            g.reset()
            if (ui.th === "monolith") {
                g.fillStyle = "rgba(255,255,255,0.07)"
                for (let y = 8; y < height; y += 16)
                    for (let x = 8; x < width; x += 16) { g.beginPath(); g.arc(x, y, 1, 0, 6.283); g.fill() }
            } else if (ui.th === "vanguard") {
                g.fillStyle = "rgba(255,176,0,0.03)"
                for (let y = 0; y < height; y += 3) g.fillRect(0, y, width, 1)
            }
        }
    }

    // ---- layout -------------------------------------------------------------------------
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: ui.th === "solace" ? 26 : 22
        anchors.topMargin: 18
        spacing: 14

        // ---------------- header ----------------
        Item {
            id: header
            Layout.fillWidth: true
            Layout.preferredHeight: ui.th === "solace" ? 76 : 66
            transform: Translate { id: headerLift }
            Column {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                Label {
                    text: ui.th === "vanguard" ? "SESSION  //  " + (kuser.loginName || "").toUpperCase() + "@MARTIN-OS  //  "
                                                 + (!ui.online ? "LINK DOWN" : "LINK " + ui.link.brain.toUpperCase())
                        : ui.th === "monolith" ? (kuser.loginName || "").toUpperCase() + "  ·  " + (ui.online ? ui.link.brain.toUpperCase() : "OFFLINE")
                        : (ui.online ? ui.mName + " is here" : ui.mName + " is resting")
                    color: tk.dim
                }
                Text {
                    text: {
                        const h = clock.now.getHours()
                        const part = h < 5 ? "Good night" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
                        const name = (kuser.fullName || kuser.loginName || "").split(" ")[0]
                        const s = name ? part + ", " + name + "." : part + "."
                        return ui.th === "vanguard" || ui.th === "monolith" ? s.toUpperCase() : s
                    }
                    font.family: ui.th === "monolith" ? tk.ui : tk.display
                    font.pixelSize: ui.th === "solace" ? 36 : ui.th === "vanguard" ? 26 : ui.th === "monolith" ? 26 : 30
                    font.weight: ui.th === "halo" ? Font.DemiBold : ui.th === "solace" ? Font.Light : ui.th === "monolith" ? Font.Medium : Font.Normal
                    font.letterSpacing: ui.th === "halo" ? -0.8 : ui.th === "monolith" ? 1.2 : ui.th === "vanguard" ? 2 : -0.3
                    color: tk.ink
                }
            }
            Column {
                id: clock
                property date now: new Date()
                Timer { interval: 1000; running: ui.visible; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Label {
                    anchors.right: parent.right
                    text: ui.th === "solace" ? Qt.formatDate(clock.now, "dddd, d MMMM") : Qt.formatDate(clock.now, "ddd dd.MM.yyyy").toUpperCase()
                    font.italic: ui.th === "solace"
                    font.family: ui.th === "solace" ? tk.display : (tk.upper ? tk.mono : tk.ui)
                    font.pixelSize: ui.th === "solace" ? 14 : 9
                    color: ui.th === "vanguard" ? tk.accent : tk.dim
                }
                Row {
                    anchors.right: parent.right
                    spacing: 2
                    Text {
                        text: (ui.th === "solace" ? clock.now.getHours() : ui.pad(clock.now.getHours())) + ":" + ui.pad(clock.now.getMinutes())
                        font.family: ui.th === "halo" ? tk.display : tk.display
                        font.pixelSize: ui.th === "monolith" ? 40 : 32
                        font.weight: ui.th === "monolith" ? Font.Black : ui.th === "halo" ? Font.Light : Font.Normal
                        color: tk.ink
                    }
                    Text {
                        visible: ui.th === "vanguard" || ui.th === "halo"
                        anchors.baseline: parent.children[0].baseline
                        text: ui.pad(clock.now.getSeconds())
                        font.family: tk.mono; font.pixelSize: 12
                        color: tk.a(tk.accent, 0.85)
                    }
                }
            }
        }

        // ---------------- ask bar ----------------
        Item {
            id: askBar
            Layout.fillWidth: true
            Layout.preferredHeight: ui.th === "solace" ? 68 : 62
            transform: Translate { id: askLift }
            Rectangle {
                anchors.fill: parent
                radius: ui.th === "monolith" ? 0 : ui.th === "vanguard" ? 2 : height / 2
                color: tk.dark ? tk.a(tk.view, 0.78) : "#ffffff"
                border.width: field.activeFocus ? 1.5 : 1
                border.color: field.activeFocus ? (ui.th === "monolith" ? tk.ink : tk.a(tk.accent, 0.7)) : ui.line
                Behavior on border.color { ColorAnimation { duration: tk.base } }
                Rectangle {   // inner light (glass / paper)
                    visible: tk.spec > 0
                    x: parent.radius; width: parent.width - 2 * parent.radius; y: 1; height: 1
                    color: tk.a("#ffffff", tk.dark ? 0.12 : 0.9)
                }
            }
            Brackets { visible: tk.brackets; anchors.fill: parent; color: tk.accent; len: 14; th: 2; opacity: field.activeFocus ? 1 : 0.5 }
            Orb {
                id: barOrb
                width: 92; height: 92
                x: ui.th === "monolith" || ui.th === "vanguard" ? -12 : -10
                anchors.verticalCenter: parent.verticalCenter
                mode: !ui.online ? "offline" : ui.link.state !== "idle" ? ui.link.state
                    : ui.searching && ui.sel === 0 ? "thinking" : "listening"
                level: Math.max(ui.keyPulse, ui.link ? ui.link.level : 0)
                showHud: false
                sphereScale: 0.40
            }
            TextInput {
                id: field
                anchors.left: parent.left
                anchors.leftMargin: 84
                anchors.right: hint.left
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                font.family: ui.th === "solace" ? tk.display : tk.ui
                font.pixelSize: ui.th === "solace" ? 21 : 18
                font.weight: ui.th === "monolith" ? Font.Normal : Font.Light
                color: tk.ink
                selectionColor: tk.a(tk.select, 0.5)
                selectedTextColor: tk.selectInk
                cursorDelegate: Rectangle {
                    width: ui.th === "monolith" || ui.th === "vanguard" ? 9 : 2
                    height: field.font.pixelSize + 4
                    radius: width > 2 ? 0 : 1
                    color: ui.th === "monolith" ? tk.accent : tk.a(tk.accent, 0.85)
                    visible: field.cursorVisible
                }
                clip: true
                focus: true
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !field.text
                    text: ui.th === "solace" ? "Ask " + ui.mName + " anything, or find something…"
                        : ui.th === "monolith" ? "ASK " + ui.mName.toUpperCase() + " / SEARCH"
                        : ui.th === "vanguard" ? "QUERY " + ui.mName.toUpperCase() + " OR LOCATE…"
                        : "Ask " + ui.mName + " anything, or search this computer"
                    font: field.font
                    color: tk.faint
                }
                Keys.onPressed: event => {
                    if (event.key === Qt.Key_Escape) {
                        if (field.text) field.text = ""
                        else ui.closeRequested()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Down) {
                        if (ui.searching) { ui.sound("select"); ui.sel = Math.min(ui.sel + 1, ui.resultCount) }
                        else { grid.forceActiveFocus(); grid.currentIndex = 0 }
                        event.accepted = true
                    } else if (event.key === Qt.Key_Up) {
                        if (ui.searching) { ui.sound("select"); ui.sel = Math.max(0, ui.sel - 1) }
                        event.accepted = true
                    } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                        if (ui.searching) ui.activate()
                        else if (grid.count) ui.launch(0)
                        event.accepted = true
                    } else if (event.key === Qt.Key_Tab && ui.searching) {
                        ui.sound("select"); ui.sel = ui.sel === 0 ? Math.min(1, ui.resultCount) : 0
                        event.accepted = true
                    }
                }
            }
            Text {
                id: hint
                anchors.right: mic.left
                anchors.rightMargin: 14
                anchors.verticalCenter: parent.verticalCenter
                visible: ui.searching
                text: tk.upper ? (ui.sel === 0 ? "⏎ ASK" : "⏎ OPEN") : (ui.sel === 0 ? "↵ Ask" : "↵ Open")
                font.family: tk.upper ? tk.mono : tk.ui
                font.pixelSize: 11
                font.letterSpacing: tk.upper ? 2 : 0
                color: ui.sel === 0 ? tk.accent2 : tk.accent
            }
            MouseArea {
                id: mic
                width: 44; height: 44
                anchors.right: parent.right
                anchors.rightMargin: ui.th === "halo" || ui.th === "solace" ? 10 : 9
                anchors.verticalCenter: parent.verticalCenter
                hoverEnabled: true
                onClicked: { ui.sound("press"); ui.talkRequested() }
                Rectangle {
                    anchors.fill: parent
                    radius: ui.th === "halo" || ui.th === "solace" ? width / 2 : 0
                    color: mic.containsMouse ? (ui.th === "monolith" ? tk.ink : tk.accent) : tk.a(tk.ink, 0.06)
                    Behavior on color { ColorAnimation { duration: tk.fast } }
                }
                Text {
                    anchors.centerIn: parent
                    text: "\u{F036C}"
                    font.family: ui.glyphs; font.pixelSize: 19
                    color: mic.containsMouse ? (ui.th === "monolith" ? "#000000" : tk.accentInk) : tk.accent
                    scale: mic.pressed ? 0.9 : 1
                }
            }
        }

        // ---------------- middle ----------------
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            RowLayout {
                id: home
                anchors.fill: parent
                spacing: 12
                opacity: ui.searching ? 0 : 1
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: tk.fast } }

                Panel {
                    id: railBox
                    title: ui.lab("Index")
                    Layout.preferredWidth: 196
                    Layout.fillHeight: true
                    transform: Translate { id: railLift }
                    ListView {
                        id: railList
                        anchors.fill: parent
                        anchors.topMargin: 34
                        anchors.margins: 8
                        clip: true
                        spacing: 2
                        boundsBehavior: Flickable.StopAtBounds
                        model: ui.apps.count + 1
                        delegate: MouseArea {
                            id: railItem
                            readonly property int row: index - 1
                            readonly property bool on: ui.rail === row
                            readonly property string label: { ui.stamp; return ui.railLabel(row) }
                            width: railList.width
                            height: label.length ? 34 : 0
                            visible: label.length > 0
                            hoverEnabled: true
                            onClicked: { if (ui.rail !== row) ui.sound("select"); ui.rail = row }
                            Frame { anchors.fill: parent; lit: railItem.containsMouse; active: railItem.on }
                            Text {
                                id: railGlyph
                                x: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: ui.glyphFor(railItem.label)
                                font.family: ui.glyphs; font.pixelSize: 14
                                color: railItem.on ? (ui.th === "monolith" ? tk.ink : tk.accent) : tk.dim
                            }
                            Text {
                                anchors.left: railGlyph.right
                                anchors.leftMargin: 10
                                anchors.right: parent.right
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                elide: Text.ElideRight
                                text: tk.upper ? railItem.label.toUpperCase() : railItem.label
                                font.family: tk.upper ? tk.mono : tk.ui
                                font.pixelSize: tk.upper ? 10 : 13
                                font.letterSpacing: tk.upper ? 1.2 : 0
                                color: railItem.on ? tk.ink : tk.soft
                            }
                        }
                        Keys.onUpPressed: { ui.sound("select"); ui.rail = Math.max(-1, ui.rail - 1) }
                        Keys.onDownPressed: { ui.sound("select"); ui.rail = Math.min(ui.apps.count - 1, ui.rail + 1) }
                        Keys.onRightPressed: { grid.forceActiveFocus(); grid.currentIndex = 0 }
                    }
                }

                Panel {
                    id: gridBox
                    title: ui.lab(ui.railLabel(ui.rail)) + (tk.upper ? "  //  " : "  ·  ") + grid.count
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    transform: Translate { id: gridLift }
                    GridView {
                        id: grid
                        anchors.fill: parent
                        anchors.topMargin: 34
                        anchors.margins: 8
                        clip: true
                        model: ui.content
                        cellWidth: Math.floor(width / 5)
                        cellHeight: 100
                        boundsBehavior: Flickable.StopAtBounds
                        currentIndex: -1
                        highlightFollowsCurrentItem: false
                        transform: Translate { id: gridSlide }
                        ParallelAnimation {
                            id: gridIn
                            NumberAnimation { target: grid; property: "opacity"; from: 0; to: 1; duration: tk.base }
                            NumberAnimation { target: gridSlide; property: "x"; from: 10; to: 0; duration: tk.slow; easing.type: Easing.OutCubic }
                        }
                        delegate: MouseArea {
                            id: tile
                            width: grid.cellWidth
                            height: grid.cellHeight
                            hoverEnabled: true
                            acceptedButtons: Qt.LeftButton | Qt.RightButton
                            readonly property bool current: grid.activeFocus && GridView.isCurrentItem
                            readonly property bool lit: containsMouse || current
                            onClicked: mouse => mouse.button === Qt.RightButton ? ui.togglePin(model.favoriteId || "") : ui.launch(index)
                            Frame { anchors.fill: parent; anchors.margins: 3; lit: tile.lit; active: tile.current || tile.pressed }
                            Kirigami.Icon {
                                id: icon
                                source: model.decoration
                                width: 44; height: 44
                                anchors.horizontalCenter: parent.horizontalCenter
                                y: 16 + (tile.lit ? -2 : 0)
                                scale: tile.pressed ? 0.92 : tile.lit ? 1.08 : 1
                                Behavior on scale { SpringAnimation { spring: tk.springK; damping: tk.springD; epsilon: 0.003 } }
                                Behavior on y { NumberAnimation { duration: tk.fast; easing.type: Easing.OutCubic } }
                            }
                            Text {
                                anchors.top: icon.bottom
                                anchors.topMargin: 10
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: parent.width - 16
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: model.display
                                font.family: tk.ui
                                font.pixelSize: 12
                                color: tile.lit ? tk.ink : tk.soft
                            }
                        }
                        Keys.onReturnPressed: ui.launch(currentIndex)
                        Keys.onEnterPressed: ui.launch(currentIndex)
                        Keys.onUpPressed: { if (currentIndex < 5) field.forceActiveFocus(); else moveCurrentIndexUp() }
                        Keys.onLeftPressed: { if (currentIndex % 5 === 0) railList.forceActiveFocus(); else moveCurrentIndexLeft() }
                        Keys.onPressed: event => {
                            if (event.text && event.text.trim() && !(event.modifiers & Qt.ControlModifier)) {
                                field.forceActiveFocus(); field.text += event.text; event.accepted = true
                            }
                        }
                        Label {
                            anchors.centerIn: parent
                            visible: grid.count === 0
                            text: ui.rail < 0 ? ui.lab("Right-click any app to pin it here") : ui.lab("Empty")
                        }
                    }
                }

                // MARTIN: what he is doing, his jobs, his mode, his last answer
                Panel {
                    id: martinBox
                    title: ui.lab(ui.mName)
                    Layout.preferredWidth: 262
                    Layout.fillHeight: true
                    transform: Translate { id: martinLift }
                    readonly property var jobs: ui.link ? (ui.link.jobs || []).filter(j => j.status === "running" || j.status === "queued" || (j.pending || []).length) : []
                    Flickable {
                        anchors.fill: parent
                        anchors.topMargin: 36
                        anchors.margins: 14
                        contentHeight: mcol.implicitHeight
                        clip: true
                        boundsBehavior: Flickable.StopAtBounds
                        Column {
                            id: mcol
                            width: parent.width
                            spacing: 10
                            Row {
                                spacing: 8
                                Rectangle {
                                    width: 7; height: 7; radius: ui.th === "vanguard" ? 0 : 3.5
                                    rotation: ui.th === "vanguard" ? 45 : 0
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: !ui.online ? tk.faint : ui.link.state === "thinking" ? tk.accent2 : ui.link.state === "idle" ? tk.pos : tk.accent
                                    SequentialAnimation on opacity {
                                        running: ui.visible && ui.online && ui.link.state !== "idle"
                                        loops: Animation.Infinite
                                        NumberAnimation { to: 0.3; duration: 700 }
                                        NumberAnimation { to: 1; duration: 700 }
                                    }
                                }
                                Text {
                                    text: !ui.online ? ui.lab("Offline") : ui.link.state === "idle" ? ui.lab("Standing by")
                                        : ui.link.state === "thinking" && ui.link.activity ? (tk.upper ? ui.link.activity.toUpperCase().slice(0, 26) : ui.link.activity.slice(0, 30))
                                        : ui.lab(ui.link.state.charAt(0).toUpperCase() + ui.link.state.slice(1))
                                    font.family: tk.upper ? tk.mono : tk.ui
                                    font.pixelSize: tk.upper ? 9 : 12
                                    font.letterSpacing: tk.upper ? 1.6 : 0
                                    color: tk.soft
                                }
                            }
                            // Attention: the autonomy dial, in three words
                            Row {
                                spacing: 4
                                visible: ui.online
                                Repeater {
                                    model: [["auto", "Auto"], ["engaged", "Listening"], ["quiet", "Quiet"]]
                                    delegate: MouseArea {
                                        id: mb
                                        readonly property bool on: ui.link && ui.link.attention && (ui.link.attention.mode || "auto") === modelData[0]
                                        width: mbText.implicitWidth + 18; height: 24
                                        hoverEnabled: true
                                        onClicked: { ui.sound("toggle"); ui.link.send({ cmd: "attention", mode: modelData[0] }) }
                                        Rectangle {
                                            anchors.fill: parent
                                            radius: ui.th === "halo" || ui.th === "solace" ? height / 2 : 0
                                            color: mb.on ? (ui.th === "monolith" ? tk.ink : tk.a(tk.accent, 0.2)) : mb.containsMouse ? tk.a(tk.ink, 0.07) : "transparent"
                                            border.width: 1
                                            border.color: mb.on ? (ui.th === "monolith" ? tk.ink : tk.a(tk.accent, 0.6)) : ui.line
                                        }
                                        Text {
                                            id: mbText
                                            anchors.centerIn: parent
                                            text: ui.lab(modelData[1])
                                            font.family: tk.upper ? tk.mono : tk.ui
                                            font.pixelSize: tk.upper ? 8 : 11
                                            font.letterSpacing: tk.upper ? 1.2 : 0
                                            color: mb.on ? (ui.th === "monolith" ? "#000000" : tk.ink) : tk.dim
                                        }
                                    }
                                }
                            }
                            // Background jobs: waiting ones need a decision, so they lead.
                            Column {
                                width: parent.width
                                spacing: 6
                                visible: martinBox.jobs.length > 0
                                Label { text: ui.lab("Working on") }
                                Repeater {
                                    model: martinBox.jobs.slice().sort((a, b) => ((b.pending || []).length > 0) - ((a.pending || []).length > 0)).slice(0, 4)
                                    delegate: Row {
                                        width: parent.width
                                        spacing: 8
                                        readonly property bool waits: (modelData.pending || []).length > 0
                                        Rectangle { width: 3; height: 30; color: parent.waits ? tk.neu : tk.accent; radius: ui.th === "halo" || ui.th === "solace" ? 1.5 : 0 }
                                        Column {
                                            width: parent.width - 11
                                            Text { width: parent.width; elide: Text.ElideRight; text: modelData.title || "Job"; font.family: tk.ui; font.pixelSize: 12; color: tk.ink }
                                            Text {
                                                width: parent.width; elide: Text.ElideRight
                                                text: parent.parent.waits ? (modelData.pending[0].text || "Needs you") : (modelData.activity || (modelData.status === "queued" ? "Queued" : "Working"))
                                                font.family: tk.ui; font.pixelSize: 10
                                                color: parent.parent.waits ? tk.neu : tk.dim
                                            }
                                        }
                                    }
                                }
                            }
                            Column {
                                width: parent.width
                                spacing: 6
                                visible: ui.link && ui.link.reply.length > 0
                                Label { text: ui.lab("Last answer") }
                                Text {
                                    width: parent.width
                                    text: ui.link ? ui.link.reply : ""
                                    wrapMode: Text.WordWrap
                                    maximumLineCount: 5
                                    elide: Text.ElideRight
                                    font.family: ui.th === "solace" ? tk.display : tk.ui
                                    font.pixelSize: ui.th === "solace" ? 13 : 12
                                    lineHeight: 1.25
                                    color: tk.soft
                                }
                            }
                            Rectangle { width: parent.width; height: 1; color: ui.line }
                            Label { text: ui.lab("Quick asks") }
                            Repeater {
                                model: ["What's on my plate today?", "Play something I'd like",
                                        "Tidy up my Downloads folder", "Weather tomorrow?", "25-minute focus timer"]
                                delegate: MouseArea {
                                    id: sug
                                    width: parent.width
                                    height: 32
                                    hoverEnabled: true
                                    onClicked: { ui.sound("ask"); ui.askRequested(modelData) }
                                    Frame { anchors.fill: parent; lit: sug.containsMouse; active: sug.pressed; accent: tk.accent2 }
                                    Text {
                                        id: sugIdx
                                        x: 10
                                        anchors.verticalCenter: parent.verticalCenter
                                        text: ui.th === "solace" ? "—" : "›"
                                        font.family: tk.mono; font.pixelSize: 13
                                        color: sug.containsMouse ? tk.accent2 : tk.faint
                                    }
                                    Text {
                                        anchors.left: sugIdx.right
                                        anchors.leftMargin: 9
                                        anchors.right: parent.right
                                        anchors.rightMargin: 8
                                        anchors.verticalCenter: parent.verticalCenter
                                        elide: Text.ElideRight
                                        text: modelData
                                        font.family: tk.ui
                                        font.pixelSize: 12
                                        color: sug.containsMouse ? tk.ink : tk.soft
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Search results
            Item {
                id: search
                anchors.fill: parent
                opacity: ui.searching ? 1 : 0
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: tk.fast } }

                MouseArea {
                    id: askRow
                    width: parent.width
                    height: 60
                    hoverEnabled: true
                    onClicked: { ui.sel = 0; ui.activate() }
                    Frame { anchors.fill: parent; lit: askRow.containsMouse; active: ui.sel === 0; accent: tk.accent2; fillAlpha: 0.5 }
                    Text {
                        id: askGlyph
                        x: 20
                        anchors.verticalCenter: parent.verticalCenter
                        text: "\u{F0B79}"
                        font.family: ui.glyphs; font.pixelSize: 20
                        color: tk.accent2
                    }
                    Column {
                        anchors.left: askGlyph.right
                        anchors.leftMargin: 16
                        anchors.right: parent.right
                        anchors.rightMargin: 16
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 4
                        Text {
                            width: parent.width
                            elide: Text.ElideRight
                            text: "Ask " + ui.mName + ": “" + ui.query + "”"
                            font.family: ui.th === "solace" ? tk.display : tk.ui
                            font.pixelSize: 15
                            color: tk.ink
                        }
                        Label {
                            text: ui.online ? ui.lab("Answers out loud · can operate your apps · " + ui.link.brain) : ui.lab(ui.mName + " is offline")
                        }
                    }
                }
                Label {
                    id: resultsLabel
                    anchors.top: askRow.bottom
                    anchors.topMargin: 14
                    x: 2
                    visible: ui.resultCount > 0
                    text: ui.lab("On this computer") + "  ·  " + ui.resultCount
                }
                ListView {
                    id: resultList
                    anchors.top: resultsLabel.bottom
                    anchors.topMargin: 8
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    clip: true
                    model: ui.results
                    spacing: 2
                    boundsBehavior: Flickable.StopAtBounds
                    currentIndex: ui.sel - 1
                    highlightFollowsCurrentItem: false
                    onCurrentIndexChanged: if (currentIndex >= 0) positionViewAtIndex(currentIndex, ListView.Contain)
                    delegate: MouseArea {
                        id: row
                        width: resultList.width
                        height: 50
                        hoverEnabled: true
                        readonly property bool selected: ui.sel === index + 1
                        onClicked: { ui.sel = index + 1; ui.activate() }
                        Frame { anchors.fill: parent; lit: row.containsMouse; active: row.selected }
                        Kirigami.Icon {
                            id: rIcon
                            source: model.decoration
                            width: 30; height: 30
                            x: 14
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Column {
                            anchors.left: rIcon.right
                            anchors.leftMargin: 14
                            anchors.right: parent.right
                            anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Text { width: parent.width; elide: Text.ElideRight; text: model.display; font.family: tk.ui; font.pixelSize: 14; color: tk.ink }
                            Text {
                                width: parent.width
                                elide: Text.ElideMiddle
                                visible: text.length > 0
                                text: model.description || ""
                                font.family: tk.mono; font.pixelSize: 10
                                color: tk.dim
                            }
                        }
                        opacity: 0
                        transform: Translate { id: rowSlide; x: -8 }
                        Component.onCompleted: rowIn.start()
                        ParallelAnimation {
                            id: rowIn
                            NumberAnimation { target: row; property: "opacity"; to: 1; duration: tk.fast + Math.min(index, 8) * 20 }
                            NumberAnimation { target: rowSlide; property: "x"; to: 0; duration: tk.base + Math.min(index, 8) * 20; easing.type: Easing.OutCubic }
                        }
                    }
                }
                Label {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: askRow.bottom
                    anchors.topMargin: 48
                    visible: ui.resultCount === 0 && !ui.runner.querying
                    text: ui.lab("No local match · Enter asks " + ui.mName)
                }
            }
        }

        // ---------------- footer ----------------
        Item {
            id: footer
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            transform: Translate { id: footerLift }
            Rectangle { anchors.top: parent.top; width: parent.width; height: 1; color: ui.line }
            Row {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 3
                spacing: 10
                Item {
                    width: 28; height: 28
                    Rectangle {
                        id: face
                        anchors.fill: parent
                        radius: ui.th === "halo" || ui.th === "solace" ? width / 2 : 0
                        color: tk.a(tk.accent, 0.14)
                        border.width: 1; border.color: ui.line
                    }
                    Image {
                        anchors.fill: parent
                        anchors.margins: 2
                        source: kuser.faceIconUrl
                        visible: status === Image.Ready
                        fillMode: Image.PreserveAspectCrop
                    }
                    Text {
                        anchors.centerIn: parent
                        visible: kuser.faceIconUrl == ""
                        text: (kuser.loginName || "?").charAt(0).toUpperCase()
                        font.family: tk.ui; font.pixelSize: 12; font.weight: Font.DemiBold
                        color: tk.ink
                    }
                }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 1
                    Text { text: kuser.fullName || kuser.loginName; font.family: tk.ui; font.pixelSize: 13; color: tk.soft }
                    Label { text: ui.lab("MARTIN OS · " + tk.themeName); font.pixelSize: 8 }
                }
            }
            Row {
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 3
                spacing: 6
                component FootButton: MouseArea {
                    id: fb
                    property string glyph
                    property string label
                    property color tint: tk.dim
                    width: fbRow.implicitWidth + 22
                    height: 30
                    hoverEnabled: true
                    onPressed: ui.sound("press")
                    Frame { anchors.fill: parent; lit: fb.containsMouse; active: fb.pressed; accent: fb.tint }
                    Row {
                        id: fbRow
                        anchors.centerIn: parent
                        spacing: 7
                        Text { anchors.verticalCenter: parent.verticalCenter; text: fb.glyph; font.family: ui.glyphs; font.pixelSize: 14; color: fb.containsMouse ? tk.ink : fb.tint }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: ui.lab(fb.label)
                            font.family: tk.upper ? tk.mono : tk.ui
                            font.pixelSize: tk.upper ? 9 : 12
                            font.letterSpacing: tk.upper ? 1.6 : 0
                            color: fb.containsMouse ? tk.ink : tk.dim
                        }
                    }
                }
                FootButton {
                    readonly property string mode: ui.link ? (ui.link.presenceMode || "adaptive") : "adaptive"
                    visible: ui.online
                    glyph: mode === "island" ? "▭" : mode === "stage" ? "▣" : "◐"
                    label: mode.charAt(0).toUpperCase() + mode.slice(1)
                    tint: tk.accent2
                    onClicked: ui.link.setOption("presence", mode === "adaptive" ? "island" : mode === "island" ? "stage" : "adaptive")
                }
                FootButton { glyph: "\u{F036C}"; label: "Talk"; tint: tk.accent; onClicked: ui.talkRequested() }
                FootButton { glyph: "\u{F033E}"; label: "Lock"; onClicked: { ui.closeRequested(); sessions.lock() } }
                FootButton { glyph: "\u{F0904}"; label: "Sleep"; visible: sessions.canSuspend; onClicked: { ui.closeRequested(); sessions.suspend() } }
                FootButton { glyph: "\u{F0425}"; label: "Power"; tint: tk.neg; onClicked: { ui.closeRequested(); sessions.requestLogoutPrompt() } }
            }
        }
    }
}
