// Solace's intent: a letter. Warm paper in the centre of a softly dimmed room; you write to
// MARTIN (or name an app, a chapter, a wish); suggestions appear as a short list in serif.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../common"
import "../services"

Scope {
    id: lt
    required property var screen
    required property var shell
    property bool open: false
    function toggle() { open = !open; shell.sound(open ? "open" : "close") }
    IntentModel { id: im; shell: lt.shell; presenting:lt.open }
    Connections { target:im; function onDismissRequested(){lt.open=false} }
    LazyLoader {
        active: lt.open
        PanelWindow {
            id: win
            screen: lt.screen
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-letter"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            property real t: 0
            property int sel: 0
            Connections {target:im;function onCategoryChanged(){win.sel=0} function onRestoreSelection(index){win.sel=index}}
            Component.onCompleted: { tIn.start(); input.text=IntentDraft.text; im.text=input.text; input.forceActiveFocus(); input.cursorPosition=input.text.length }
            NumberAnimation { id: tIn; target: win; property: "t"; from: 0; to: 1; duration: Theme.slow; easing.type: Easing.OutCubic }
            Rectangle { anchors.fill: parent; color: Qt.rgba(0.95, 0.91, 0.86, 0.72); opacity: win.t }
            MouseArea { anchors.fill: parent; onClicked: lt.open = false }
            Item {
                id: paper
                anchors.horizontalCenter: parent.horizontalCenter
                y: Math.max(24, (parent.height - height) / 2) + (1 - win.t) * 20
                opacity: win.t
                width: Math.min(640, parent.width - 48); height: col.implicitHeight + 70
                RectangularShadow { anchors.fill: parent; radius: 26; blur: 60; offset.y: 20; spread: -10; color: Qt.rgba(0.35, 0.22, 0.14, 0.30) }
                Rectangle { anchors.fill: parent; radius: 26; color: "#fffaf3"; border.width: 1; border.color: Qt.rgba(0.23, 0.16, 0.12, 0.08) }
                MouseArea { anchors.fill: parent }
                Column {
                    id: col
                    x: 44; y: 36; width: parent.width - 88
                    spacing: 16
                    Text { text: "Dear " + Brain.name + ","; font.family: Theme.display; font.pixelSize: Theme.font(20); font.italic: true; color: Theme.dim }
                    TextInput {
                        id: input
                    Accessible.name:"Search and ask Martin";Accessible.searchEdit:true
                        width: parent.width
                        font.family: Theme.display; font.pixelSize: Theme.font(26)
                        color: Theme.ink
                        clip: true
                        onTextChanged: { im.text = text; win.sel = 0; lt.shell.sound("type") }
                        Text { visible: !input.text; text: "what do you need?"; font: input.font; color: Theme.faint }
                        Keys.onPressed: e => {
                            if(im.handleCategoryKey(e))return
                        const next=im.navigationIndex(e,win.sel,im.items.length,false);if(next!==null){win.sel=next;return}
                            if (e.key === Qt.Key_Escape) { lt.open = false; e.accepted = true }
                            else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) { const it = im.items[win.sel]; if (im.run(it)) lt.open = false; e.accepted = true }
                        }
                    }
                    IntentCategories {windowNamespace:"martin-letter";id:categories;visible:!!im.q;width:parent.width;intentModel:im}
                    IntentFeedback { width:parent.width; intentModel:im; selectedItem:im.items[win.sel] || null }
                    Rectangle { width: parent.width; height: 1; color: Theme.a(Theme.ink, 0.10) }
                    ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        id: suggestions
                        Component.onCompleted:im.selectionView=suggestions
                        width: col.width
                        height: Math.min(contentHeight, Math.max(80, win.height - 380 - (categories.visible ? categories.implicitHeight + col.spacing : 0)))
                        clip: true
                        spacing: 8
                        model: im.items
                        currentIndex: win.sel
                        onCurrentIndexChanged: positionViewAtIndex(currentIndex, ListView.Contain)
                        delegate: SelectionHover {
                            id: r
                    Accessible.role:Accessible.Button;Accessible.name:modelData.title+". "+im.effect(modelData);Accessible.selectable:true;Accessible.selected:win.sel===index
                    Accessible.onPressAction:{if(im.run(modelData))lt.open=false}
                            width: col.width; height: 40
                            hoverEnabled: true
                            onPointerMoved: win.sel = index
                            onClicked: { if (im.run(modelData)) lt.open = false }
                            Rectangle { anchors.fill: parent; radius: 12; color: win.sel === index ? Theme.a(Theme.accent, 0.12) : "transparent" }
                            IconImage { visible: !!modelData.icon; x: 10; anchors.verticalCenter: parent.verticalCenter; implicitSize: 22; source: modelData.icon || "" }
                            Text {
                                x: modelData.icon ? 44 : 12; anchors.verticalCenter: parent.verticalCenter
                                width: r.width - 60; elide: Text.ElideRight
                                text: modelData.kind === "ask" ? "Ask: " + modelData.title : modelData.title
                                font.family: Theme.display; font.pixelSize: Theme.font(17); font.italic: modelData.kind === "ask"
                                color: win.sel === index ? Theme.ink : Theme.soft
                            }
                        }
                    }
                    Text {
                        visible: !im.q
                        width: parent.width; wrapMode: Text.WordWrap
                        text: "Write a question and I'll answer out loud. Name an app and it opens. Name a goal and it becomes a new chapter."
                        font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.dim
                    }
                }
            }
        }
    }
}
