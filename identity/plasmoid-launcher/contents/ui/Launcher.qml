/*
    MARTIN OS command center (HUD language): rises from the orb in the panel.

    Sharp frames with corner brackets, cyan hairlines, mono labels, tick marks. No pills.
      header    session readout + greeting | clock
      ask bar   the orb lives in the bar and pulses as you type; first result = Ask MARTIN
      rail      Pinned, Recent, All apps, categories
      grid      app cells; right click pins/unpins
      MARTIN    last answer + one-click things to ask
      footer    you, talk, lock, sleep, power

    Keyboard first. Motion: transform/opacity only; backdrop pre-rendered and cached.
*/
import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import org.kde.kirigami as Kirigami
import org.kde.coreaddons as KCoreAddons
import org.kde.plasma.private.sessions

FocusScope {
    id: ui

    required property var link
    required property var apps
    required property var favorites
    required property var runner
    signal askRequested(string text)
    signal talkRequested()
    signal closeRequested()
    property var sfx: null          // Sfx.qml from the host, if sound is available
    function sound(name) { if (sfx) sfx.play(name) }

    readonly property string display: "Inter Variable"
    readonly property string mono: "JetBrainsMono Nerd Font"
    readonly property color ink: "#e6ecff"
    readonly property color soft: "#b8c1d9"
    readonly property color dim: "#7f8aa6"
    readonly property color faint: "#4f5870"
    readonly property color cyan: "#22d3ee"
    readonly property color violet: "#a855f7"
    readonly property color line: Qt.rgba(0.55, 0.80, 1.0, 0.13)

    Layout.preferredWidth: 1000
    Layout.preferredHeight: 690
    Layout.minimumWidth: 840
    Layout.minimumHeight: 560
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
        property real rise: 14
        PauseAnimation { duration: delay }
        ParallelAnimation {
            NumberAnimation { target: lift; property: "y"; from: rise; to: 0; duration: 420; easing.type: Easing.OutQuint }
            NumberAnimation { target: item; property: "opacity"; from: 0; to: 1; duration: 260; easing.type: Easing.OutCubic }
        }
    }
    ParallelAnimation {
        id: intro
        Rise { item: header; lift: headerLift; delay: 0 }
        Rise { item: askBar; lift: askLift; delay: 40 }
        Rise { item: railBox; lift: railLift; delay: 80 }
        Rise { item: gridBox; lift: gridLift; delay: 110; rise: 20 }
        Rise { item: martinBox; lift: martinLift; delay: 140; rise: 20 }
        Rise { item: footer; lift: footerLift; delay: 170; rise: 6 }
    }

    SessionManagement { id: sessions }
    KCoreAddons.KUser { id: kuser }

    // ---- HUD primitives ---------------------------------------------------------------
    // Four corner brackets; the signature of every MARTIN frame.
    component Brackets: Item {
        property color color: ui.cyan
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
    // A frame: faint fill, hairline, brackets (bright when active).
    component Frame: Item {
        property bool lit: false
        onLitChanged: if (lit && ui.visible) ui.sound("hover")
        property bool active: false
        property color accent: ui.cyan
        property real fillAlpha: 0.0
        Rectangle {
            anchors.fill: parent
            radius: 2
            color: parent.active ? Qt.alpha(parent.accent, 0.10) : parent.lit ? Qt.rgba(1, 1, 1, 0.045) : Qt.rgba(0.02, 0.03, 0.07, parent.fillAlpha)
            border.width: 1
            border.color: parent.active ? Qt.alpha(parent.accent, 0.35) : parent.lit ? Qt.rgba(0.6, 0.85, 1, 0.16) : "transparent"
            Behavior on color { ColorAnimation { duration: 110 } }
            Behavior on border.color { ColorAnimation { duration: 110 } }
        }
        Brackets {
            anchors.fill: parent
            color: parent.active ? parent.accent : Qt.alpha(parent.accent, 0.8)
            opacity: parent.lit || parent.active ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 110 } }
        }
    }
    // A section panel: dark body, hairline, dim brackets always, title tab.
    component Panel: Item {
        property string title
        Rectangle {
            anchors.fill: parent
            radius: 2
            color: Qt.rgba(0.02, 0.03, 0.07, 0.55)
            border.width: 1
            border.color: ui.line
        }
        Brackets { anchors.fill: parent; color: Qt.alpha(ui.cyan, 0.55); len: 12 }
        Text {
            visible: parent.title.length > 0
            x: 14; y: 10
            text: parent.title
            font.family: ui.mono
            font.pixelSize: 10
            font.letterSpacing: 2.8
            color: ui.dim
        }
    }
    component Label: Text {
        font.family: ui.mono
        font.pixelSize: 10
        font.letterSpacing: 2.6
        color: ui.faint
    }

    // ---- backdrop: a slice of the nebula + a faint dot grid ---------------------------------
    Item {
        id: backdropSrc
        anchors.fill: parent
        visible: false
        layer.enabled: true
        Image {
            anchors.fill: parent
            source: "backdrop.png"
            fillMode: Image.PreserveAspectCrop
            sourceSize.width: 1280
            opacity: 0.5
        }
        Rectangle {
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.03, 0.06, 0.05) }
                GradientStop { position: 0.6; color: Qt.rgba(0.02, 0.03, 0.06, 0.60) }
                GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.03, 0.06, 0.88) }
            }
        }
    }
    Rectangle { id: roundMask; anchors.fill: parent; radius: 10; visible: false; layer.enabled: true }
    MultiEffect { anchors.fill: parent; source: backdropSrc; maskEnabled: true; maskSource: roundMask }

    // ---- layout -------------------------------------------------------------------------
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        anchors.topMargin: 18
        spacing: 14

        // ---------------- header ----------------
        Item {
            id: header
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            transform: Translate { id: headerLift }
            Column {
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                Label {
                    text: "SESSION  //  " + (kuser.loginName || "").toUpperCase() + "@MARTIN-OS  //  "
                          + (!ui.link.online ? "LINK DOWN" : "LINK " + ui.link.brain.toUpperCase())
                    color: ui.dim
                }
                Text {
                    text: {
                        const h = clock.now.getHours()
                        const part = h < 5 ? "Good night" : h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening"
                        const name = (kuser.fullName || kuser.loginName || "").split(" ")[0]
                        return name ? part + ", " + name + "." : part + "."
                    }
                    font.family: ui.display
                    font.pixelSize: 30
                    font.weight: Font.ExtraLight
                    font.letterSpacing: -0.6
                    color: ui.ink
                }
            }
            // Clock readout: big digits + tick bar of the minute.
            Column {
                id: clock
                property date now: new Date()
                Timer { interval: 1000; running: ui.visible; repeat: true; triggeredOnStart: true; onTriggered: clock.now = new Date() }
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                spacing: 6
                Label {
                    anchors.right: parent.right
                    text: Qt.formatDate(clock.now, "ddd dd.MM.yyyy").toUpperCase()
                    color: Qt.alpha(ui.cyan, 0.8)
                }
                Row {
                    anchors.right: parent.right
                    spacing: 2
                    Text {
                        text: ui.pad(clock.now.getHours()) + ":" + ui.pad(clock.now.getMinutes())
                        font.family: ui.mono
                        font.pixelSize: 30
                        font.weight: Font.Light
                        color: ui.ink
                    }
                    Text {
                        anchors.baseline: parent.children[0].baseline
                        text: ui.pad(clock.now.getSeconds())
                        font.family: ui.mono
                        font.pixelSize: 13
                        color: Qt.alpha(ui.cyan, 0.8)
                    }
                }
                Row {   // 60 ticks, seconds lit
                    anchors.right: parent.right
                    spacing: 2
                    Repeater {
                        model: 30
                        Rectangle {
                            width: 2; height: index % 5 === 0 ? 6 : 3
                            anchors.bottom: parent.bottom
                            color: index * 2 <= clock.now.getSeconds() ? ui.cyan : Qt.rgba(1, 1, 1, 0.12)
                        }
                    }
                }
            }
        }

        // ---------------- ask bar ----------------
        Item {
            id: askBar
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            transform: Translate { id: askLift }
            Rectangle {
                anchors.fill: parent
                radius: 2
                color: Qt.rgba(0.02, 0.03, 0.07, 0.78)
                border.width: 1
                border.color: field.activeFocus ? Qt.alpha(ui.cyan, 0.45) : ui.line
                Behavior on border.color { ColorAnimation { duration: 200 } }
            }
            Brackets { anchors.fill: parent; color: ui.cyan; len: 14; th: 2; opacity: field.activeFocus ? 1 : 0.5 }
            // Scan line: sweeps once across the bar when it opens.
            Rectangle {
                id: scan
                width: 90; height: parent.height - 2; y: 1
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "transparent" }
                    GradientStop { position: 0.8; color: Qt.alpha(ui.cyan, 0.10) }
                    GradientStop { position: 1; color: Qt.alpha(ui.cyan, 0.35) }
                }
                opacity: 0
                SequentialAnimation {
                    running: ui.visible
                    PauseAnimation { duration: 180 }
                    ScriptAction { script: { scan.x = -scan.width; scan.opacity = 1 } }
                    NumberAnimation { target: scan; property: "x"; to: askBar.width; duration: 650; easing.type: Easing.InOutCubic }
                    NumberAnimation { target: scan; property: "opacity"; to: 0; duration: 80 }
                }
            }
            Orb {
                id: barOrb
                width: 92; height: 92
                x: -12
                anchors.verticalCenter: parent.verticalCenter
                mode: !ui.link.online ? "offline" : ui.link.state !== "idle" ? ui.link.state
                    : ui.searching && ui.sel === 0 ? "thinking" : "listening"
                level: Math.max(ui.keyPulse, ui.link.level)
                showHud: false
                sphereScale: 0.40
            }
            Rectangle { x: 72; width: 1; height: parent.height * 0.5; anchors.verticalCenter: parent.verticalCenter; color: ui.line }
            TextInput {
                id: field
                anchors.left: parent.left
                anchors.leftMargin: 88
                anchors.right: hint.left
                anchors.rightMargin: 12
                anchors.verticalCenter: parent.verticalCenter
                font.family: ui.display
                font.pixelSize: 19
                font.weight: Font.Light
                color: ui.ink
                selectionColor: Qt.alpha(ui.cyan, 0.35)
                selectedTextColor: "#ffffff"
                cursorDelegate: Rectangle { width: 9; height: field.font.pixelSize + 4; color: Qt.alpha(ui.cyan, 0.75); visible: field.cursorVisible }
                clip: true
                focus: true
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !field.text
                    text: "Ask " + ui.link.name + " anything, or search this computer"
                    font: field.font
                    color: ui.faint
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
                anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                visible: ui.searching
                text: ui.sel === 0 ? "[ ⏎ ASK ]" : "[ ⏎ OPEN ]"
                font.family: ui.mono
                font.pixelSize: 11
                font.letterSpacing: 2
                color: ui.sel === 0 ? "#d8b4fe" : ui.cyan
            }
            MouseArea {
                id: mic
                width: 46; height: 46
                anchors.right: parent.right
                anchors.rightMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                hoverEnabled: true
                onClicked: { ui.sound("press"); ui.talkRequested() }
                Frame { anchors.fill: parent; lit: mic.containsMouse; active: mic.containsMouse }
                Text { anchors.centerIn: parent; text: "\u{F036C}"; font.family: ui.mono; font.pixelSize: 19; color: ui.cyan; scale: mic.pressed ? 0.9 : 1 }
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
                Behavior on opacity { NumberAnimation { duration: 140 } }

                // Rail
                Panel {
                    id: railBox
                    title: "INDEX"
                    Layout.preferredWidth: 200
                    Layout.fillHeight: true
                    transform: Translate { id: railLift }
                    ListView {
                        id: railList
                        anchors.fill: parent
                        anchors.topMargin: 32
                        anchors.margins: 8
                        clip: true
                        spacing: 1
                        boundsBehavior: Flickable.StopAtBounds
                        model: ui.apps.count + 1
                        currentIndex: ui.rail + 1
                        highlightFollowsCurrentItem: false
                        delegate: MouseArea {
                            id: railItem
                            readonly property int row: index - 1
                            readonly property bool on: ui.rail === row
                            readonly property string label: { ui.stamp; return ui.railLabel(row) }
                            width: railList.width
                            height: label.length ? 36 : 0
                            visible: label.length > 0
                            hoverEnabled: true
                            onClicked: { if (ui.rail !== row) ui.sound("select"); ui.rail = row }
                            Frame { anchors.fill: parent; lit: railItem.containsMouse; active: railItem.on }
                            Text {
                                id: railIdx
                                x: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: ui.pad(index)
                                font.family: ui.mono
                                font.pixelSize: 9
                                color: railItem.on ? ui.cyan : ui.faint
                            }
                            Text {
                                id: railGlyph
                                anchors.left: railIdx.right
                                anchors.leftMargin: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: ui.glyphFor(railItem.label)
                                font.family: ui.mono
                                font.pixelSize: 14
                                color: railItem.on ? ui.cyan : ui.dim
                            }
                            Text {
                                anchors.left: railGlyph.right
                                anchors.leftMargin: 10
                                anchors.right: parent.right
                                anchors.rightMargin: 8
                                anchors.verticalCenter: parent.verticalCenter
                                elide: Text.ElideRight
                                text: railItem.label
                                font.family: ui.display
                                font.pixelSize: 13
                                color: railItem.on ? ui.ink : ui.soft
                            }
                        }
                        Keys.onUpPressed: { ui.sound("select"); ui.rail = Math.max(-1, ui.rail - 1) }
                        Keys.onDownPressed: { ui.sound("select"); ui.rail = Math.min(ui.apps.count - 1, ui.rail + 1) }
                        Keys.onRightPressed: { grid.forceActiveFocus(); grid.currentIndex = 0 }
                    }
                }

                // Grid
                Panel {
                    id: gridBox
                    title: ui.railLabel(ui.rail).toUpperCase() + "  //  " + grid.count + (grid.count === 1 ? " ITEM" : " ITEMS")
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    transform: Translate { id: gridLift }
                    GridView {
                        id: grid
                        anchors.fill: parent
                        anchors.topMargin: 32
                        anchors.margins: 8
                        clip: true
                        model: ui.content
                        cellWidth: Math.floor(width / 5)
                        cellHeight: 100
                        boundsBehavior: Flickable.StopAtBounds
                        currentIndex: -1
                        highlightFollowsCurrentItem: false
                        flickDeceleration: 4000
                        maximumFlickVelocity: 5000
                        transform: Translate { id: gridSlide }
                        ParallelAnimation {
                            id: gridIn
                            NumberAnimation { target: grid; property: "opacity"; from: 0; to: 1; duration: 200 }
                            NumberAnimation { target: gridSlide; property: "x"; from: 12; to: 0; duration: 300; easing.type: Easing.OutCubic }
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
                                scale: tile.pressed ? 0.92 : tile.lit ? 1.06 : 1
                                Behavior on scale { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                                Behavior on y { NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
                            }
                            Text {
                                anchors.top: icon.bottom
                                anchors.topMargin: 11
                                anchors.horizontalCenter: parent.horizontalCenter
                                width: parent.width - 16
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: model.display
                                font.family: ui.display
                                font.pixelSize: 12
                                color: tile.lit ? ui.ink : ui.soft
                            }
                            Text {
                                visible: ui.rail >= 0 && ui.favorites.isFavorite(model.favoriteId || "")
                                anchors.top: parent.top
                                anchors.right: parent.right
                                anchors.margins: 9
                                text: "\u{F0403}"
                                font.family: ui.mono
                                font.pixelSize: 10
                                color: Qt.alpha(ui.cyan, 0.7)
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
                            text: ui.rail < 0 ? "[ RIGHT-CLICK ANY APP TO PIN IT HERE ]" : "[ EMPTY ]"
                        }
                    }
                }

                // MARTIN column
                Panel {
                    id: martinBox
                    title: "\u{F06A9}  " + ui.link.name.toUpperCase()
                    Layout.preferredWidth: 256
                    Layout.fillHeight: true
                    transform: Translate { id: martinLift }
                    Column {
                        anchors.fill: parent
                        anchors.topMargin: 36
                        anchors.margins: 14
                        spacing: 10
                        // Live state readout
                        Row {
                            spacing: 8
                            Rectangle {
                                width: 6; height: 6
                                anchors.verticalCenter: parent.verticalCenter
                                color: !ui.link.online ? "#6b7280" : ui.link.state === "thinking" ? "#c084fc"
                                     : ui.link.state === "listening" ? ui.cyan : ui.link.state === "speaking" ? "#60a5fa" : "#34d399"
                                SequentialAnimation on opacity {
                                    running: ui.visible
                                    loops: Animation.Infinite
                                    NumberAnimation { to: 0.3; duration: 700 }
                                    NumberAnimation { to: 1; duration: 700 }
                                }
                            }
                            Label {
                                text: !ui.link.online ? "OFFLINE" : ui.link.state === "idle" ? "STANDING BY"
                                    : ui.link.state === "thinking" && ui.link.activity ? ui.link.activity.toUpperCase().slice(0, 24)
                                    : ui.link.state.toUpperCase()
                                color: ui.soft
                            }
                        }
                        Column {
                            width: parent.width
                            spacing: 6
                            visible: ui.link.reply.length > 0
                            Label { text: "LAST ANSWER" }
                            Text {
                                width: parent.width
                                text: ui.link.reply
                                wrapMode: Text.WordWrap
                                maximumLineCount: 5
                                elide: Text.ElideRight
                                font.family: ui.display
                                font.pixelSize: 12
                                lineHeight: 1.25
                                color: ui.soft
                            }
                        }
                        Rectangle { width: parent.width; height: 1; color: ui.line }
                        Label { text: "QUICK ASKS" }
                        Repeater {
                            model: ["What's on my plate today?", "Play something I'd like",
                                    "Tidy up my Downloads folder", "Weather tomorrow?",
                                    "25-minute focus timer"]
                            delegate: MouseArea {
                                id: sug
                                width: parent.width
                                height: 34
                                hoverEnabled: true
                                onClicked: { ui.sound("ask"); ui.askRequested(modelData) }
                                Frame { anchors.fill: parent; lit: sug.containsMouse; active: sug.pressed; accent: ui.violet }
                                Text {
                                    id: sugIdx
                                    x: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "›"
                                    font.family: ui.mono
                                    font.pixelSize: 14
                                    color: sug.containsMouse ? "#d8b4fe" : ui.faint
                                }
                                Text {
                                    anchors.left: sugIdx.right
                                    anchors.leftMargin: 9
                                    anchors.right: parent.right
                                    anchors.rightMargin: 8
                                    anchors.verticalCenter: parent.verticalCenter
                                    elide: Text.ElideRight
                                    text: modelData
                                    font.family: ui.display
                                    font.pixelSize: 12
                                    color: sug.containsMouse ? ui.ink : ui.soft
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
                Behavior on opacity { NumberAnimation { duration: 140 } }

                MouseArea {
                    id: askRow
                    width: parent.width
                    height: 60
                    hoverEnabled: true
                    onClicked: { ui.sel = 0; ui.activate() }
                    Frame { anchors.fill: parent; lit: askRow.containsMouse; active: ui.sel === 0; accent: ui.violet; fillAlpha: 0.5 }
                    Text {
                        id: askGlyph
                        x: 20
                        anchors.verticalCenter: parent.verticalCenter
                        text: "\u{F0B79}"
                        font.family: ui.mono
                        font.pixelSize: 20
                        color: "#d8b4fe"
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
                            text: "Ask " + ui.link.name + ": “" + ui.query + "”"
                            font.family: ui.display
                            font.pixelSize: 15
                            color: ui.ink
                        }
                        Label {
                            text: ui.link.online ? "ANSWERS OUT LOUD  //  CAN OPERATE YOUR APPS  //  " + ui.link.brain.toUpperCase() : "MARTIN IS OFFLINE"
                        }
                    }
                }
                Label {
                    id: resultsLabel
                    anchors.top: askRow.bottom
                    anchors.topMargin: 14
                    x: 2
                    visible: ui.resultCount > 0
                    text: "ON THIS COMPUTER  //  " + ui.resultCount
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
                        Text {
                            id: rIdx
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            text: ui.pad(index + 1)
                            font.family: ui.mono
                            font.pixelSize: 9
                            color: row.selected ? ui.cyan : ui.faint
                        }
                        Kirigami.Icon {
                            id: rIcon
                            source: model.decoration
                            width: 30; height: 30
                            anchors.left: rIdx.right
                            anchors.leftMargin: 12
                            anchors.verticalCenter: parent.verticalCenter
                        }
                        Column {
                            anchors.left: rIcon.right
                            anchors.leftMargin: 14
                            anchors.right: parent.right
                            anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 2
                            Text {
                                width: parent.width
                                elide: Text.ElideRight
                                text: model.display
                                font.family: ui.display
                                font.pixelSize: 14
                                color: ui.ink
                            }
                            Text {
                                width: parent.width
                                elide: Text.ElideMiddle
                                visible: text.length > 0
                                text: model.description || ""
                                font.family: ui.mono
                                font.pixelSize: 10
                                color: ui.dim
                            }
                        }
                        opacity: 0
                        transform: Translate { id: rowSlide; x: -8 }
                        Component.onCompleted: rowIn.start()
                        ParallelAnimation {
                            id: rowIn
                            NumberAnimation { target: row; property: "opacity"; to: 1; duration: 160 + Math.min(index, 8) * 20 }
                            NumberAnimation { target: rowSlide; property: "x"; to: 0; duration: 220 + Math.min(index, 8) * 20; easing.type: Easing.OutCubic }
                        }
                    }
                }
                Label {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: askRow.bottom
                    anchors.topMargin: 48
                    visible: ui.resultCount === 0 && !ui.runner.querying
                    text: "[ NO LOCAL MATCH  //  ENTER ASKS " + ui.link.name.toUpperCase() + " ]"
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
                    Rectangle { anchors.fill: parent; color: Qt.alpha(ui.cyan, 0.10); border.width: 1; border.color: ui.line }
                    Brackets { anchors.fill: parent; len: 6; th: 1.2 }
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
                        font.family: ui.mono
                        font.pixelSize: 12
                        color: ui.ink
                    }
                }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2
                    Text { text: kuser.fullName || kuser.loginName; font.family: ui.display; font.pixelSize: 13; color: ui.soft }
                    Label { text: "MARTIN OS  //  AGENTIC"; font.pixelSize: 8 }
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
                    property color tint: ui.dim
                    width: fbRow.implicitWidth + 24
                    height: 30
                    hoverEnabled: true
                    onPressed: ui.sound("press")
                    Frame { anchors.fill: parent; lit: fb.containsMouse; active: fb.pressed; accent: fb.tint }
                    Row {
                        id: fbRow
                        anchors.centerIn: parent
                        spacing: 8
                        Text { anchors.verticalCenter: parent.verticalCenter; text: fb.glyph; font.family: ui.mono; font.pixelSize: 14; color: fb.containsMouse ? ui.ink : fb.tint }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: fb.label; font.family: ui.mono; font.pixelSize: 10; font.letterSpacing: 2; color: fb.containsMouse ? ui.ink : ui.dim }
                    }
                }
                // How much screen MARTIN takes: adaptive (Island, stage when the work is big),
                // always the Island, or always the stage. Click cycles.
                FootButton {
                    readonly property string mode: ui.link.presenceMode || "adaptive"
                    visible: ui.link.online
                    glyph: mode === "island" ? "▭" : mode === "stage" ? "▣" : "◐"
                    label: mode.toUpperCase()
                    tint: ui.violet
                    onClicked: ui.link.setOption("presence", mode === "adaptive" ? "island" : mode === "island" ? "stage" : "adaptive")
                }
                FootButton { glyph: "\u{F036C}"; label: "TALK"; tint: ui.cyan; onClicked: ui.talkRequested() }
                FootButton { glyph: "\u{F033E}"; label: "LOCK"; onClicked: { ui.closeRequested(); sessions.lock() } }
                FootButton { glyph: "\u{F0904}"; label: "SLEEP"; visible: sessions.canSuspend; onClicked: { ui.closeRequested(); sessions.suspend() } }
                FootButton { glyph: "\u{F0425}"; label: "POWER"; tint: "#fb7185"; onClicked: { ui.closeRequested(); sessions.requestLogoutPrompt() } }
            }
        }
    }
}
