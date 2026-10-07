pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import ".."

Column {
    id:power
    required property var shell
    required property var host
    spacing:14
    Text { text:"Session";font.family:Theme.display;font.pixelSize:Theme.font(20);color:Theme.ink }
    Flow { width:parent.width;spacing:8
        ActionButton { text:"Lock";onClicked:power.shell.lock() }
        ActionButton { text:"Sleep";onClicked:power.host.confirm="sleep" }
        ActionButton { text:"Log out";onClicked:power.host.confirm="logout" }
        ActionButton { text:"Restart";onClicked:power.host.confirm="reboot" }
        ActionButton { text:"Shut down";onClicked:power.host.confirm="poweroff" }
    }
    Column { width:parent.width;spacing:12;visible:["sleep","logout","reboot","poweroff"].includes(power.host.confirm)
        Text { width:parent.width;text:power.host.confirm==="sleep" ? "Lock and put the computer to sleep?" : "Save your work first. Your open applications will close.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.neu }
        Row { spacing:8
            ActionButton { text:"Cancel";onClicked:power.host.confirm="" }
            ActionButton {
                text:power.host.confirm==="logout" ? "Log out" : power.host.confirm==="reboot" ? "Restart" : power.host.confirm==="poweroff" ? "Shut down" : "Sleep";primary:true
                onClicked: {const action=power.host.confirm;power.host.hide();if(Quickshell.env("MARTIN_OS_TEST")==="1")return;if(action==="sleep")power.shell.sleep();else if(action==="logout")Quickshell.execDetached(["hyprctl","dispatch","exit"]);else Quickshell.execDetached(["systemctl",action])}
            }
        }
    }
}
