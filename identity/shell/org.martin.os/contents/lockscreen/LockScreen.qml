/*
    MARTIN OS lock screen: entry point loaded by kscreenlocker_greet.
    The contract with the greeter (root.notification, clearPassword, viewVisible and the
    `authenticator` context object) follows Plasma's own lock screen (GPL-2.0-or-later).
*/
import QtQuick

Item {
    id: root
    property bool debug: false
    property string notification
    signal clearPassword()
    signal notificationRepeated()

    // Magic property kscreenlocker looks for.
    property bool viewVisible: false

    LayoutMirroring.enabled: Application.layoutDirection === Qt.RightToLeft
    LayoutMirroring.childrenInherit: true

    implicitWidth: 800
    implicitHeight: 600

    MartinLock {
        anchors.fill: parent
    }
}
