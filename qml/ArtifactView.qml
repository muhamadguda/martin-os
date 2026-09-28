// The artifact panel: MARTIN's rich answer, on glass, next to the orb.
// Blocks: text (markdown) · image · gallery · chart · table · options · sources.
import QtQuick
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

    readonly property color ink: "#e8edf8"
    readonly property color dim: "#8f99b3"
    readonly property color faint: Qt.rgba(1, 1, 1, 0.07)

    function scrollBy(dir) {
        flick.contentY = Math.max(0, Math.min(flick.contentHeight - flick.height, flick.contentY + dir * flick.height * 0.8))
    }
    Behavior on opacity { NumberAnimation { duration: 450; easing.type: Easing.OutCubic } }

    MouseArea { anchors.fill: parent; onWheel: w => view.scrollBy(w.angleDelta.y < 0 ? 0.3 : -0.3) }

    // ---- glass card ------------------------------------------------------------
    Rectangle {
        id: card
        anchors.fill: parent
        radius: 26
        color: Qt.rgba(0.055, 0.065, 0.10, 0.78)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.09)
        // soft light across the top edge
        Rectangle {
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1 }
            height: 140; radius: 25
            gradient: Gradient {
                GradientStop { position: 0; color: Qt.rgba(view.accent.r, view.accent.g, view.accent.b, 0.10) }
                GradientStop { position: 1; color: "transparent" }
            }
        }
    }

    // ---- header ---------------------------------------------------------------
    Column {
        id: header
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 40; rightMargin: 40; topMargin: 34 }
        spacing: 8
        Row {
            spacing: 10
            Rectangle { width: 7; height: 7; radius: 3.5; color: view.accent; anchors.verticalCenter: parent.verticalCenter
                SequentialAnimation on opacity { loops: Animation.Infinite; NumberAnimation { to: 0.35; duration: 1200 } NumberAnimation { to: 1; duration: 1200 } } }
            Text { text: view.botName.toUpperCase() + "  ·  " + (view.artifact && view.artifact.created ? view.artifact.created.slice(11) : "")
                   font.family: view.mono; font.pixelSize: 12; font.letterSpacing: 3; color: view.dim }
        }
        Text {
            width: parent.width
            text: view.artifact ? view.artifact.title : ""
            font.family: view.display; font.pixelSize: 32; font.weight: Font.DemiBold
            color: view.ink; wrapMode: Text.WordWrap; lineHeight: 1.08
        }
        Text {
            width: parent.width
            visible: text !== ""
            text: view.artifact ? (view.artifact.subtitle || "") : ""
            font.family: view.display; font.pixelSize: 15; color: view.dim; wrapMode: Text.WordWrap
        }
        Item { width: 1; height: 6 }
        Rectangle { width: parent.width; height: 1; color: view.faint }
    }

    // ---- body -----------------------------------------------------------------
    Flickable {
        id: flick
        anchors { left: parent.left; right: parent.right; top: header.bottom; bottom: parent.bottom
                  leftMargin: 40; rightMargin: 28; topMargin: 22; bottomMargin: 28 }
        contentWidth: width
        contentHeight: body.implicitHeight + 20
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Behavior on contentY { NumberAnimation { duration: 420; easing.type: Easing.OutCubic } }

        Column {
            id: body
            width: flick.width - 12
            spacing: 22
            Repeater {
                model: view.artifact ? view.artifact.blocks : []
                delegate: Loader {
                    id: blockLoader
                    required property var modelData
                    required property int index
                    width: body.width
                    sourceComponent: ({ text: textBlock, image: imageBlock, gallery: galleryBlock, chart: chartBlock,
                                        table: tableBlock, options: optionsBlock, sources: sourcesBlock })[modelData.type] || null
                    // staggered entrance
                    opacity: 0
                    transform: Translate { id: rise; y: 14 }
                    Component.onCompleted: enter.start()
                    SequentialAnimation {
                        id: enter
                        PauseAnimation { duration: 120 + blockLoader.index * 90 }
                        ParallelAnimation {
                            NumberAnimation { target: blockLoader; property: "opacity"; to: 1; duration: 420; easing.type: Easing.OutCubic }
                            NumberAnimation { target: rise; property: "y"; to: 0; duration: 520; easing.type: Easing.OutCubic }
                        }
                    }
                    property var block: modelData
                }
            }
        }
    }
    // hairline scrollbar
    Rectangle {
        visible: flick.contentHeight > flick.height
        x: parent.width - 14; width: 2; radius: 1
        y: flick.y + flick.visibleArea.yPosition * flick.height
        height: Math.max(24, flick.visibleArea.heightRatio * flick.height)
        color: Qt.rgba(1, 1, 1, 0.28)
    }

    // ---- rounded image helper ---------------------------------------------------
    component RoundedImage: Item {
        property alias source: img.source
        property real radius: 14
        property bool cover: true
        implicitHeight: img.status === Image.Ready ? Math.min(width * img.implicitHeight / Math.max(1, img.implicitWidth), 420) : width * 0.56
        Rectangle { anchors.fill: parent; radius: parent.radius; color: Qt.rgba(1, 1, 1, 0.04)
            visible: img.status !== Image.Ready
            Text { anchors.centerIn: parent; text: img.status === Image.Error ? "image unavailable" : "loading…"
                   color: "#5b6478"; font.pixelSize: 12; font.family: "JetBrainsMono Nerd Font" } }
        Image {
            id: img
            anchors.fill: parent
            fillMode: parent.cover ? Image.PreserveAspectCrop : Image.PreserveAspectFit
            asynchronous: true; smooth: true; mipmap: true
            sourceSize.width: 1400
            visible: false
        }
        Rectangle { id: mask; anchors.fill: parent; radius: parent.radius; visible: false; layer.enabled: true }
        MultiEffect {
            anchors.fill: parent
            source: img
            maskEnabled: true
            maskSource: mask
            visible: img.status === Image.Ready
            opacity: visible ? 1 : 0
            Behavior on opacity { NumberAnimation { duration: 400 } }
        }
        Rectangle { anchors.fill: parent; radius: parent.radius; color: "transparent"; border.color: Qt.rgba(1, 1, 1, 0.08) }
    }

    // ---- block components ---------------------------------------------------------
    Component {
        id: textBlock
        Text {
            text: parent ? parent.block.text || "" : ""
            textFormat: Text.MarkdownText
            wrapMode: Text.WordWrap
            font.family: view.display; font.pixelSize: 17
            color: view.ink; linkColor: view.accent
            lineHeight: 1.32
            onLinkActivated: link => Qt.openUrlExternally(link)
        }
    }
    Component {
        id: imageBlock
        Column {
            spacing: 8
            RoundedImage { width: parent.width; source: parent.parent ? parent.parent.block.src : "" }
            Text { width: parent.width; visible: text !== ""; text: parent.parent ? (parent.parent.block.caption || "") : ""
                   color: view.dim; font.pixelSize: 13; font.family: view.display; wrapMode: Text.WordWrap }
        }
    }
    Component {
        id: galleryBlock
        Flow {
            id: flow
            spacing: 12
            readonly property var imgs: parent ? (parent.block.images || []) : []
            readonly property int cols: imgs.length >= 3 ? 3 : Math.max(1, imgs.length)
            Repeater {
                model: flow.imgs
                Column {
                    width: (flow.width - flow.spacing * (flow.cols - 1)) / flow.cols
                    spacing: 6
                    RoundedImage { width: parent.width; height: width * 0.72; source: modelData.src; implicitHeight: height }
                    Text { width: parent.width; text: modelData.caption || ""; visible: text !== ""; color: view.dim
                           font.pixelSize: 12; font.family: view.display; elide: Text.ElideRight }
                }
            }
        }
    }
    Component {
        id: chartBlock
        Column {
            id: chart
            spacing: 10
            readonly property var b: parent ? parent.block : ({})
            readonly property var labels: b.labels || []
            readonly property var series: b.series || []
            // QML list references lack flatMap; plain loops are safe everywhere.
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
            Text { visible: text !== ""; text: chart.b.title || ""; color: view.ink; font.pixelSize: 15; font.weight: Font.DemiBold; font.family: view.display }
            Canvas {
                id: canvas
                width: parent.width; height: 240
                onPaint: {
                    var ctx = getContext("2d"); ctx.reset()
                    var L = chart.labels, S = chart.series, n = L.length
                    if (!n) return
                    var padB = 34, padT = 18, h = height - padB - padT, w = width
                    ctx.strokeStyle = "rgba(255,255,255,0.06)"; ctx.lineWidth = 1
                    for (var g = 0; g <= 4; g++) { var gy = padT + h * g / 4; ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke() }
                    var cols = [view.accent, view.accent2, "#2dd4bf", "#f472b6"]
                    ctx.font = "12px 'Inter Variable'"; ctx.textAlign = "center"
                    if ((chart.b.kind || "bar") === "bar") {
                        var groupW = w / n, bw = Math.min(46, groupW * 0.7 / Math.max(1, S.length))
                        for (var i = 0; i < n; i++) {
                            for (var sI = 0; sI < S.length; sI++) {
                                var v = Number((S[sI].values || [])[i]) || 0
                                var bh = h * v / chart.maxV * chart.grow
                                var x = i * groupW + groupW / 2 - (S.length * bw) / 2 + sI * bw
                                if (bh < 0.5) continue
                                var grad = ctx.createLinearGradient(0, padT + h - bh, 0, padT + h)
                                grad.addColorStop(0, cols[sI % cols.length]); grad.addColorStop(1, Qt.rgba(1,1,1,0.04))
                                ctx.fillStyle = grad
                                ctx.beginPath(); ctx.roundedRect(x + 2, padT + h - bh, bw - 4, bh, 5, 5); ctx.fill()
                                if (chart.grow > 0.95) { ctx.fillStyle = "#cdd6ea"; ctx.fillText((chart.b.unit || "") + v, x + bw / 2, padT + h - bh - 6) }
                            }
                            ctx.fillStyle = "#8f99b3"; ctx.fillText(String(L[i]).slice(0, 14), i * groupW + groupW / 2, height - 10)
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
                        ctx.fillStyle = "#8f99b3"
                        for (var k = 0; k < n; k++) ctx.fillText(String(L[k]).slice(0, 10), n > 1 ? w * k / (n - 1) : w / 2, height - 10)
                    }
                }
            }
            Row {
                spacing: 16; visible: chart.series.length > 1
                Repeater { model: chart.series; Row { spacing: 6
                    Rectangle { width: 10; height: 10; radius: 3; anchors.verticalCenter: parent.verticalCenter
                                color: [view.accent, view.accent2, "#2dd4bf", "#f472b6"][index % 4] }
                    Text { text: modelData.name || ""; color: view.dim; font.pixelSize: 12; font.family: view.display } } }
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
            Rectangle { width: parent.width; height: 36; radius: 10; color: Qt.rgba(1, 1, 1, 0.05)
                Row { anchors.fill: parent; anchors.leftMargin: 14
                    Repeater { model: tbl.cols; Text { width: tbl.cw; height: 36; verticalAlignment: Text.AlignVCenter; text: modelData
                        color: view.dim; font.pixelSize: 12; font.letterSpacing: 1.5; font.capitalization: Font.AllUppercase; font.family: view.mono; elide: Text.ElideRight } } } }
            Repeater {
                model: tbl.b.rows || []
                Rectangle {
                    required property var modelData
                    required property int index
                    width: tbl.width; height: 40; radius: 8
                    color: index % 2 ? Qt.rgba(1, 1, 1, 0.025) : "transparent"
                    Row { anchors.fill: parent; anchors.leftMargin: 14
                        Repeater { model: parent.parent.modelData; Text { width: tbl.cw; height: 40; verticalAlignment: Text.AlignVCenter
                            text: String(modelData); color: view.ink; font.pixelSize: 15; font.family: view.display; elide: Text.ElideRight } } }
                }
            }
        }
    }
    Component {
        id: optionsBlock
        Column {
            id: opts
            spacing: 14
            readonly property var b: parent ? parent.block : ({})
            readonly property var items: b.items || []
            readonly property int cols: items.length >= 4 ? 2 : (items.length === 3 ? 3 : Math.max(1, items.length))
            Text { visible: text !== ""; text: opts.b.prompt || ""; color: view.ink; font.pixelSize: 17; font.family: view.display; font.weight: Font.Medium }
            Flow {
                width: parent.width
                spacing: 14
                Repeater {
                    model: opts.items
                    Rectangle {
                        id: optCard
                        required property var modelData
                        required property int index
                        readonly property bool picked: view.choice === index
                        width: (opts.width - 14 * (opts.cols - 1)) / opts.cols
                        height: optCol.implicitHeight + 32
                        radius: 18
                        color: picked ? Qt.rgba(view.accent.r, view.accent.g, view.accent.b, 0.16) : Qt.rgba(1, 1, 1, 0.04)
                        border.width: picked ? 2 : 1
                        border.color: picked ? view.accent : Qt.rgba(1, 1, 1, 0.09)
                        scale: picked ? 1.02 : (optMouse.containsMouse ? 1.01 : 1)
                        MouseArea { id: optMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: view.chosen(optCard.index) }
                        Behavior on scale { NumberAnimation { duration: 300; easing.type: Easing.OutBack } }
                        Behavior on color { ColorAnimation { duration: 300 } }
                        Column {
                            id: optCol
                            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 16 }
                            spacing: 10
                            RoundedImage { visible: !!optCard.modelData.image; width: parent.width; height: visible ? width * 0.56 : 0
                                           implicitHeight: height; source: optCard.modelData.image || ""; radius: 12 }
                            Row {
                                spacing: 12; width: parent.width
                                Rectangle {
                                    width: 34; height: 34; radius: 17
                                    color: optCard.picked ? view.accent : Qt.rgba(1, 1, 1, 0.08)
                                    Text { anchors.centerIn: parent; text: optCard.picked ? "✓" : String(optCard.index + 1)
                                           color: optCard.picked ? "#0b1020" : view.ink; font.pixelSize: 16; font.weight: Font.Bold; font.family: view.display }
                                }
                                Column {
                                    width: parent.width - 46; spacing: 3
                                    Text { width: parent.width; text: optCard.modelData.title || ""; color: view.ink; font.pixelSize: 17
                                           font.weight: Font.DemiBold; font.family: view.display; wrapMode: Text.WordWrap }
                                    Text { width: parent.width; visible: text !== ""; text: optCard.modelData.subtitle || ""; color: view.dim
                                           font.pixelSize: 13; font.family: view.display; wrapMode: Text.WordWrap }
                                }
                            }
                            Text { width: parent.width; visible: text !== ""; text: optCard.modelData.detail || ""; color: "#b8c2da"
                                   font.pixelSize: 14; font.family: view.display; wrapMode: Text.WordWrap; lineHeight: 1.25; textFormat: Text.MarkdownText }
                        }
                    }
                }
            }
            Text { text: "SAY THE NUMBER OR THE NAME"; color: "#5b6478"; font.family: view.mono; font.pixelSize: 11; font.letterSpacing: 3 }
        }
    }
    Component {
        id: sourcesBlock
        Column {
            id: srcs
            spacing: 8
            readonly property var items: parent ? (parent.block.items || []) : []
            Text { text: "SOURCES"; color: "#5b6478"; font.family: view.mono; font.pixelSize: 11; font.letterSpacing: 3 }
            Flow {
                width: parent.width; spacing: 8
                Repeater {
                    model: srcs.items
                    Rectangle {
                        height: 30; radius: 15
                        width: srcRow.implicitWidth + 22
                        color: srcMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.1) : Qt.rgba(1, 1, 1, 0.05)
                        border.color: Qt.rgba(1, 1, 1, 0.08)
                        Row { id: srcRow; anchors.centerIn: parent; spacing: 7
                            Text { text: { var m = String(modelData.url || "").match(/^https?:\/\/(?:www\.)?([^\/]+)/); return m ? m[1] : "" }
                                   color: view.accent; font.pixelSize: 12; font.family: view.mono }
                            Text { text: (modelData.title || "").slice(0, 42); color: view.dim; font.pixelSize: 12; font.family: view.display } }
                        MouseArea { id: srcMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    onClicked: Qt.openUrlExternally(modelData.url) }
                    }
                }
            }
        }
    }
}
