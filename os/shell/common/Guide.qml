import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."

Scope {
    id: guide
    property var screenModel:Quickshell.screens[0]
    property bool open: false
    property bool firstRun: false
    FileView {
        id: saved
        path: Theme.home+"/.config/martin/os/welcome.json"
        onLoadFailed: if (Quickshell.env("MARTIN_OS_TEST") !== "1") { guide.firstRun=true; delay.start() }
    }
    Timer { id: delay; interval: 6500; onTriggered: guide.open=true }
    function finish() { saved.setText('{"seen":true}'); open=false; firstRun=false }
    LazyLoader {
        active: guide.open
        PanelWindow {
            screen:guide.screenModel
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay; WlrLayershell.namespace: "martin-guide"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg,0.88) }
            SurfaceDetail { anchors.fill:card;radius:card.radius }
            Rectangle {
                id: card
                SurfaceDetail { anchors.fill:parent;radius:card.radius;raised:false }
                anchors.centerIn: parent
                width: Math.min(650,parent.width-48); height: Math.min(content.implicitHeight+footer.height+84,parent.height-48)
                radius: Theme.upper ? 2 : 24; color: Theme.surface
                border.width: 1; border.color: Theme.a(Theme.line,0.25)
                focus: true
                Component.onCompleted: forceActiveFocus()
                Keys.onEscapePressed: guide.finish()
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id: flick
                    anchors { top: parent.top; left: parent.left; right: parent.right; bottom: footer.top; margins: 30; bottomMargin: 18 }
                    contentHeight: content.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
                    Column {
                        id: content; width: parent.width; spacing: 20
                        Text { text: "Welcome to your space."; color: Theme.ink; font.family: Theme.display; font.pixelSize: Theme.font(30) }
                        Text { width: parent.width; text: "No commands to learn. Start with a click."; color: Theme.soft; font.family: Theme.ui; font.pixelSize: Theme.font(15); wrapMode: Text.WordWrap }
                        Repeater {
                            model: [
                                ["1  Chat or speak to Martin", "Click the orb to type, open an app, or choose a direction. Right-click or double-click the orb to speak. Middle-click stops Martin. The same gestures work in every realm."],
                                ["2  Keep your world connected", "Connections & controls has Wi-Fi, Bluetooth, networks, sound, brightness, and battery. Every realm has the same controls."],
                                ["3  Keep work in a mission", "Missions are workspaces for a goal. Name one, open its apps, and click another mission to switch."],
                                ["4  Return to your work", "Your open apps appear near a screen edge. Click an icon to return, or click the label to see live window previews. Click a preview to focus or restore it. Drag a preview onto a mission to move it. Choose Tiles or Free windows here; free windows have a draggable title bar and corner resize grip."],
                                ["5  Make it yours", "Choose among seven realms. Atlas maps your missions, Tide makes room for focus, and Observatory turns your work into a constellation. Each has matching entry and lock screens."]]
                            Column {
                                width: content.width; spacing: 6
                                Text { text: modelData[0]; font.family: Theme.ui; font.pixelSize: Theme.font(16); font.weight: Font.DemiBold; color: Theme.ink }
                                Text { width: parent.width; text: modelData[1]; wrapMode: Text.WordWrap; font.family: Theme.ui; font.pixelSize: Theme.font(14); color: Theme.soft; lineHeight: 1.2 }
                            }
                        }
                        Text { width: parent.width; text: "Optional shortcuts: Alt + Tab moves through open windows; release Alt to return. Windows key + W shows all windows; + Space asks Martin; + Tab opens missions; + T changes realm; + L locks."; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.ui; font.pixelSize: Theme.font(12) }
                    }
                }
                // more below: a soft fade says so
                Rectangle {
                    anchors { left: flick.left; right: flick.right; bottom: flick.bottom }
                    height: 48; visible: flick.contentY + flick.height < flick.contentHeight - 4
                    gradient: Gradient { GradientStop { position: 0; color: Theme.a(Theme.surface, 0) } GradientStop { position: 1; color: Theme.surface } }
                }
                ActionButton { id: footer; anchors { left: parent.left; bottom: parent.bottom; margins: 30 }
                    text: "Let's begin"; primary: true; onClicked: guide.finish() }
            }
        }
    }
}
