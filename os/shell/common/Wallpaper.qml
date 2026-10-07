// The desktop is a living surface, not a folder of icons. The theme's wallpaper, plus a
// light in MARTIN's colour that rises while he is live and breathes with his voice, and a
// slow parallax drift when you change mission (missions are places).
import QtQuick
import QtQuick.Shapes
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import ".."
import "../services"

PanelWindow {
    id: wp
    required property var modelData
    screen: modelData
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Background
    WlrLayershell.namespace: "martin-wallpaper"
    color: Theme.bg

    readonly property int missionIndex: Hyprland.focusedWorkspace ? Hyprland.focusedWorkspace.id : 1
    property real drift: 0
    readonly property var geometry: ({x:img.x,y:img.y,imageWidth:img.width,imageHeight:img.height,screenWidth:wp.width,screenHeight:wp.height,ready:img.status===Image.Ready,workspace:missionIndex})
    onMissionIndexChanged: driftAnim.restart()
    function offsetForMission(id) { return -14 * (((id - 1) % 5 + 5) % 5) }
    NumberAnimation { id: driftAnim; target: wp; property: "drift"; to: wp.offsetForMission(wp.missionIndex); duration: Theme.motion(900); easing.type: Easing.OutQuint }

    Image {
        id: img
        source: Theme.dir ? "file://" + Theme.dir + "/wallpaper/" + (Theme.t.wallpaper || "") : ""
        width: parent.width + 80; height: parent.height + 20
        x: Math.max(-80,Math.min(0,wp.drift)); y: -10
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        sourceSize.width: 1920
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: Theme.motion(700) } }
    }
    // MARTIN's light, low on the screen where he lives
    readonly property color tint: Brain.state === "thinking" ? Theme.accent2 : Theme.accent
    property real level: Brain.live ? 0.55 + Math.min(0.45, Brain.link.level * 1.8) : 0
    Behavior on level { NumberAnimation { duration: Theme.motion(260); easing.type: Easing.OutCubic } }
    Shape {
        anchors.fill: parent
        opacity: wp.level * (Theme.dark ? 0.55 : 0.38)
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            fillGradient: RadialGradient {
                centerX: wp.width / 2; centerY: wp.height * 1.02
                centerRadius: wp.width * 0.55
                focalX: centerX; focalY: centerY
                GradientStop { position: 0.0; color: Theme.a(wp.tint, 0.55) }
                GradientStop { position: 0.45; color: Theme.a(wp.tint, 0.16) }
                GradientStop { position: 1.0; color: Theme.a(wp.tint, 0.0) }
            }
            PathRectangle { x: 0; y: 0; width: wp.width; height: wp.height }
        }
    }
}
