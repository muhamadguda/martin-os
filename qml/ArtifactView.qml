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

    readonly property color ink: "#eef2fb"
    readonly property color dim: "#96a0b8"
    readonly property color faint: Qt.rgba(1, 1, 1, 0.07)
    readonly property int pad: 44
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
        blurEnabled: true; blur: 1.0; blurMax: 64
        opacity: 0.35
    }
    Shape {                                       // travelling light on the edge
        id: edge
        anchors.fill: card
        anchors.margins: -1.5
        preferredRendererType: Shape.CurveRenderer
        property real spin: 0
        NumberAnimation on spin { from: 0; to: 360; duration: 9000; loops: Animation.Infinite }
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
        radius: 28
        gradient: Gradient {
            GradientStop { position: 0; color: Qt.rgba(0.075, 0.085, 0.13, 0.97) }
            GradientStop { position: 1; color: Qt.rgba(0.045, 0.05, 0.08, 0.97) }
        }
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.06)
        clip: true
        // accent light pooled in the top-right corner
        Rectangle {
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
            NumberAnimation on x { id: sweepAnim; running: false; from: -sweep.width * 2; to: card.width + sweep.width; duration: 1400; easing.type: Easing.InOutQuad }
        }
    }
    onArtifactChanged: if (artifact) sweepAnim.restart()
    MouseArea { anchors.fill: parent; onWheel: w => view.scrollBy(w.angleDelta.y < 0 ? 0.3 : -0.3) }

    // ---- header ---------------------------------------------------------------------
    Column {
        id: header
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: view.pad; rightMargin: view.pad; topMargin: view.pad - 6 }
        spacing: 10
        Row {
            spacing: 8
            Rectangle {
                width: 8; height: 8; radius: 4; color: view.accent; anchors.verticalCenter: parent.verticalCenter
                SequentialAnimation on opacity { loops: Animation.Infinite; NumberAnimation { to: 0.3; duration: 1100 } NumberAnimation { to: 1; duration: 1100 } }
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
                    color: index === 0 ? Qt.alpha(view.accent, 0.16) : Qt.rgba(1, 1, 1, 0.05)
                    border.color: index === 0 ? Qt.alpha(view.accent, 0.4) : Qt.rgba(1, 1, 1, 0.07)
                    Text { id: chipText; anchors.centerIn: parent; text: modelData; font.family: view.mono; font.pixelSize: 11
                           font.letterSpacing: 1.8; color: index === 0 ? view.accent : view.dim }
                }
            }
        }
        Text {
            width: parent.width
            text: view.artifact ? view.artifact.title : ""
            font.family: view.display; font.pixelSize: 38; font.weight: Font.DemiBold; font.letterSpacing: -0.6
            color: view.ink; wrapMode: Text.WordWrap; lineHeight: 1.04
        }
        Rectangle {
            width: 56; height: 3; radius: 1.5
            gradient: Gradient { orientation: Gradient.Horizontal
                GradientStop { position: 0; color: view.accent } GradientStop { position: 1; color: view.accent2 } }
        }
        Text {
            width: parent.width
            visible: text !== ""
            text: view.artifact ? (view.artifact.subtitle || "") : ""
            font.family: view.display; font.pixelSize: 16; color: view.dim; wrapMode: Text.WordWrap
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
        Behavior on contentY { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }

        Column {
            id: body
            width: flick.width - 14
            spacing: 26
            Repeater {
                model: view.artifact ? view.artifact.blocks : []
                delegate: Loader {
                    id: blockLoader
                    required property var modelData
                    required property int index
                    property var block: modelData
                    property bool lead: index === 0 && modelData.type === "text"
                    width: body.width
                    sourceComponent: ({ text: textBlock, image: imageBlock, gallery: galleryBlock, chart: chartBlock,
                                        table: tableBlock, options: optionsBlock, sources: sourcesBlock,
                                        stats: statsBlock, callout: calloutBlock })[modelData.type] || null
                    opacity: 0
                    transform: Translate { id: rise; y: 18 }
                    Component.onCompleted: enter.start()
                    SequentialAnimation {
                        id: enter
                        PauseAnimation { duration: 160 + blockLoader.index * 110 }
                        ParallelAnimation {
                            NumberAnimation { target: blockLoader; property: "opacity"; to: 1; duration: 480; easing.type: Easing.OutCubic }
                            NumberAnimation { target: rise; property: "y"; to: 0; duration: 620; easing.type: Easing.OutCubic }
                        }
                    }
                }
            }
        }
    }
    Rectangle {                                   // hairline scrollbar
        visible: flick.contentHeight > flick.height + 2
        x: parent.width - 16; width: 2; radius: 1
        y: flick.y + flick.visibleArea.yPosition * flick.height
        height: Math.max(24, flick.visibleArea.heightRatio * flick.height)
        color: Qt.rgba(1, 1, 1, 0.28)
    }

    // ---- footer: what you can say ------------------------------------------------------
    Row {
        id: footer
        anchors { left: parent.left; bottom: parent.bottom; leftMargin: view.pad; bottomMargin: 26 }
        height: 26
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
                color: Qt.rgba(1, 1, 1, 0.06); border.color: Qt.rgba(1, 1, 1, 0.12)
                Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 2; radius: 1; color: Qt.rgba(0, 0, 0, 0.35) }
                Text { id: k; anchors.centerIn: parent; text: parent.parent.key; color: view.ink; font.family: view.mono; font.pixelSize: 11 }
            }
            Text { anchors.verticalCenter: parent.verticalCenter; text: parent.label; color: "#6b7590"; font.family: view.display; font.pixelSize: 13 }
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
                GradientStop { position: 0; color: ri.studio ? "#ffffff" : Qt.rgba(1, 1, 1, 0.04) }
                GradientStop { position: 1; color: ri.studio ? "#f1f2f5" : Qt.rgba(1, 1, 1, 0.04) }
            }
            Text { anchors.centerIn: parent; visible: img.status !== Image.Ready
                   text: img.status === Image.Error ? "image unavailable" : "loading…"
                   color: "#6b7590"; font.pixelSize: 12; font.family: view.mono }
        }
        Image {
            id: img
            anchors.fill: parent
            anchors.margins: parent.studio ? parent.width * 0.04 : 0
            fillMode: parent.cover && !parent.studio ? Image.PreserveAspectCrop : Image.PreserveAspectFit
            asynchronous: true; smooth: true; mipmap: true
            sourceSize.width: 1400
            visible: parent.studio && status === Image.Ready
        }
        Rectangle { id: mask; anchors.fill: parent; radius: parent.radius; visible: false; layer.enabled: true }
        MultiEffect {
            anchors.fill: parent
            source: img
            maskEnabled: true; maskSource: mask
            visible: !parent.studio && img.status === Image.Ready
        }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.color: Qt.rgba(1, 1, 1, 0.08) }
    }

    // ---- blocks -------------------------------------------------------------------------
    Component {
        id: textBlock
        Text {
            text: parent ? parent.block.text || "" : ""
            textFormat: Text.MarkdownText
            wrapMode: Text.WordWrap
            font.family: view.display
            font.pixelSize: parent && parent.lead ? 20 : 17
            font.weight: parent && parent.lead ? Font.Light : Font.Normal
            color: parent && parent.lead ? "#dfe5f3" : "#cfd6e6"
            linkColor: view.accent
            lineHeight: 1.42
            onLinkActivated: link => Qt.openUrlExternally(link)
        }
    }
    Component {
        id: imageBlock
        Column {
            spacing: 10
            RoundedImage { width: parent.width; source: parent.parent ? parent.parent.block.src : "" }
            Text { width: parent.width; visible: text !== ""; text: parent.parent ? (parent.parent.block.caption || "") : ""
                   color: view.dim; font.pixelSize: 13; font.family: view.display; font.italic: true; wrapMode: Text.WordWrap }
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
                    Text { width: parent.width; text: modelData.caption || ""; visible: text !== ""; color: view.dim
                           font.pixelSize: 12; font.family: view.display; elide: Text.ElideRight }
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
                    color: Qt.rgba(1, 1, 1, 0.04); border.color: Qt.rgba(1, 1, 1, 0.07)
                    Rectangle { anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 18 } width: 3; radius: 1.5
                                color: index % 2 ? view.accent2 : view.accent }
                    Column {
                        anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter; leftMargin: 34; rightMargin: 14 }
                        spacing: 4
                        Text { text: String(modelData.value); color: view.ink; font.family: view.display; font.pixelSize: 32
                               font.weight: Font.DemiBold; font.letterSpacing: -0.5; elide: Text.ElideRight; width: parent.width }
                        Row { spacing: 8
                            Text { text: modelData.label || ""; color: view.dim; font.family: view.display; font.pixelSize: 13 }
                            Text { visible: !!modelData.delta; text: modelData.delta || ""; font.pixelSize: 12; font.family: view.mono
                                   color: String(modelData.delta || "").trim().charAt(0) === "-" ? "#fb7185" : "#34d399" } }
                    }
                }
            }
        }
    }
    Component {
        id: calloutBlock
        Rectangle {
            readonly property var b: parent ? parent.block : ({})
            readonly property color tone: b.tone === "warn" ? "#fbbf24" : b.tone === "good" ? "#34d399" : view.accent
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
                Text { visible: !!parent.parent.b.title; text: parent.parent.b.title || ""; color: parent.parent.tone
                       font.family: view.display; font.pixelSize: 15; font.weight: Font.DemiBold }
                Text { width: parent.width; text: parent.parent.b.text || ""; color: "#dfe5f3"; textFormat: Text.MarkdownText
                       font.family: view.display; font.pixelSize: 16; wrapMode: Text.WordWrap; lineHeight: 1.35 }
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
            NumberAnimation on grow { from: 0; to: 1; duration: 1100; easing.type: Easing.OutCubic }
            onGrowChanged: canvas.requestPaint()
            Text { visible: text !== ""; text: chart.b.title || ""; color: view.ink; font.pixelSize: 16; font.weight: Font.DemiBold; font.family: view.display }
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
                    ctx.font = "12px 'Inter Variable'"; ctx.textAlign = "center"
                    if ((chart.b.kind || "bar") === "bar") {
                        var groupW = w / n, bw = Math.min(48, groupW * 0.7 / Math.max(1, S.length))
                        for (var i = 0; i < n; i++) {
                            for (var sI = 0; sI < S.length; sI++) {
                                var v = Number((S[sI].values || [])[i]) || 0
                                var bh = h * v / chart.maxV * chart.grow
                                var x = i * groupW + groupW / 2 - (S.length * bw) / 2 + sI * bw
                                if (bh < 0.5) continue
                                var grad = ctx.createLinearGradient(0, padT + h - bh, 0, padT + h)
                                grad.addColorStop(0, cols[sI % cols.length]); grad.addColorStop(1, Qt.rgba(1, 1, 1, 0.03))
                                ctx.fillStyle = grad
                                ctx.beginPath(); ctx.roundedRect(x + 3, padT + h - bh, bw - 6, bh, 6, 6); ctx.fill()
                                if (chart.grow > 0.95) { ctx.fillStyle = "#dfe5f3"; ctx.fillText((chart.b.unit || "") + v, x + bw / 2, padT + h - bh - 7) }
                            }
                            ctx.fillStyle = "#96a0b8"; ctx.fillText(String(L[i]).slice(0, 16), i * groupW + groupW / 2, height - 10)
                        }
                    } else {
                        for (var s2 = 0; s2 < S.length; s2++) {
                            var vals = S[s2].values || []
                            ctx.strokeStyle = cols[s2 % cols.length]; ctx.lineWidth = 2.5; ctx.lineJoin = "round"
                            ctx.beginPath()
                            var upto = Math.max(1, Math.round(vals.length * chart.grow))
                            for (var j = 0; j < upto; j++) {
                                var px = n > 1 ? w * j / (n - 1) : w / 2
                                var py = padT + h - h * vals[j] / chart.maxV
                                if (j === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py)
                            }
                            ctx.stroke()
                        }
                        ctx.fillStyle = "#96a0b8"
                        for (var k = 0; k < n; k++) ctx.fillText(String(L[k]).slice(0, 10), n > 1 ? w * k / (n - 1) : w / 2, height - 10)
                    }
                }
            }
        }
    }
    Component {
        id: tableBlock
        Column {
            id: tbl
            readonly property var b: parent ? parent.block : ({})
            readonly property var cols: b.columns || []
            readonly property real cw: width / Math.max(1, cols.length)
            Rectangle { width: parent.width; height: 38; radius: 10; color: Qt.rgba(1, 1, 1, 0.05)
                Row { anchors.fill: parent; anchors.leftMargin: 16
                    Repeater { model: tbl.cols; Text { width: tbl.cw; height: 38; verticalAlignment: Text.AlignVCenter; text: modelData
                        color: view.dim; font.pixelSize: 11; font.letterSpacing: 1.6; font.capitalization: Font.AllUppercase; font.family: view.mono; elide: Text.ElideRight } } } }
            Repeater {
                model: tbl.b.rows || []
                Rectangle {
                    required property var modelData
                    required property int index
                    width: tbl.width; height: 44; radius: 8
                    color: index % 2 ? Qt.rgba(1, 1, 1, 0.025) : "transparent"
                    Row { anchors.fill: parent; anchors.leftMargin: 16
                        Repeater { model: parent.parent.modelData; Text { width: tbl.cw; height: 44; verticalAlignment: Text.AlignVCenter
                            text: String(modelData); color: view.ink; font.pixelSize: 15; font.family: view.display; elide: Text.ElideRight } } }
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
            Text { visible: text !== ""; text: opts.b.prompt || ""; color: view.ink; font.pixelSize: 19; font.family: view.display; font.weight: Font.Medium }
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
                        color: picked ? Qt.alpha(view.accent, 0.14) : (optMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.065) : Qt.rgba(1, 1, 1, 0.04))
                        border.width: picked ? 2 : 1
                        border.color: picked ? view.accent : (optMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : Qt.rgba(1, 1, 1, 0.08))
                        Behavior on color { ColorAnimation { duration: 250 } }
                        transform: Translate { y: optCard.picked ? -4 : (optMouse.containsMouse ? -3 : 0)
                                               Behavior on y { NumberAnimation { duration: 260; easing.type: Easing.OutCubic } } }
                        MouseArea { id: optMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: view.chosen(optCard.index) }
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
                                    border.color: Qt.rgba(1, 1, 1, 0.18)
                                    Text { anchors.centerIn: parent; text: optCard.picked ? "✓" : String(optCard.index + 1)
                                           color: optCard.picked ? "#0b1020" : "white"; font.pixelSize: 16; font.weight: Font.Bold; font.family: view.display }
                                }
                                Rectangle {                                    // discount chip
                                    visible: optCard.deal.off > 0
                                    anchors { right: parent.right; top: parent.top; margins: 12 }
                                    height: 26; radius: 13; width: offText.implicitWidth + 18
                                    color: "#16a34a"
                                    Text { id: offText; anchors.centerIn: parent; text: "−" + optCard.deal.off + "%"
                                           color: "white"; font.pixelSize: 13; font.weight: Font.Bold; font.family: view.display }
                                }
                            }
                            Row {                                              // number badge when there's no image
                                visible: !opts.anyImage
                                Rectangle { width: 36; height: 36; radius: 18; color: optCard.picked ? view.accent : Qt.rgba(1, 1, 1, 0.08)
                                    Text { anchors.centerIn: parent; text: optCard.picked ? "✓" : String(optCard.index + 1)
                                           color: optCard.picked ? "#0b1020" : view.ink; font.pixelSize: 16; font.weight: Font.Bold } }
                            }
                            Row {                                              // the price: loudest thing on the card
                                visible: !!optCard.deal.now
                                spacing: 10
                                Text { id: priceNow; text: optCard.deal.now ? optCard.deal.now.text : ""; color: view.ink; font.family: view.display
                                       font.pixelSize: 28; font.weight: Font.Bold; font.letterSpacing: -0.4 }
                                Text { visible: !!optCard.deal.was; anchors.baseline: priceNow.baseline
                                       text: optCard.deal.was ? optCard.deal.was.text : ""; color: "#6b7590"; font.strikeout: true
                                       font.family: view.display; font.pixelSize: 15 }
                            }
                            Text { width: parent.width; text: optCard.modelData.title || ""; color: view.ink; font.pixelSize: 17
                                   font.weight: Font.DemiBold; font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.15 }
                            Text { width: parent.width; visible: text !== ""; text: optCard.deal.meta; color: view.dim
                                   font.pixelSize: 13; font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.2 }
                            Rectangle { width: parent.width; height: 1; color: view.faint; visible: !!optCard.modelData.detail }
                            Text { width: parent.width; visible: text !== ""; text: optCard.modelData.detail || ""; color: "#bcc5da"
                                   font.pixelSize: 14; font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.3; textFormat: Text.MarkdownText }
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
            Text { text: "SOURCES"; color: "#5b6478"; font.family: view.mono; font.pixelSize: 11; font.letterSpacing: 3 }
            Flow {
                width: parent.width; spacing: 10
                Repeater {
                    model: srcs.items
                    Rectangle {
                        id: chip
                        readonly property string domain: { var m = String(modelData.url || "").match(/^https?:\/\/(?:www\.)?([^\/]+)/); return m ? m[1] : "" }
                        height: 36; radius: 18
                        width: srcRow.implicitWidth + 24
                        color: srcMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.045)
                        border.color: Qt.rgba(1, 1, 1, 0.08)
                        Row {
                            id: srcRow; anchors.centerIn: parent; spacing: 9
                            Rectangle {                                        // monogram "favicon"
                                width: 20; height: 20; radius: 10; anchors.verticalCenter: parent.verticalCenter
                                color: Qt.hsla((chip.domain.length * 47 % 360) / 360, 0.55, 0.55, 1)
                                Text { anchors.centerIn: parent; text: chip.domain.charAt(0).toUpperCase()
                                       color: "white"; font.pixelSize: 11; font.weight: Font.Bold }
                            }
                            Text { anchors.verticalCenter: parent.verticalCenter; text: (modelData.title || chip.domain).slice(0, 40)
                                   color: view.ink; font.pixelSize: 13; font.family: view.display }
                            Text { anchors.verticalCenter: parent.verticalCenter; text: chip.domain; color: "#6b7590"; font.pixelSize: 12; font.family: view.mono }
                        }
                        MouseArea { id: srcMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: Qt.openUrlExternally(modelData.url) }
                    }
                }
            }
        }
    }
}
