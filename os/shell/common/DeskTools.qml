pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."

Scope {
    id: tools
    property var screenModel:Quickshell.screens[0]
    required property var shell
    property bool open: false
    property bool locked: false
    property string page: "clipboard"
    property var entries: []
    property string query: ""
    property string message: ""
    property string screenshot: ""
    property string captureMode: "fullscreen"
    property var testGeometry: ({})
    property bool busy: shot.running || delay.running
    readonly property bool sky: Theme.id === "observatory"
    readonly property string root: Quickshell.env("MARTIN_ROOT") || Quickshell.env("HOME") + "/src/martin"
    readonly property var command: ["python3", "-m", "martin.desktop_tools"]
    readonly property var filtered: entries.filter(e => e.text.toLowerCase().indexOf(query.toLowerCase()) >= 0)
    function show(p) { page=p; query=""; message=""; open=true }
    function take(mode) { if (busy) return; captureMode=mode; shell.dismiss(); delay.restart() }
    function remember(e) {
        if (locked || !e.text) return
        entries=[e].concat(entries.filter(old => old.text !== e.text)).slice(0,30)
    }
    function copy(text) { Quickshell.clipboardText=text; message="Copied. Paste it into any app." }
    onLockedChanged: if (locked) { open=false; entries=[]; query=""; message="" }
    Process {
        id: watch
        command: tools.command.concat(["watch"])
        workingDirectory: tools.root
        running: !tools.locked
        stdout: SplitParser { onRead: data => { try { tools.remember(JSON.parse(data)) } catch (e) {} } }
        onExited: (code, status) => { if (!tools.locked) { tools.message="Clipboard watcher is reconnecting."; retry.restart() } }
    }
    Timer { id: retry; interval: 5000; onTriggered: if (!tools.locked) watch.running=true }
    // Let the tools surface disappear before grim reads the desktop.
    Timer { id: delay; interval: 350; onTriggered: if (!tools.locked) { shot.command=tools.command.concat([tools.captureMode]); shot.running=true } }
    Process {
        id: shot
        workingDirectory: tools.root
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const result=JSON.parse(text)
                    if (tools.locked) return
                    if (result.cancelled) { tools.shell.openDeskTools("capture"); tools.message="Capture cancelled."; return }
                    tools.screenshot=result.path || ""
                    tools.shell.openDeskTools("capture")
                    tools.message=result.error || "Saved to Pictures / Screenshots."
                } catch (e) { if (!tools.locked) tools.shell.openDeskTools("capture"); tools.message="Screenshot failed. Try again." }
            }
        }
    }
    LazyLoader {
        active: tools.open && !tools.locked
        PanelWindow {
            screen:tools.screenModel
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-desk-tools"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg,0.95) }
            MouseArea { anchors.fill: parent; onClicked: tools.open=false }
            SurfaceDetail { anchors.fill:panel; radius:panel.radius }
            Rectangle {
                id: panel
                SurfaceDetail { anchors.fill:parent; radius:panel.radius; raised:false }
                anchors.centerIn: parent
                width: Math.min(840,parent.width-48); height: Math.min(690,parent.height-48)
                radius: tools.sky ? 36 : Theme.upper ? 2 : 24
                color: Theme.surface; border.width: 1; border.color: Theme.a(Theme.accent,0.35)
                focus: true
                Component.onCompleted: forceActiveFocus()
                Keys.onEscapePressed: tools.open=false
                MouseArea { anchors.fill: parent }
                Timer {
                    interval: 100; repeat: true; running: Quickshell.env("MARTIN_OS_TEST")==="1"
                    onTriggered: {
                        function center(item) { const p=item.mapToItem(null,item.width/2,item.height/2); return {x:p.x,y:p.y} }
                        const first=history.itemAtIndex(0)
                        tools.testGeometry={first:first ? center(first) : null, clear:center(clearHistory), fullscreen:center(fullscreen), region:center(region)}
                    }
                }
                Column {
                    anchors.fill: parent; anchors.margins: 30; spacing: 16
                    Text { text: tools.sky ? "O B S E R V A T O R Y  ·  F I E L D  N O T E S" : Theme.name.toUpperCase() + " · DESK TOOLS"; font.family: Theme.mono; font.pixelSize: Theme.font(10); color: Theme.accent2 }
                    Row {
                        spacing: 12
                        ActionButton { text: tools.sky ? "Collected signals" : "Clipboard"; primary: tools.page==="clipboard"; onClicked: tools.show("clipboard") }
                        ActionButton { text: tools.sky ? "Capture the sky" : "Screenshot"; primary: tools.page==="capture"; onClicked: tools.show("capture") }
                        ActionButton { text: "Return"; onClicked: tools.open=false }
                    }
                    Text { text: tools.page==="clipboard" ? "Things you copied" : "Keep a picture of your space"; font.family: Theme.display; font.pixelSize: Theme.font(30); color: Theme.ink }
                    Text { width: parent.width; wrapMode: Text.WordWrap; text: tools.page==="clipboard" ? "Click an entry to copy it again. History stays here until you lock or leave; password-manager secrets are skipped." : "Choose the whole screen or select a region. Your picture is saved locally."; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.soft }
                    Rectangle {
                        visible: tools.page==="clipboard"
                        width: parent.width; height: 44; radius: 10; color: Theme.bg
                        border.width: 1; border.color: search.activeFocus ? Theme.accent : Theme.line
                        TextInput { id: search; anchors.fill: parent; anchors.margins: 12; color: Theme.ink; font.family: Theme.ui; font.pixelSize: Theme.font(14); clip: true; text: tools.query; onTextEdited: tools.query=text; Accessible.name: "Search clipboard history" }
                        Text { anchors.fill: parent; anchors.margins: 12; text: "Search copied text…"; visible: !search.text && !search.activeFocus; color: Theme.dim; font.family: Theme.ui; font.pixelSize: Theme.font(14) }
                    }
                    ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        id: history
                        visible: tools.page==="clipboard"
                        width: parent.width; height: Math.max(80,panel.height-355); clip: true; spacing: 10
                        model: tools.filtered
                        delegate: Rectangle {
                            id: entry
                            required property var modelData
                            width: history.width; height: 76; radius: tools.sky ? 18 : 8
                            color: hover.containsMouse ? Theme.surface2 : Theme.bg
                            border.width: 1; border.color: activeFocus ? Theme.accent : Theme.a(Theme.accent,0.22)
                            activeFocusOnTab: true
                            Accessible.role: Accessible.Button; Accessible.name: "Copy " + modelData.text.slice(0,90)
                            Accessible.onPressAction: tools.copy(modelData.text)
                            Keys.onReturnPressed: tools.copy(modelData.text)
                            Text { anchors.fill: parent; anchors.margins: 14; text: entry.modelData.text; color: Theme.ink; font.family: Theme.ui; font.pixelSize: Theme.font(14); wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight; textFormat: Text.PlainText }
                            MouseArea { id: hover; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tools.copy(entry.modelData.text) }
                        }
                        Text { anchors.centerIn: parent; visible: !tools.filtered.length; text: tools.query ? "No matching text." : "Copy some text in an app to collect it here."; color: Theme.dim; font.family: Theme.ui; font.pixelSize: Theme.font(13) }
                    }
                    ActionButton { id:clearHistory; visible: tools.page==="clipboard"; text: "Clear history"; enabled: tools.entries.length>0; onClicked: { tools.entries=[]; tools.message="History cleared." } }
                    Row {
                        visible: tools.page==="capture"; spacing: 12
                        ActionButton { id:fullscreen; text: "Whole screen"; primary: true; enabled: !tools.busy; onClicked: tools.take("fullscreen") }
                        ActionButton { id:region; text: "Select a region"; enabled: !tools.busy; onClicked: tools.take("region") }
                    }
                    Image { visible: tools.page==="capture" && !!tools.screenshot; width: parent.width; height: Math.max(80,panel.height-360); source: tools.screenshot ? "file://"+tools.screenshot : ""; fillMode: Image.PreserveAspectFit }
                    Row {
                        visible: tools.page==="capture" && !!tools.screenshot; spacing: 12
                        ActionButton { text: "Open picture"; onClicked: Quickshell.execDetached(["xdg-open",tools.screenshot]) }
                        ActionButton { text: "Copy file path"; onClicked: tools.copy(tools.screenshot) }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; text: tools.message; color: Theme.accent2; font.family: Theme.ui; font.pixelSize: Theme.font(13); textFormat: Text.PlainText }
                }
            }
        }
    }
}
