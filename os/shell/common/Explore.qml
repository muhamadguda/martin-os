pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import Quickshell.Widgets
import ".."
import "../services"

Scope {
    id: ex
    property var screenModel:Quickshell.screens[0]
    required property var shell
    property bool open: false
    property string page: "home"
    property string confirm: ""
    property var catalogRow:null
    function toggle() { page="home"; confirm=""; open=!open }
    function launch(id) { const app=Apps.all.find(e => e.id===id || e.id===id+".desktop"); if (app) Apps.launch(app) }
    LazyLoader {
        active: ex.open
        PanelWindow {
            screen:ex.screenModel
            id: win
            anchors { top: true; bottom: true; left: true; right: true }
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay; WlrLayershell.namespace: "martin-explore-sheet"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color: "transparent"
            Rectangle { anchors.fill: parent; color: Theme.a(Theme.bg,0.80) }
            MouseArea { anchors.fill: parent; onClicked: ex.open=false }
            SurfaceDetail { anchors.fill:panel; radius:panel.radius }
            Rectangle {
                id: panel
                SurfaceDetail { anchors.fill:parent; radius:panel.radius; raised:false }
                anchors.centerIn: parent
                width: Math.min(760,parent.width-48); height: Math.min(650,parent.height-48)
                radius: Theme.upper ? 2 : 28; color: Theme.surface; border.width: 1; border.color: Theme.a(Theme.line,0.25)
                focus: true
                Component.onCompleted: forceActiveFocus()
                Keys.onEscapePressed: ex.open=false
                MouseArea { anchors.fill: parent }
                Column {
                    anchors.fill: parent; anchors.margins: 28; spacing: 18
                    Row {
                        width: parent.width
                        Text { width: parent.width-100; text: ex.page === "apps" ? "Your apps" : "What would you like to do?"; font.family: Theme.display; font.pixelSize: Theme.font(28); color: Theme.ink }
                        ActionButton { text: "Close"; onClicked: ex.open=false }
                    }
                    Text { width: parent.width; text: Brain.online ? "Martin is here. Your space is " + Theme.name + "." : "Martin is connecting. You can still use your apps and controls."; wrapMode: Text.WordWrap; font.family: Theme.ui; font.pixelSize: Theme.font(14); color: Theme.soft }
                    Column {
                        visible: ex.page === "home"; width: parent.width; spacing: 18
                        Grid {
                            id: actions
                            columns: panel.width < 620 ? 2 : 3; spacing: 12
                            Repeater {
                                model: ["Open an app","Missions","Arrange windows","Sound & brightness","Change realm","Getting started"]
                                ActionButton {
                                    required property string modelData
                                    required property int index
                                    width: (panel.width-56-(actions.columns-1)*12)/actions.columns; height: 68; text: modelData
                                    onClicked: {
                                        if (index===0) ex.page="apps"
                                        else { ex.open=false; if (index===1) ex.shell.openMissions(); else if (index===2) ex.shell.openWindows(); else if (index===3) ex.shell.openNow(); else if (index===4) ex.shell.openPicker(); else ex.shell.openGuide() }
                                    }
                                }
                            }
                        }
                        Text { text: "Quick access"; font.family: Theme.ui; font.pixelSize: Theme.font(13); color: Theme.dim }
                        Flow {
                            width: parent.width; spacing: 10
                            ActionButton { text: "Files"; onClicked: { ex.launch("org.kde.dolphin"); ex.open=false } }
                            ActionButton { text: "Clipboard"; onClicked: ex.shell.openDeskTools("clipboard") }
                            ActionButton { text: "Screenshot"; onClicked: ex.shell.openDeskTools("capture") }
                            ActionButton { text: "Connections"; onClicked:ex.shell.openControls() }
                            ActionButton { text: "Lock screen"; onClicked: { ex.open=false; ex.shell.lock() } }
                            ActionButton { text: "Preview entry"; onClicked: { ex.open=false; ex.shell.previewSplash() } }
                        }
                        Flow {
                            width: parent.width; spacing: 10
                            ActionButton { text: "Sleep"; onClicked: ex.confirm="sleep" }
                            ActionButton { text: "Log out"; onClicked: ex.confirm="logout" }
                            ActionButton { text: "Restart"; onClicked: ex.confirm="reboot" }
                            ActionButton { text: "Shut down"; onClicked: ex.confirm="poweroff" }
                        }
                        Text { visible: ex.confirm!==""; width: parent.width; text: ex.confirm==="catalog" ? "Run " + ex.catalogRow.sub + " / " + ex.catalogRow.title + "?" : ex.confirm==="sleep" ? "Lock and put your computer to sleep?" : "Save your work before continuing. Open apps will close."; wrapMode: Text.WordWrap; font.family: Theme.ui; font.pixelSize: Theme.font(14); color: Theme.neu }
                        Row {
                            visible: ex.confirm!==""; spacing: 10
                            ActionButton { text: "Cancel"; onClicked: ex.confirm="" }
                            ActionButton {
                                text: "Continue"; primary: true
                                onClicked: {
                                    const action=ex.confirm; ex.open=false; ex.confirm=""
                                    if (action==="catalog") ex.shell.executeCatalog(ex.catalogRow.id)
                                    else if (action==="logout") Quickshell.execDetached(["hyprctl","dispatch","exit"])
                                    else if (action==="sleep") ex.shell.sleep()
                                    else Quickshell.execDetached(["systemctl",action])
                                }
                            }
                        }
                    }
                    Column {
                        visible: ex.page === "apps"; width: parent.width; spacing: 14
                        Rectangle {
                            width: parent.width; height: 46; radius: 10; color: Theme.view; border.width: 1; border.color: Theme.a(Theme.line,0.35)
                            TextInput { id: query; anchors.fill: parent; anchors.margins: 12; font.family: Theme.ui; font.pixelSize: Theme.font(16); color: Theme.ink; clip: true }
                            Text { x: 12; anchors.verticalCenter: parent.verticalCenter; visible: !query.text; text: "Search your apps…"; color: Theme.dim; font.family: Theme.ui; font.pixelSize: Theme.font(16) }
                        }
                        ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                            width: parent.width; height: Math.max(120,panel.height-240); clip: true; spacing: 6
                            model: query.text ? Apps.search(query.text) : Apps.all
                            delegate: Rectangle {
                                id: appRow
                                required property var modelData
                                width: ListView.view.width; height: 52; radius: 8; color: appMouse.containsMouse ? Theme.surface2 : "transparent"
                                IconImage { x: 12; anchors.verticalCenter: parent.verticalCenter; implicitSize: 30; source: Quickshell.iconPath(appRow.modelData.icon,"application-x-executable") }
                                Text { x: 56; width: parent.width-70; anchors.verticalCenter: parent.verticalCenter; text: appRow.modelData.name; elide: Text.ElideRight; font.family: Theme.ui; font.pixelSize: Theme.font(15); color: Theme.ink }
                                MouseArea { id: appMouse; anchors.fill: parent; hoverEnabled: true; onClicked: { Apps.launch(parent.modelData); ex.open=false } }
                            }
                        }
                        ActionButton { text: "Back"; onClicked: ex.page="home" }
                    }
                }
            }
        }
    }
}
