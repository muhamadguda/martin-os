// The artifact panel: MARTIN's rich answer, on glass, next to the orb.
// Blocks: text · image · gallery · chart · table · options · stats · callout · sources.
// Design notes: the panel sizes to its content (no dead glass), prices are pulled out
// of option text and made the loudest thing on a card, product shots sit on a soft
// studio tile, and a slow conic light travels around the edge while it's on screen.
import QtQuick
import QtQuick.Shapes
import QtQuick.Effects

Item {
    id: view

    property var artifact: null
    property int choice: -1
    property color accent: "#60a5fa"
    property color accent2: "#a78bfa"
    property string display: "Inter Variable"
    property string mono: "JetBrainsMono Nerd Font"
    property string botName: "Martin"
    signal chosen(int index)
    property bool embedded: false
    property bool interactive: true
    property bool reducedMotion: false
    property real textScale: 1
    property var palette: ({})
    function col(key,fallback){return palette[key] || fallback}
    function surface(alpha){return embedded ? Qt.alpha(ink,alpha) : Qt.rgba(1,1,1,alpha)}
    function font(size){return Math.round(size*textScale)}
    function motion(ms){return reducedMotion || embedded ? 0 : ms}
    function renderedTypes(){const types=[];for(let i=0;i<resultBlocks.count;i++){const loader=resultBlocks.itemAt(i);if(loader && loader.item && loader.status===Loader.Ready)types.push(loader.modelData.type)}return types}
    readonly property real scrollPosition: flick.contentY
    readonly property real scrollMaximum: Math.max(0,flick.contentHeight-flick.height)

    readonly property color ink: col("ink", "#eef2fb")
    readonly property color dim: col("dim", "#96a0b8")
    readonly property color faint: view.surface(0.07)
    readonly property int pad: embedded ? 0 : 44
    // Height the content wants; the overlay uses it so the panel never shows empty glass.
    readonly property real naturalHeight: header.implicitHeight + body.implicitHeight + footer.height + pad * 2 + 40

    function scrollBy(dir) {
        flick.contentY = Math.max(0, Math.min(flick.contentHeight - flick.height, flick.contentY + dir * flick.height * 0.8))
    }

    // ---- helpers: prices -------------------------------------------------------------
    readonly property var priceRx: /(?:(EGP|USD|EUR|GBP|SAR|AED|US\$|\$|€|£)\s?([\d][\d,.]*))|(?:([\d][\d,.]*)\s?(EGP|USD|EUR|GBP|SAR|AED|\$|€|£|pounds?))/i
    function money(txt) {
        var m = String(txt || "").match(priceRx)
        if (!m) return null
        var num = m[2] || m[3], cur = (m[1] || m[4] || "").toUpperCase().replace("POUNDS", "EGP").replace("POUND", "EGP")
        return { text: (cur === "$" || cur === "US$" || cur === "€" || cur === "£") ? cur + num : num + " " + cur,
                 value: parseFloat(String(num).replace(/,/g, "")), raw: m[0] }
    }
    function offer(it) {
        var src = it.price ? String(it.price) : String(it.subtitle || "")
        var was = null
        var wm = String(it.was || src).match(/was\s+([^)—–-]+)/i)
        if (it.was) was = money(it.was)
        else if (wm) was = money(wm[1])
        var now = money(it.price || src.replace(/\(?was\s+[^)—–]+\)?/i, ""))
        var off = now && was && was.value > now.value ? Math.round((1 - now.value / was.value) * 100) : 0
        var meta = String(it.subtitle || "")
        if (!it.price && now) meta = meta.replace(/^[^—–]*?[\d][\d,.]*\s?\w*\s*(\(was[^)]*\))?\s*[—–-]\s*/i, "")
        return { now: now, was: was, off: off, meta: meta }
    }

    // ---- surface: glow, conic edge, glass ---------------------------------------------
    Rectangle {                                   // soft accent glow around the panel
        id: glowSrc
        anchors.fill: card
        radius: card.radius
        color: Qt.alpha(view.accent, 0.55)
        visible: false
    }
    MultiEffect {
        anchors.fill: glowSrc
        source: glowSrc
        visible: !view.embedded
        blurEnabled: true; blur: 1.0; blurMax: 64
        opacity: 0.35
    }
    Shape {                                       // travelling light on the edge
        id: edge
        visible: !view.embedded
        anchors.fill: card
        anchors.margins: -1.5
        preferredRendererType: Shape.CurveRenderer
        property real spin: 0
        NumberAnimation on spin { from: 0; to: 360; duration: view.motion(9000); running: !view.reducedMotion && !view.embedded; loops: Animation.Infinite }
        ShapePath {
            strokeWidth: -1
            fillGradient: ConicalGradient {
                centerX: edge.width / 2; centerY: edge.height / 2; angle: edge.spin
                GradientStop { position: 0.00; color: Qt.alpha(view.accent, 0.95) }
                GradientStop { position: 0.18; color: "transparent" }
                GradientStop { position: 0.50; color: Qt.alpha(view.accent2, 0.7) }
                GradientStop { position: 0.68; color: "transparent" }
                GradientStop { position: 1.00; color: Qt.alpha(view.accent, 0.95) }
            }
            PathRectangle { width: edge.width; height: edge.height; radius: card.radius + 1.5 }
        }
    }
    Rectangle {
        id: card
        anchors.fill: parent
        radius: view.embedded ? 0 : 28
        gradient: Gradient {
            GradientStop { position: 0; color: view.embedded ? view.col("bg", "#10121d") : Qt.rgba(0.075, 0.085, 0.13, 0.97) }
            GradientStop { position: 1; color: view.embedded ? view.col("bg", "#10121d") : Qt.rgba(0.045, 0.05, 0.08, 0.97) }
        }
        border.width: view.embedded ? 0 : 1
        border.color: view.surface(0.06)
        clip: true
        // accent light pooled in the top-right corner
        Rectangle {
            visible: !view.embedded
            width: parent.width * 0.7; height: width; radius: width / 2
            x: parent.width * 0.55; y: -width * 0.62
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.alpha(view.accent, 0.16) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
        // one light sweep across the glass when a new artifact opens
        Rectangle {
            id: sweep
            width: parent.width * 0.35; height: parent.height * 2
            rotation: 20; y: -parent.height * 0.5
            x: -width * 2
            opacity: 0.10
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "transparent" }
                GradientStop { position: 0.5; color: "white" }
                GradientStop { position: 1; color: "transparent" }
            }
            NumberAnimation on x { id: sweepAnim; running: false; from: -sweep.width * 2; to: card.width + sweep.width; duration: view.motion(1400); easing.type: Easing.InOutQuad }
        }
    }
    // Live artifacts grow block by block: a ListModel of indices adds only the new
    // delegate (existing blocks don't re-animate); changed content updates in place.
    property string shownId: ""
    property var blocks: []
    ListModel { id: blockModel }
    onArtifactChanged: {
        if (!artifact) return
        var b = artifact.blocks || []
        if (artifact.id !== shownId || b.length < blockModel.count) {
            shownId = artifact.id
            flick.contentY = 0
            blockModel.clear()
            if(!view.embedded && !view.reducedMotion)sweepAnim.restart()
        }
        blocks = b
        for (var i = blockModel.count; i < b.length; i++) blockModel.append({ i: i })
    }
    MouseArea { anchors.fill: parent; onWheel: w => view.scrollBy(w.angleDelta.y < 0 ? 0.3 : -0.3) }

    // ---- header ---------------------------------------------------------------------
    Column {
        id: header
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: view.pad; rightMargin: view.pad; topMargin: view.embedded ? 0 : view.pad - 6 }
        spacing: 10
        Row {
            spacing: 8
            Rectangle {
                width: 8; height: 8; radius: 4; color: view.accent; anchors.verticalCenter: parent.verticalCenter
                SequentialAnimation on opacity { running: !view.reducedMotion && !view.embedded; loops: Animation.Infinite; NumberAnimation { to: 0.3; duration: view.motion(1100) } NumberAnimation { to: 1; duration: view.motion(1100) } }
            }
            Repeater {
                model: {
                    var a = view.artifact, chips = [view.botName.toUpperCase()]
                    if (!a) return chips
                    var nOpt = 0, nSrc = 0
                    for (var i = 0; i < a.blocks.length; i++) {
                        if (a.blocks[i].type === "options") nOpt = (a.blocks[i].items || []).length
                        if (a.blocks[i].type === "sources") nSrc = (a.blocks[i].items || []).length
                    }
                    if (nOpt) chips.push(nOpt + " OPTIONS")
                    if (nSrc) chips.push(nSrc + (nSrc === 1 ? " SOURCE" : " SOURCES"))
                    if (a.created) chips.push(a.created.slice(11))
                    return chips
                }
                Rectangle {
                    height: 22; radius: 11
                    width: chipText.implicitWidth + 16
                    color: index === 0 ? Qt.alpha(view.accent, 0.16) : view.surface(0.05)
                    border.color: index === 0 ? Qt.alpha(view.accent, 0.4) : view.surface(0.07)
                    Text { textFormat:Text.PlainText; id: chipText; anchors.centerIn: parent; text: modelData; font.family: view.mono; font.pixelSize: view.font(11)
                           font.letterSpacing: 1.8; color: index === 0 ? view.accent : view.dim }
                }
            }
        }
        Text { textFormat:Text.PlainText;
            width: parent.width
            text: view.artifact ? view.artifact.title : ""
            font.family: view.display; font.pixelSize: view.font(view.embedded ? 28 : 38); font.weight: Font.DemiBold; font.letterSpacing: -0.6
            color: view.ink; wrapMode: Text.WordWrap; lineHeight: 1.04; maximumLineCount: view.embedded ? 2 : 100; elide: Text.ElideRight
        }
        Rectangle {
            width: 56; height: 3; radius: 1.5
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: view.accent } GradientStop { position: 1; color: view.accent2 } }
        }
        Text { textFormat:Text.PlainText;
            width: parent.width
            visible: text !== ""
            text: view.artifact ? (view.artifact.subtitle || "") : ""
            font.family: view.display; font.pixelSize: view.font(16); color: view.dim; wrapMode: Text.WordWrap; maximumLineCount: view.embedded ? 3 : 100; elide: Text.ElideRight
        }
        Row {                                          // live status: what MARTIN is doing
            visible: !!(view.artifact && view.artifact.live)
            spacing: 10
            Row {
                spacing: 4; anchors.verticalCenter: parent.verticalCenter
                Repeater {
                    model: 3
                    Rectangle {
                        width: 6; height: 6; radius: 3; color: view.accent
                        SequentialAnimation on opacity {
                            running: !view.reducedMotion && !view.embedded; loops: Animation.Infinite
                            PauseAnimation { duration: view.motion(index * 160) }
                            NumberAnimation { to: 1; duration: view.motion(320) }
                            NumberAnimation { to: 0.25; duration: view.motion(480) }
                            PauseAnimation { duration: view.motion((2 - index) * 160) }
                        }
                    }
                }
            }
            Text { textFormat:Text.PlainText; text: view.artifact && view.artifact.status ? view.artifact.status : "Working on it…"
                   color: view.accent; font.family: view.mono; font.pixelSize: view.font(13) }
        }
    }

    // ---- body -------------------------------------------------------------------------
    Flickable {
        id: flick
        anchors { left: parent.left; right: parent.right; top: header.bottom; bottom: footer.top
                  leftMargin: view.pad; rightMargin: view.pad - 14; topMargin: 26; bottomMargin: 14 }
        contentWidth: width
        contentHeight: body.implicitHeight + 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Behavior on contentY { NumberAnimation { duration: view.motion(420); easing.type: Easing.OutCubic } }

        Column {
            id: body
            width: flick.width - 14
            spacing: 26
            Repeater {
                id:resultBlocks
                model: blockModel
                delegate: Loader {
                    id: blockLoader
                    required property int i
                    readonly property int index: i
                    readonly property var modelData: view.blocks[i] || ({})
                    property var block: modelData
                    property bool lead: index === 0 && modelData.type === "text"
                    width: body.width
                    sourceComponent: ({ text: textBlock, image: imageBlock, gallery: galleryBlock, chart: chartBlock,
                                        table: tableBlock, options: optionsBlock, sources: sourcesBlock,
                                        stats: statsBlock, callout: calloutBlock, steps: stepsBlock,
                                        checklist: checklistBlock, list: listBlock, timeline: timelineBlock,
                                        code: codeBlock, quote: quoteBlock, keyvalue: keyvalueBlock,
                                        hero: heroBlock, progress: progressBlock, timer: timerBlock,
                                        media: mediaBlock, profile: profileBlock })[modelData.type] || null
                    opacity: 0
                    transform: Translate { id: rise; y: 18 }
                    Component.onCompleted: enter.start()
                    SequentialAnimation {
                        id: enter
                        PauseAnimation { duration: view.motion(160 + blockLoader.index * 110) }
                        ParallelAnimation {
                            NumberAnimation { target: blockLoader; property: "opacity"; to: 1; duration: view.motion(480); easing.type: Easing.OutCubic }
                            NumberAnimation { target: rise; property: "y"; to: 0; duration: view.motion(620); easing.type: Easing.OutCubic }
                        }
                    }
                }
            }
            // While a live artifact is still being built: a shimmering placeholder card.
            Rectangle {
                visible: !!(view.artifact && view.artifact.live)
                width: body.width; height: 86; radius: 16
                color: view.surface(0.03); border.color: view.surface(0.05)
                clip: true
                Column {
                    x: 20; anchors.verticalCenter: parent.verticalCenter; spacing: 10
                    Rectangle { width: body.width * 0.55; height: 12; radius: 6; color: view.surface(0.06) }
                    Rectangle { width: body.width * 0.35; height: 10; radius: 5; color: view.surface(0.045) }
                }
                Rectangle {
                    width: parent.width * 0.4; height: parent.height; opacity: 0.5
                    gradient: Gradient { orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "transparent" }
                        GradientStop { position: 0.5; color: view.surface(0.07) }
                        GradientStop { position: 1; color: "transparent" } }
                    NumberAnimation on x { from: -parent.width * 0.4; to: parent.width; duration: view.motion(1400); running: !view.reducedMotion && !view.embedded; loops: Animation.Infinite }
                }
            }
        }
    }
    Rectangle {                                   // hairline scrollbar
        visible: flick.contentHeight > flick.height + 2
        x: parent.width - 16; width: 2; radius: 1
        y: flick.y + flick.visibleArea.yPosition * flick.height
        height: Math.max(24, flick.visibleArea.heightRatio * flick.height)
        color: view.surface(0.28)
    }

    // ---- footer: what you can say ------------------------------------------------------
    Row {
        id: footer
        anchors { left: parent.left; bottom: parent.bottom; leftMargin: view.pad; bottomMargin: view.embedded ? 0 : 26 }
        height: view.embedded ? 0 : 26
        visible: !view.embedded
        spacing: 18
        readonly property bool hasOptions: {
            var a = view.artifact
            if (!a) return false
            for (var i = 0; i < a.blocks.length; i++) if (a.blocks[i].type === "options") return true
            return false
        }
        component Hint: Row {
            property string key
            property string label
            spacing: 7
            Rectangle {
                height: 22; width: Math.max(22, k.implicitWidth + 12); radius: 6
                color: view.surface(0.06); border.color: view.surface(0.12)
                Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 2; radius: 1; color: Qt.rgba(0, 0, 0, 0.35) }
                Text { textFormat:Text.PlainText; id: k; anchors.centerIn: parent; text: parent.parent.key; color: view.ink; font.family: view.mono; font.pixelSize: view.font(11) }
            }
            Text { textFormat:Text.PlainText; anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: view.col("dim", "#6b7590"); font.family: view.display; font.pixelSize: view.font(13) }
        }
        Hint { visible: footer.hasOptions; key: "1 · 2 · 3"; label: "say a number or a name" }
        Hint { key: "“pin it”"; label: "keep on desktop" }
        Hint { key: "Esc"; label: "close" }
    }

    // ---- rounded image ------------------------------------------------------------------
    component RoundedImage: Item {
        id: ri
        property alias source: img.source
        property real radius: 16
        property bool cover: true
        property bool studio: false                 // product shot: sit it on a soft tile
        implicitHeight: img.status === Image.Ready ? Math.min(width * img.implicitHeight / Math.max(1, img.implicitWidth), 440) : width * 0.56
        Rectangle {
            anchors.fill: parent; radius: ri.radius
            gradient: Gradient {
                // Product shots come on white: a white tile makes that background vanish.
                GradientStop { position: 0; color: ri.studio ? "#ffffff" : view.surface(0.04) }
                GradientStop { position: 1; color: ri.studio ? "#f1f2f5" : view.surface(0.04) }
            }
            Text { textFormat:Text.PlainText; anchors.centerIn: parent; visible: img.status !== Image.Ready
                   text: !img.source || img.status === Image.Error ? "image unavailable offline" : "loading…"
                   color: view.col("dim", "#6b7590"); font.pixelSize: view.font(12); font.family: view.mono }
        }
        // Rounded corners via a masking layer on the container (Qt's documented pattern;
        // an effect reading from a hidden Image didn't draw at all).
        Item {
            id: clipper
            anchors.fill: parent
            layer.enabled: true
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: mask
                maskThresholdMin: 0.5
                maskSpreadAtMin: 1.0
            }
            Image {
                id: img
                anchors.fill: parent
                anchors.margins: ri.studio ? parent.width * 0.04 : 0
                fillMode: ri.cover && !ri.studio ? Image.PreserveAspectCrop : Image.PreserveAspectFit
                asynchronous: true; smooth: true; mipmap: true
                sourceSize.width: view.embedded ? 768 : 1400
                opacity: status === Image.Ready ? 1 : 0
                Behavior on opacity { NumberAnimation { duration: view.motion(350) } }
            }
        }
        Item {
            id: mask
            anchors.fill: parent
            layer.enabled: true
            visible: false
            Rectangle { anchors.fill: parent; radius: ri.radius; color: "black" }
        }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.color: view.surface(0.08) }
    }

    // ---- blocks -------------------------------------------------------------------------
    Component {
        id: textBlock
        Text {
            text: parent ? parent.block.text || "" : ""
            textFormat: Text.MarkdownText
            wrapMode: Text.WordWrap
            font.family: view.display
            font.pixelSize: view.font(parent && parent.lead ? 20 : 17)
            font.weight: parent && parent.lead ? Font.Light : Font.Normal
            color: parent && parent.lead ? view.col("ink", "#dfe5f3") : view.col("soft", "#cfd6e6")
            linkColor: view.accent
            lineHeight: 1.42
            onLinkActivated: link => Qt.openUrlExternally(link)
        }
    }
    Component {
        id: imageBlock
        Column {
            spacing: 10
            RoundedImage { width: parent.width; source: parent.parent ? parent.parent.block.src || "" : "" }
            Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: parent.parent ? (parent.parent.block.caption || "") : ""
                   color: view.dim; font.pixelSize: view.font(13); font.family: view.display; font.italic: true; wrapMode: Text.WordWrap }
        }
    }
    Component {
        id: galleryBlock
        Flow {
            id: flow
            spacing: 14
            readonly property var imgs: parent ? (parent.block.images || []) : []
            readonly property int cols: imgs.length >= 3 ? 3 : Math.max(1, imgs.length)
            Repeater {
                model: flow.imgs
                Column {
                    width: (flow.width - flow.spacing * (flow.cols - 1)) / flow.cols
                    spacing: 6
                    RoundedImage { width: parent.width; height: width * 0.72; implicitHeight: height; source: modelData.src }
                    Text { textFormat:Text.PlainText; width: parent.width; text: modelData.caption || ""; visible: text !== ""; color: view.dim
                           font.pixelSize: view.font(12); font.family: view.display; elide: Text.ElideRight }
                }
            }
        }
    }
    Component {
        id: statsBlock
        Row {
            id: stats
            spacing: 14
            readonly property var items: parent ? (parent.block.items || []) : []
            readonly property real w: (width - spacing * Math.max(0, items.length - 1)) / Math.max(1, items.length)
            Repeater {
                model: stats.items
                Rectangle {
                    width: stats.w; height: 108; radius: 18
                    color: view.surface(0.04); border.color: view.surface(0.07)
                    Rectangle { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 18 } width: 3; radius: 1.5
                                color: index % 2 ? view.accent2 : view.accent }
                    Column {
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 34; rightMargin: 14 }
                        spacing: 4
                        Row {
                            spacing: 8; width: parent.width
                            Text { textFormat:Text.PlainText; visible: !!modelData.icon; text: modelData.icon || ""; font.pixelSize: view.font(26); anchors.verticalCenter: parent.verticalCenter }
                            Text { textFormat:Text.PlainText; text: String(modelData.value); color: view.ink; font.family: view.display; font.pixelSize: view.font(32)
                                   font.weight: Font.DemiBold; font.letterSpacing: -0.5; elide: Text.ElideRight
                                   width: parent.width - (modelData.icon ? 40 : 0) }
                        }
                        Row { spacing: 8
                            Text { textFormat:Text.PlainText; text: modelData.label || ""; color: view.dim; font.family: view.display; font.pixelSize: view.font(13) }
                            Text { textFormat:Text.PlainText; visible: !!modelData.delta; text: modelData.delta || ""; font.pixelSize: view.font(12); font.family: view.mono
                                   color: String(modelData.delta || "").trim().charAt(0) === "-" ? "#fb7185" : view.col("pos", "#34d399") } }
                    }
                }
            }
        }
    }
    // Numbered how-to steps, optionally with an image or a command per step.
    Component {
        id: stepsBlock
        Column {
            id: steps
            spacing: 0
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            Text { textFormat:Text.PlainText; visible: !!steps.b.title; text: steps.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium; bottomPadding: 14 }
            Repeater {
                model: steps.items
                Item {
                    required property var modelData
                    required property int index
                    width: steps.width
                    height: stepCol.implicitHeight + 26
                    // the rail connecting the steps
                    Rectangle { x: 17; y: 38; width: 2; height: parent.height - 38; radius: 1
                                visible: index < steps.items.length - 1
                                gradient: Gradient { GradientStop { position: 0; color: Qt.alpha(view.accent, 0.5) }
                                                     GradientStop { position: 1; color: Qt.alpha(view.accent, 0.08) } } }
                    Rectangle {
                        width: 36; height: 36; radius: 18
                        color: Qt.alpha(view.accent, 0.16); border.color: Qt.alpha(view.accent, 0.5)
                        Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: String(index + 1); color: view.accent
                               font.pixelSize: view.font(15); font.weight: Font.Bold; font.family: view.display }
                    }
                    Column {
                        id: stepCol
                        x: 56; width: parent.width - 56; spacing: 8
                        Text { textFormat:Text.PlainText; width: parent.width; text: typeof modelData === "string" ? modelData : (modelData.title || "")
                               color: view.ink; font.pixelSize: view.font(17); font.weight: Font.DemiBold; font.family: view.display
                               wrapMode: Text.WordWrap; topPadding: 7 }
                        Text { width: parent.width; visible: text !== ""; text: typeof modelData === "string" ? "" : (modelData.text || "")
                               color: view.col("soft", "#c3cbdd"); font.pixelSize: view.font(15); font.family: view.display; wrapMode: Text.WordWrap
                               lineHeight: 1.35; textFormat: Text.MarkdownText }
                        Rectangle {
                            visible: !!(modelData.command)
                            width: parent.width; height: visible ? cmdText.implicitHeight + 20 : 0; radius: 10
                            color: view.col("surface2", "#0b0d14"); border.color: view.surface(0.07)
                            Text { textFormat:Text.PlainText; id: cmdText; x: 14; y: 10; width: parent.width - 28; text: "$ " + (modelData.command || "")
                                   color: "#a5f3fc"; font.family: view.mono; font.pixelSize: view.font(13); wrapMode: Text.WrapAnywhere }
                        }
                        RoundedImage { visible: !!modelData.image; width: Math.min(parent.width, 420); source: modelData.image || "" }
                    }
                }
            }
        }
    }
    // A checklist (packing list, ingredients, to-dos); items can start checked.
    Component {
        id: checklistBlock
        Column {
            id: chk
            spacing: 6
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            Text { textFormat:Text.PlainText; visible: !!chk.b.title; text: chk.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium; bottomPadding: 8 }
            Repeater {
                model: chk.items
                Rectangle {
                    required property var modelData
                    readonly property bool done: typeof modelData === "object" && !!modelData.done
                    readonly property string label: typeof modelData === "string" ? modelData : (modelData.text || "")
                    readonly property string note: typeof modelData === "object" ? (modelData.note || "") : ""
                    width: chk.width; height: 46; radius: 12
                    color: view.surface(0.03); border.color: view.surface(0.05)
                    Rectangle {
                        x: 14; anchors.verticalCenter: parent.verticalCenter
                        width: 22; height: 22; radius: 7
                        color: parent.done ? view.accent : "transparent"
                        border.color: parent.done ? view.accent : view.surface(0.3); border.width: 1.5
                        Text { textFormat:Text.PlainText; anchors.centerIn: parent; visible: parent.parent.done; text: "✓"; color: "#0b1020"; font.pixelSize: view.font(14); font.weight: Font.Bold }
                    }
                    Text { textFormat:Text.PlainText; x: 50; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 60 - noteT.implicitWidth
                           text: parent.label; color: parent.done ? view.col("dim", "#6b7590") : view.ink; font.strikeout: parent.done
                           font.pixelSize: view.font(16); font.family: view.display; elide: Text.ElideRight }
                    Text { textFormat:Text.PlainText; id: noteT; anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
                           text: parent.note; color: view.dim; font.pixelSize: view.font(13); font.family: view.mono }
                }
            }
        }
    }
    // Headlines, articles, search results, emails: thumbnail + title + meta + tags.
    Component {
        id: listBlock
        Column {
            id: lst
            spacing: 10
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            Text { textFormat:Text.PlainText; visible: !!lst.b.title; text: lst.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium; bottomPadding: 4 }
            Repeater {
                model: lst.items
                Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    width: lst.width
                    height: Math.max(84, rowCol.implicitHeight + 28)
                    radius: 16
                    color: rowMouse.containsMouse ? view.surface(0.065) : view.surface(0.035)
                    border.color: view.surface(0.06)
                    RoundedImage {
                        id: thumb
                        visible: !!row.modelData.image
                        x: 14; anchors.verticalCenter: parent.verticalCenter
                        width: visible ? 104 : 0; height: 64; implicitHeight: 64; radius: 10
                        source: row.modelData.image || ""
                    }
                    Rectangle {                                // index badge when there's no thumbnail
                        visible: !row.modelData.image
                        x: 16; anchors.verticalCenter: parent.verticalCenter
                        width: 32; height: 32; radius: 16; color: view.surface(0.07)
                        Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: String(row.index + 1); color: view.dim; font.pixelSize: view.font(13); font.weight: Font.Bold }
                    }
                    Column {
                        id: rowCol
                        x: row.modelData.image ? 134 : 62
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - x - 18
                        spacing: 5
                        Row {
                            spacing: 6
                            Repeater {
                                model: row.modelData.tags || []
                                Rectangle {
                                    readonly property bool hot: /urgent|important|reply|action|breaking/i.test(modelData)
                                    height: 20; radius: 10; width: tagT.implicitWidth + 14
                                    color: hot ? "#7f1d1d" : view.surface(0.07)
                                    Text { textFormat:Text.PlainText; id: tagT; anchors.centerIn: parent; text: String(modelData).toUpperCase()
                                           color: parent.hot ? "#fecaca" : view.dim; font.pixelSize: view.font(10); font.letterSpacing: 1.2; font.family: view.mono }
                                }
                            }
                        }
                        Text { textFormat:Text.PlainText; width: parent.width; text: row.modelData.title || ""; color: view.ink; font.pixelSize: view.font(16)
                               font.weight: Font.DemiBold; font.family: view.display; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                        Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: row.modelData.text || ""; color: view.col("soft", "#b8c1d6")
                               font.pixelSize: view.font(14); font.family: view.display; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                        Text { textFormat:Text.PlainText; visible: text !== ""; text: row.modelData.meta || ""; color: view.col("dim", "#6b7590"); font.pixelSize: view.font(12); font.family: view.mono }
                    }
                    MouseArea { id: rowMouse; anchors.fill: parent; hoverEnabled: true
                                cursorShape: row.modelData.url ? Qt.PointingHandCursor : Qt.ArrowCursor
                                onClicked: if (row.modelData.url) Qt.openUrlExternally(row.modelData.url) }
                }
            }
        }
    }
    // Agenda, itinerary, history: time on the left, a glowing rail, events on the right.
    Component {
        id: timelineBlock
        Column {
            id: tl
            spacing: 0
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            Text { textFormat:Text.PlainText; visible: !!tl.b.title; text: tl.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium; bottomPadding: 14 }
            Repeater {
                model: tl.items
                Item {
                    required property var modelData
                    required property int index
                    readonly property bool now: !!modelData.now
                    width: tl.width
                    height: evCol.implicitHeight + 24
                    Text { textFormat:Text.PlainText; width: 86; horizontalAlignment: Text.AlignRight; y: 2; text: modelData.time || ""
                           color: parent.now ? view.accent : view.dim; font.family: view.mono; font.pixelSize: view.font(13)
                           font.weight: parent.now ? Font.Bold : Font.Normal }
                    Rectangle { x: 104; y: 18; width: 2; height: parent.height - 12; radius: 1; color: view.surface(0.08)
                                visible: index < tl.items.length - 1 }
                    Rectangle {
                        x: 98; y: 4; width: 14; height: 14; radius: 7
                        color: parent.now ? view.accent : view.col("surface2", "#0b0d14")
                        border.color: parent.now ? view.accent : Qt.alpha(view.accent, 0.6); border.width: 2
                        SequentialAnimation on scale { running: parent.now && !view.reducedMotion && !view.embedded; loops: Animation.Infinite
                            NumberAnimation { to: 1.35; duration: view.motion(900) } NumberAnimation { to: 1; duration: view.motion(900) } }
                    }
                    Column {
                        id: evCol
                        x: 128; width: parent.width - 128; spacing: 4
                        Text { textFormat:Text.PlainText; width: parent.width; text: modelData.title || ""; color: view.ink; font.pixelSize: view.font(16)
                               font.weight: Font.DemiBold; font.family: view.display; wrapMode: Text.WordWrap }
                        Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: modelData.text || ""; color: view.col("soft", "#b8c1d6")
                               font.pixelSize: view.font(14); font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.3 }
                    }
                }
            }
        }
    }
    // Code or terminal commands, with a copy button.
    Component {
        id: codeBlock
        Rectangle {
            id: code
            readonly property var b: parent ? parent.block : ({})
            width: parent ? parent.width : 0
            height: codeText.implicitHeight + 58
            radius: 16
            color: view.col("view", "#0a0c12")
            border.color: view.surface(0.08)
            Row {
                x: 16; y: 12; spacing: 6
                Repeater { model: ["#ff5f57", "#febc2e", "#28c840"]; Rectangle { width: 10; height: 10; radius: 5; color: modelData; opacity: 0.8 } }
            }
            Text { textFormat:Text.PlainText; x: 76; y: 9; text: (code.b.lang || "").toUpperCase(); color: view.col("dim", "#5b6478"); font.family: view.mono; font.pixelSize: view.font(11); font.letterSpacing: 1.5 }
            Rectangle {
                id: copyBtn
                property bool copied: false
                anchors { right: parent.right; top: parent.top; margins: 8 }
                height: 24; width: copyT.implicitWidth + 16; radius: 7
                color: copyMouse.containsMouse ? view.surface(0.12) : view.surface(0.06)
                Text { textFormat:Text.PlainText; id: copyT; anchors.centerIn: parent; text: copyBtn.copied ? "Copied" : "Copy"; color: view.dim; font.pixelSize: view.font(11); font.family: view.mono }
                TextEdit { id: clip; visible: false; text: code.b.code || "" }
                MouseArea { id: copyMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                            onClicked: { clip.selectAll(); clip.copy(); copyBtn.copied = true; resetCopied.restart() } }
                Timer { id: resetCopied; interval: 1500; onTriggered: copyBtn.copied = false }
            }
            Text { textFormat:Text.PlainText;
                id: codeText
                x: 18; y: 42; width: parent.width - 36
                text: code.b.code || ""
                color: view.col("ink", "#d7e0f5"); font.family: view.mono; font.pixelSize: view.font(14); wrapMode: Text.WrapAnywhere; lineHeight: 1.35
            }
        }
    }
    // A quote or a definition, set large.
    Component {
        id: quoteBlock
        Item {
            readonly property var b: parent ? parent.block : ({})
            width: parent ? parent.width : 0
            height: qCol.implicitHeight + 16
            Text { textFormat:Text.PlainText; x: -4; y: -28; text: "“"; color: Qt.alpha(view.accent, 0.35); font.pixelSize: view.font(110); font.family: "serif" }
            Column {
                id: qCol
                x: 56; width: parent.width - 56; spacing: 10
                Text { textFormat:Text.PlainText; width: parent.width; text: parent.parent.b.text || ""; color: view.ink; font.family: view.display
                       font.pixelSize: view.font(24); font.weight: Font.Light; font.italic: true; wrapMode: Text.WordWrap; lineHeight: 1.3 }
                Text { textFormat:Text.PlainText; visible: !!parent.parent.b.by; text: "— " + (parent.parent.b.by || ""); color: view.dim
                       font.family: view.display; font.pixelSize: view.font(14) }
            }
        }
    }
    // Spec sheet / profile facts: label-value pairs in two columns.
    Component {
        id: keyvalueBlock
        Column {
            id: kv
            spacing: 0
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            Text { textFormat:Text.PlainText; visible: !!kv.b.title; text: kv.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium; bottomPadding: 10 }
            Repeater {
                model: kv.items
                Rectangle {
                    required property var modelData
                    required property int index
                    width: kv.width; height: Math.max(42, valT.implicitHeight + 20)
                    color: index % 2 ? "transparent" : view.surface(0.025)
                    radius: 8
                    Text { textFormat:Text.PlainText; x: 14; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.34
                           text: modelData.label || modelData[0] || ""; color: view.dim; font.pixelSize: view.font(14); font.family: view.display; elide: Text.ElideRight }
                    Text { textFormat:Text.PlainText; id: valT; x: parent.width * 0.36; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.62
                           text: String(modelData.value !== undefined ? modelData.value : (modelData[1] || "")); color: view.ink
                           font.pixelSize: view.font(15); font.weight: Font.Medium; font.family: view.display; wrapMode: Text.WordWrap }
                }
            }
        }
    }
    // Hero: a wide image with a gradient and a caption set over it.
    Component {
        id: heroBlock
        Item {
            readonly property var b: parent ? parent.block : ({})
            width: parent ? parent.width : 0
            height: width * 0.42
            RoundedImage { anchors.fill: parent; implicitHeight: height; source: parent.b.src || parent.b.image || ""; radius: 20 }
            Rectangle {
                anchors.fill: parent; radius: 20
                gradient: Gradient {
                    GradientStop { position: 0.45; color: "transparent" }
                    GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.03, 0.06, 0.85) }
                }
            }
            Column {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 24 }
                spacing: 4
                Text { textFormat:Text.PlainText; width: parent.width; visible: !!parent.parent.b.title; text: parent.parent.b.title || ""; color: "white"
                       font.family: view.display; font.pixelSize: view.font(26); font.weight: Font.DemiBold; wrapMode: Text.WordWrap
                       style: Text.Raised; styleColor: "#80000000" }
                Text { textFormat:Text.PlainText; width: parent.width; visible: !!parent.parent.b.caption; text: parent.parent.b.caption || ""; color: view.col("ink", "#dfe5f3")
                       font.family: view.display; font.pixelSize: view.font(14); wrapMode: Text.WordWrap }
            }
        }
    }
    // Progress bars: goals, budgets, downloads, habit streaks.
    Component {
        id: progressBlock
        Column {
            id: prog
            spacing: 16
            readonly property var b: parent ? parent.block : ({})
            Text { textFormat:Text.PlainText; visible: !!prog.b.title; text: prog.b.title || ""; color: view.ink; font.pixelSize: view.font(19)
                   font.family: view.display; font.weight: Font.Medium }
            Repeater {
                model: prog.b.items || []
                Column {
                    required property var modelData
                    required property int index
                    readonly property real frac: Math.max(0, Math.min(1, Number(modelData.value || 0) / Math.max(1e-9, Number(modelData.max || 100))))
                    width: prog.width; spacing: 7
                    Item {
                        width: parent.width; height: 20
                        Text { textFormat:Text.PlainText; text: modelData.label || ""; color: view.ink; font.pixelSize: view.font(15); font.family: view.display }
                        Text { textFormat:Text.PlainText; anchors.right: parent.right; color: view.dim; font.pixelSize: view.font(13); font.family: view.mono
                               text: (modelData.text || (modelData.value + (modelData.unit || "") + " / " + (modelData.max || 100) + (modelData.unit || ""))) }
                    }
                    Rectangle {
                        width: parent.width; height: 10; radius: 5; color: view.surface(0.07)
                        Rectangle {
                            height: parent.height; radius: 5
                            width: parent.width * parent.parent.frac * grow
                            property real grow: 0
                            NumberAnimation on grow { from: 0; to: 1; duration: view.motion(1100); easing.type: Easing.OutCubic }
                            gradient: Gradient { orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: parent.parent.parent.frac >= 1 ? view.col("pos", "#34d399") : view.accent }
                                GradientStop { position: 1; color: parent.parent.parent.frac >= 1 ? "#6ee7b7" : view.accent2 } }
                        }
                    }
                }
            }
        }
    }
    // A live countdown ring (cooking timers, "in 20 minutes", deadlines).
    Component {
        id: timerBlock
        Rectangle {
            id: tmr
            readonly property var b: parent ? parent.block : ({})
            readonly property real endMs: b.until ? new Date(b.until).getTime() : (b.seconds ? startMs + Number(b.seconds) * 1000 : 0)
            readonly property real totalMs: b.seconds ? Number(b.seconds) * 1000 : Math.max(1, endMs - startMs)
            property real startMs: Date.now()
            property real nowMs: Date.now()
            readonly property real leftMs: Math.max(0, endMs - nowMs)
            Timer { interval: 250; running: tmr.leftMs > 0 && view.visible; repeat: true; onTriggered: tmr.nowMs = Date.now() }
            function fmt(ms) {
                var s = Math.ceil(ms / 1000), h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
                return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0")
            }
            width: parent ? parent.width : 0; height: 150; radius: 20
            color: view.surface(0.035); border.color: view.surface(0.07)
            Canvas {
                id: ring
                x: 24; anchors.verticalCenter: parent.verticalCenter; width: 108; height: 108
                property real frac: tmr.leftMs / tmr.totalMs
                onFracChanged: requestPaint()
                onPaint: {
                    var c = getContext("2d"); c.reset(); var r = width / 2 - 6
                    c.lineWidth = 8; c.lineCap = "round"
                    c.strokeStyle = "rgba(255,255,255,0.08)"; c.beginPath(); c.arc(width / 2, height / 2, r, 0, 2 * Math.PI); c.stroke()
                    c.strokeStyle = tmr.leftMs > 0 ? view.accent : view.col("pos", "#34d399")
                    c.beginPath(); c.arc(width / 2, height / 2, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * frac); c.stroke()
                }
                Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: tmr.leftMs > 0 ? "⏱" : "✓"; font.pixelSize: view.font(26)
                       color: tmr.leftMs > 0 ? view.dim : view.col("pos", "#34d399") }
            }
            Column {
                anchors { left: ring.right; leftMargin: 28; verticalCenter: parent.verticalCenter; right: parent.right; rightMargin: 20 }
                spacing: 4
                Text { textFormat:Text.PlainText; text: tmr.leftMs > 0 ? tmr.fmt(tmr.leftMs) : "Done"; color: view.ink; font.family: view.display
                       font.pixelSize: view.font(46); font.weight: Font.DemiBold; font.letterSpacing: -1 }
                Text { textFormat:Text.PlainText; text: tmr.b.label || ""; color: view.dim; font.family: view.display; font.pixelSize: view.font(15); width: parent.width; wrapMode: Text.WordWrap }
            }
        }
    }
    // Video / link card: thumbnail with a play badge, title, source.
    Component {
        id: mediaBlock
        Rectangle {
            id: md
            readonly property var b: parent ? parent.block : ({})
            width: parent ? parent.width : 0; height: 132; radius: 18
            color: mdMouse.containsMouse ? view.surface(0.065) : view.surface(0.035)
            border.color: view.surface(0.07)
            Item {
                id: mdThumb
                x: 14; anchors.verticalCenter: parent.verticalCenter; width: 184; height: 104
                RoundedImage { anchors.fill: parent; implicitHeight: height; source: md.b.image || ""; radius: 12 }
                Rectangle { anchors.centerIn: parent; width: 44; height: 44; radius: 22; color: Qt.rgba(0, 0, 0, 0.55)
                            border.color: view.surface(0.5)
                    Text { textFormat:Text.PlainText; anchors.centerIn: parent; anchors.horizontalCenterOffset: 2; text: "▶"; color: "white"; font.pixelSize: view.font(17) } }
                Rectangle { visible: !!md.b.duration; anchors { right: parent.right; bottom: parent.bottom; margins: 6 }
                            height: 20; radius: 5; width: durT.implicitWidth + 10; color: Qt.rgba(0, 0, 0, 0.7)
                    Text { textFormat:Text.PlainText; id: durT; anchors.centerIn: parent; text: md.b.duration || ""; color: "white"; font.pixelSize: view.font(11); font.family: view.mono } }
            }
            Column {
                anchors { left: mdThumb.right; leftMargin: 18; right: parent.right; rightMargin: 18; verticalCenter: parent.verticalCenter }
                spacing: 6
                Text { textFormat:Text.PlainText; width: parent.width; text: md.b.title || ""; color: view.ink; font.pixelSize: view.font(17); font.weight: Font.DemiBold
                       font.family: view.display; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: md.b.text || ""; color: view.col("soft", "#b8c1d6"); font.pixelSize: view.font(14)
                       font.family: view.display; wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight }
                Text { textFormat:Text.PlainText; text: md.b.meta || ""; color: view.col("dim", "#6b7590"); font.pixelSize: view.font(12); font.family: view.mono }
            }
            MouseArea { id: mdMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: if (md.b.url) Qt.openUrlExternally(md.b.url) }
        }
    }
    // Profile header: portrait, name, role, and a few facts (people, places, companies).
    Component {
        id: profileBlock
        Row {
            id: prof
            readonly property var b: parent ? parent.block : ({})
            spacing: 24
            Item {
                width: 132; height: 132
                Rectangle { anchors.fill: parent; anchors.margins: -3; radius: width / 2
                            gradient: Gradient { GradientStop { position: 0; color: view.accent } GradientStop { position: 1; color: view.accent2 } } }
                RoundedImage { anchors.fill: parent; implicitHeight: height; source: prof.b.image || ""; radius: 66 }
            }
            Column {
                anchors.verticalCenter: parent.verticalCenter
                width: (prof.parent ? prof.parent.width : 600) - 156
                spacing: 6
                Text { textFormat:Text.PlainText; width: parent.width; text: prof.b.name || ""; color: view.ink; font.family: view.display; font.pixelSize: view.font(28)
                       font.weight: Font.DemiBold; wrapMode: Text.WordWrap }
                Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: prof.b.role || ""; color: view.accent; font.family: view.display
                       font.pixelSize: view.font(15); wrapMode: Text.WordWrap }
                Flow {
                    width: parent.width; spacing: 8; topPadding: 6
                    Repeater {
                        model: prof.b.facts || []
                        Rectangle { height: 26; radius: 13; width: fT.implicitWidth + 18; color: view.surface(0.06)
                            Text { textFormat:Text.PlainText; id: fT; anchors.centerIn: parent; text: modelData; color: view.col("soft", "#cfd6e6"); font.pixelSize: view.font(12); font.family: view.display } }
                    }
                }
            }
        }
    }
    Component {
        id: calloutBlock
        Rectangle {
            readonly property var b: parent ? parent.block : ({})
            readonly property color tone: b.tone === "warn" ? "#fbbf24" : b.tone === "good" ? view.col("pos", "#34d399") : view.accent
            width: parent ? parent.width : 0
            height: calloutCol.implicitHeight + 36
            radius: 18
            color: Qt.alpha(tone, 0.08)
            border.color: Qt.alpha(tone, 0.28)
            Rectangle { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; topMargin: 16; bottomMargin: 16; leftMargin: 18 }
                        width: 3; radius: 1.5; color: parent.tone }
            Column {
                id: calloutCol
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 36; rightMargin: 20 }
                spacing: 4
                Text { textFormat:Text.PlainText; visible: !!parent.parent.b.title; text: parent.parent.b.title || ""; color: parent.parent.tone
                       font.family: view.display; font.pixelSize: view.font(15); font.weight: Font.DemiBold }
                Text { width: parent.width; text: parent.parent.b.text || ""; color: view.col("ink", "#dfe5f3"); textFormat: Text.MarkdownText
                       font.family: view.display; font.pixelSize: view.font(16); wrapMode: Text.WordWrap; lineHeight: 1.35 }
            }
        }
    }
    Component {
        id: chartBlock
        Column {
            id: chart
            spacing: 12
            readonly property var b: parent ? parent.block : ({})
            readonly property var labels: b.labels || []
            readonly property var series: b.series || []
            readonly property real maxV: {
                var m = 1e-9
                for (var i = 0; i < series.length; i++) {
                    var vs = series[i].values || []
                    for (var j = 0; j < vs.length; j++) m = Math.max(m, Number(vs[j]) || 0)
                }
                return m
            }
            property real grow: 0
            NumberAnimation on grow { from: 0; to: 1; duration: view.motion(1100); easing.type: Easing.OutCubic }
            onGrowChanged: canvas.requestPaint()
            Text { textFormat:Text.PlainText; visible: text !== ""; text: chart.b.title || ""; color: view.ink; font.pixelSize: view.font(16); font.weight: Font.DemiBold; font.family: view.display }
            Canvas {
                id: canvas
                width: parent.width; height: 240
                onPaint: {
                    var ctx = getContext("2d"); ctx.reset()
                    var L = chart.labels, S = chart.series, n = L.length
                    if (!n) return
                    var padB = 34, padT = 20, h = height - padB - padT, w = width
                    ctx.strokeStyle = "rgba(255,255,255,0.06)"; ctx.lineWidth = 1
                    for (var g = 0; g <= 4; g++) { var gy = padT + h * g / 4; ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke() }
                    var cols = [view.accent, view.accent2, "#2dd4bf", "#f472b6"]
                    ctx.font = view.font(12)+"px '"+view.display+"'"; ctx.textAlign = "center"
                    if ((chart.b.kind || "bar") === "bar") {
                        var groupW = w / n, bw = Math.min(48, groupW * 0.7 / Math.max(1, S.length))
                        for (var i = 0; i < n; i++) {
                            for (var sI = 0; sI < S.length; sI++) {
                                var v = Number((S[sI].values || [])[i]) || 0
                                var bh = h * v / chart.maxV * chart.grow
                                var x = i * groupW + groupW / 2 - (S.length * bw) / 2 + sI * bw
                                if (bh < 0.5) continue
                                var grad = ctx.createLinearGradient(0, padT + h - bh, 0, padT + h)
                                grad.addColorStop(0, cols[sI % cols.length]); grad.addColorStop(1, view.surface(0.03))
                                ctx.fillStyle = grad
                                ctx.beginPath(); ctx.roundedRect(x + 3, padT + h - bh, bw - 6, bh, 6, 6); ctx.fill()
                                if (chart.grow > 0.95) { ctx.fillStyle = view.col("ink", "#dfe5f3"); ctx.fillText((chart.b.unit || "") + v, x + bw / 2, padT + h - bh - 7) }
                            }
                            ctx.fillStyle = "#96a0b8"; ctx.fillText(String(L[i]).slice(0, 16), i * groupW + groupW / 2, height - 10)
                        }
                    } else {
                        var inset = 18
                        var xAt = function(j) { return n > 1 ? inset + (w - 2 * inset) * j / (n - 1) : w / 2 }
                        for (var s2 = 0; s2 < S.length; s2++) {
                            var vals = S[s2].values || []
                            var col = cols[s2 % cols.length]
                            var upto = Math.max(1, Math.round(vals.length * chart.grow))
                            var yAt = function(j) { return padT + h - h * (Number(vals[j]) || 0) / chart.maxV }
                            // soft area under the line
                            var area = ctx.createLinearGradient(0, padT, 0, padT + h)
                            area.addColorStop(0, Qt.alpha(col, 0.28)); area.addColorStop(1, Qt.alpha(col, 0.0))
                            ctx.fillStyle = area
                            ctx.beginPath(); ctx.moveTo(xAt(0), padT + h)
                            for (var j = 0; j < upto; j++) ctx.lineTo(xAt(j), yAt(j))
                            ctx.lineTo(xAt(upto - 1), padT + h); ctx.closePath(); ctx.fill()
                            ctx.strokeStyle = col; ctx.lineWidth = 2.5; ctx.lineJoin = "round"
                            ctx.beginPath()
                            for (var j2 = 0; j2 < upto; j2++) { if (j2 === 0) ctx.moveTo(xAt(j2), yAt(j2)); else ctx.lineTo(xAt(j2), yAt(j2)) }
                            ctx.stroke()
                            if (chart.grow > 0.95) {
                                for (var j3 = 0; j3 < vals.length; j3++) {
                                    ctx.fillStyle = view.col("surface2", "#0b0d14"); ctx.beginPath(); ctx.arc(xAt(j3), yAt(j3), 4.5, 0, 2 * Math.PI); ctx.fill()
                                    ctx.strokeStyle = col; ctx.lineWidth = 2; ctx.stroke()
                                    if (S.length === 1) { ctx.fillStyle = view.col("ink", "#dfe5f3"); ctx.fillText(String(vals[j3]) + (chart.b.unit || ""), xAt(j3), yAt(j3) - 11) }
                                }
                            }
                        }
                        ctx.fillStyle = "#96a0b8"
                        for (var k2 = 0; k2 < n; k2++) ctx.fillText(String(L[k2]).slice(0, 10), xAt(k2), height - 10)
                    }
                }
            }
        }
    }
    Component {
        id: tableBlock
        // Tables and comparison matrices: ✓/✗ (or yes/no, true/false) render as icons and
        // an optional `highlight` column (the recommended one) gets a tinted band.
        Item {
            id: tbl
            readonly property var b: parent ? parent.block : ({})
            readonly property var cols: b.columns || []
            readonly property var rows: b.rows || []
            readonly property int hl: b.highlight !== undefined ? Number(b.highlight) : -1
            readonly property real firstW: cols.length > 2 ? width * 0.3 : width / Math.max(1, cols.length)
            readonly property real cw: cols.length > 1 ? (width - firstW) / (cols.length - 1) : width
            function colX(c) { return c === 0 ? 0 : firstW + (c - 1) * cw }
            function colW(c) { return c === 0 ? firstW : cw }
            function mark(v) {
                var s = String(v).trim().toLowerCase()
                if (v === true || s === "✓" || s === "✔" || s === "yes" || s === "true") return "yes"
                if (v === false || s === "✗" || s === "✘" || s === "no" || s === "false" || s === "—" || s === "-") return "no"
                return ""
            }
            width: parent ? parent.width : 0
            height: 40 + rows.length * 46
            Rectangle {                                                    // recommended column
                visible: tbl.hl > 0
                x: tbl.colX(tbl.hl) + 2; width: tbl.colW(tbl.hl) - 4; y: 0; height: parent.height
                radius: 12; color: Qt.alpha(view.accent, 0.10); border.color: Qt.alpha(view.accent, 0.35)
            }
            Rectangle { width: parent.width; height: 38; radius: 10; color: view.surface(0.045) }
            Repeater {
                model: tbl.cols
                Text { textFormat:Text.PlainText; x: tbl.colX(index) + 16; width: tbl.colW(index) - 24; height: 38; verticalAlignment: Text.AlignVCenter
                       horizontalAlignment: index === 0 ? Text.AlignLeft : Text.AlignHCenter
                       text: modelData + (index === tbl.hl ? "  ★" : "")
                       color: index === tbl.hl ? view.accent : view.dim; font.pixelSize: view.font(11); font.letterSpacing: 1.6
                       font.capitalization: Font.AllUppercase; font.family: view.mono; elide: Text.ElideRight }
            }
            Repeater {
                model: tbl.rows
                Item {
                    id: tr
                    required property var modelData
                    required property int index
                    y: 40 + index * 46; width: tbl.width; height: 46
                    Rectangle { anchors.fill: parent; radius: 8; color: tr.index % 2 ? view.surface(0.022) : "transparent" }
                    Repeater {
                        model: tr.modelData
                        Item {
                            x: tbl.colX(index); width: tbl.colW(index); height: 46
                            readonly property string m: tbl.mark(modelData)
                            Text { textFormat:Text.PlainText; visible: parent.m === ""; anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 8
                                   verticalAlignment: Text.AlignVCenter; horizontalAlignment: index === 0 ? Text.AlignLeft : Text.AlignHCenter
                                   text: String(modelData); color: index === 0 ? view.col("soft", "#c3cbdd") : view.ink; font.pixelSize: view.font(15)
                                   font.weight: index === 0 ? Font.Normal : Font.Medium; font.family: view.display; elide: Text.ElideRight }
                            Rectangle { visible: parent.m !== ""; anchors.centerIn: parent; width: 24; height: 24; radius: 12
                                        color: parent.m === "yes" ? Qt.alpha(view.col("pos", "#34d399"), 0.18) : view.surface(0.05)
                                Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: parent.parent.m === "yes" ? "✓" : "✕"
                                       color: parent.parent.m === "yes" ? view.col("pos", "#34d399") : view.col("dim", "#5b6478"); font.pixelSize: view.font(13); font.weight: Font.Bold } }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: optionsBlock
        Column {
            id: opts
            spacing: 16
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            readonly property int cols: items.length >= 4 ? 2 : (items.length === 3 ? 3 : Math.max(1, items.length))
            readonly property real cardW: (width - 16 * (cols - 1)) / cols
            readonly property bool anyImage: { for (var i = 0; i < items.length; i++) if (items[i].image) return true; return false }
            readonly property real rowH: {                          // equal-height cards
                var h = 0
                for (var i = 0; i < cardRepeater.count; i++) { var c = cardRepeater.itemAt(i); if (c) h = Math.max(h, c.contentH) }
                return h
            }
            Text { textFormat:Text.PlainText; visible: text !== ""; text: opts.b.prompt || ""; color: view.ink; font.pixelSize: view.font(19); font.family: view.display; font.weight: Font.Medium }
            Flow {
                width: parent.width
                spacing: 16
                Repeater {
                    id: cardRepeater
                    model: opts.items
                    Rectangle {
                        id: optCard
                        required property var modelData
                        required property int index
                        readonly property bool picked: view.choice === index
                        readonly property var deal: view.offer(modelData)
                        readonly property real contentH: optCol.implicitHeight + 36
                        width: opts.cardW
                        height: Math.max(contentH, opts.rowH)
                        radius: 22
                        color: picked ? Qt.alpha(view.accent, 0.14) : (optMouse.containsMouse ? view.surface(0.065) : view.surface(0.04))
                        border.width: picked ? 2 : 1
                        border.color: picked ? view.accent : (optMouse.containsMouse ? view.surface(0.16) : view.surface(0.08))
                        Behavior on color { ColorAnimation { duration: view.motion(250) } }
                        transform: Translate { y: optCard.picked ? -4 : (optMouse.containsMouse ? -3 : 0)
                                               Behavior on y { NumberAnimation { duration: view.motion(260); easing.type: Easing.OutCubic } } }
                        MouseArea { id: optMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: if(view.interactive)view.chosen(optCard.index) }
                        Column {
                            id: optCol
                            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 18 }
                            spacing: 14
                            Item {
                                visible: opts.anyImage
                                width: parent.width; height: visible ? width * 0.66 : 0
                                RoundedImage { anchors.fill: parent; implicitHeight: height; source: optCard.modelData.image || ""; studio: true; radius: 16 }
                                Rectangle {                                    // number badge over the image
                                    x: 12; y: 12; width: 36; height: 36; radius: 18
                                    color: optCard.picked ? view.accent : Qt.rgba(0.05, 0.06, 0.1, 0.78)
                                    border.color: view.surface(0.18)
                                    Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: optCard.picked ? "✓" : String(optCard.index + 1)
                                           color: optCard.picked ? "#0b1020" : "white"; font.pixelSize: view.font(16); font.weight: Font.Bold; font.family: view.display }
                                }
                                Rectangle {                                    // discount chip
                                    visible: optCard.deal.off > 0
                                    anchors { right: parent.right; top: parent.top; margins: 12 }
                                    height: 26; radius: 13; width: offText.implicitWidth + 18
                                    color: "#16a34a"
                                    Text { textFormat:Text.PlainText; id: offText; anchors.centerIn: parent; text: "−" + optCard.deal.off + "%"
                                           color: "white"; font.pixelSize: view.font(13); font.weight: Font.Bold; font.family: view.display }
                                }
                            }
                            Row {                                              // number badge when there's no image
                                visible: !opts.anyImage
                                Rectangle { width: 36; height: 36; radius: 18; color: optCard.picked ? view.accent : view.surface(0.08)
                                    Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: optCard.picked ? "✓" : String(optCard.index + 1)
                                           color: optCard.picked ? "#0b1020" : view.ink; font.pixelSize: view.font(16); font.weight: Font.Bold } }
                            }
                            Row {                                              // the price: loudest thing on the card
                                visible: !!optCard.deal.now
                                spacing: 10
                                Text { textFormat:Text.PlainText; id: priceNow; text: optCard.deal.now ? optCard.deal.now.text : ""; color: view.ink; font.family: view.display
                                       font.pixelSize: view.font(28); font.weight: Font.Bold; font.letterSpacing: -0.4 }
                                Text { textFormat:Text.PlainText; visible: !!optCard.deal.was; anchors.baseline: priceNow.baseline
                                       text: optCard.deal.was ? optCard.deal.was.text : ""; color: view.col("dim", "#6b7590"); font.strikeout: true
                                       font.family: view.display; font.pixelSize: view.font(15) }
                            }
                            Text { textFormat:Text.PlainText; width: parent.width; text: optCard.modelData.title || ""; color: view.ink; font.pixelSize: view.font(17)
                                   font.weight: Font.DemiBold; font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.15 }
                            Row {                                              // rating: ★★★★☆ 4.6 (1,203)
                                visible: optCard.modelData.rating !== undefined
                                spacing: 6
                                Row {
                                    spacing: 1
                                    Repeater {
                                        model: 5
                                        Text { textFormat:Text.PlainText; text: "★"; font.pixelSize: view.font(14)
                                               color: index < Math.round(Number(optCard.modelData.rating || 0)) ? "#fbbf24" : view.surface(0.15) }
                                    }
                                }
                                Text { textFormat:Text.PlainText; text: Number(optCard.modelData.rating || 0).toFixed(1); color: view.ink; font.pixelSize: view.font(13)
                                       font.weight: Font.DemiBold; font.family: view.display }
                                Text { textFormat:Text.PlainText; visible: !!optCard.modelData.reviews; text: "(" + (optCard.modelData.reviews || "") + ")"
                                       color: view.col("dim", "#6b7590"); font.pixelSize: view.font(12); font.family: view.display }
                            }
                            Text { textFormat:Text.PlainText; width: parent.width; visible: text !== ""; text: optCard.deal.meta; color: view.dim
                                   font.pixelSize: view.font(13); font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.2 }
                            Rectangle { width: parent.width; height: 1; color: view.faint; visible: !!optCard.modelData.detail }
                            Text { width: parent.width; visible: text !== ""; text: optCard.modelData.detail || ""; color: "#bcc5da"
                                   font.pixelSize: view.font(14); font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.3; textFormat: Text.MarkdownText }
                        }
                    }
                }
            }
        }
    }
    Component {
        id: sourcesBlock
        Column {
            id: srcs
            spacing: 10
            readonly property var items: parent ? (parent.block.items || []) : []
            Text { textFormat:Text.PlainText; text: "SOURCES"; color: view.col("dim", "#5b6478"); font.family: view.mono; font.pixelSize: view.font(11); font.letterSpacing: 3 }
            Flow {
                width: parent.width; spacing: 10
                Repeater {
                    model: srcs.items
                    Rectangle {
                        id: chip
                        readonly property string domain: { var m = String(modelData.url || "").match(/^https?:\/\/(?:www\.)?([^\/]+)/); return m ? m[1] : "" }
                        height: 36; radius: 18
                        width: srcRow.implicitWidth + 24
                        color: srcMouse.containsMouse ? view.surface(0.09) : view.surface(0.045)
                        border.color: view.surface(0.08)
                        Row {
                            id: srcRow; anchors.centerIn: parent; spacing: 9
                            Rectangle {                                        // monogram "favicon"
                                width: 20; height: 20; radius: 10; anchors.verticalCenter: parent.verticalCenter
                                color: Qt.hsla((chip.domain.length * 47 % 360) / 360, 0.55, 0.55, 1)
                                Text { textFormat:Text.PlainText; anchors.centerIn: parent; text: chip.domain.charAt(0).toUpperCase()
                                       color: "white"; font.pixelSize: view.font(11); font.weight: Font.Bold }
                            }
                            Text { textFormat:Text.PlainText; anchors.verticalCenter: parent.verticalCenter; text: (modelData.title || chip.domain).slice(0, 40)
                                   color: view.ink; font.pixelSize: view.font(13); font.family: view.display }
                            Text { textFormat:Text.PlainText; anchors.verticalCenter: parent.verticalCenter; text: chip.domain; color: view.col("dim", "#6b7590"); font.pixelSize: view.font(12); font.family: view.mono }
                        }
                        MouseArea { id: srcMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: Qt.openUrlExternally(modelData.url) }
                    }
                }
            }
        }
    }
}
