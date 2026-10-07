pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../common"
import "../services"

Scope {
    id:portal
    required property var screenModel
    required property var shell
    property bool open:false
    property var testGeometry:({})
    function toggle() { open=!open }
    IntentModel { id:intent; shell:portal.shell; presenting:portal.open }
    Connections { target:intent; function onDismissRequested(){portal.open=false} }
    LazyLoader {
        active:portal.open
        PanelWindow {
            id:window
            screen:portal.screenModel
            anchors { top:true; bottom:true; left:true; right:true }
            exclusionMode:ExclusionMode.Ignore
            WlrLayershell.layer:WlrLayer.Overlay; WlrLayershell.namespace:"martin-realm-intent"
            WlrLayershell.keyboardFocus:WlrKeyboardFocus.Exclusive; color:"transparent"
            readonly property bool atlas:Theme.id==="atlas"
            readonly property bool tide:Theme.id==="tide"
            property int selected:0
            Connections {target:intent;function onCategoryChanged(){window.selected=0} function onRestoreSelection(index){window.selected=index}}
            property real reveal:0
            Component.onCompleted: { intent.selectionView=search;reveal=1;input.text=IntentDraft.text;intent.text=input.text;input.forceActiveFocus();input.cursorPosition=input.text.length }
            Behavior on reveal { NumberAnimation { duration:Theme.slow; easing.type:Easing.OutCubic } }
            Rectangle { anchors.fill:parent; color:Theme.a(Theme.bg,window.atlas ? 0.45 : window.tide ? 0.94 : 0.90); opacity:window.reveal }
            MouseArea { anchors.fill:parent; onClicked:portal.open=false }
            Rectangle { visible:window.atlas; width:Math.min(480,window.width*0.46); height:parent.height; color:Theme.a(Theme.surface,0.98); border.width:1; border.color:Theme.a(Theme.accent,0.20) }
            Text {
                id:heading
                x:window.tide ? (window.width-width)/2 : 48
                y:window.tide ? window.height*0.22 : 42
                text:window.atlas ? "Plot your next move." : window.tide ? "Follow a thought." : "Choose your star."
                font.family:Theme.display; font.pixelSize:Theme.font(window.atlas ? 28 : window.tide ? 46 : 36); color:Theme.ink
                opacity:window.reveal
            }
            Text {
                x:window.tide ? (window.width-width)/2 : heading.x; y:heading.y+heading.height+12
                text:window.atlas ? "A route, a question, a new destination." : window.tide ? "Nothing to navigate. Choose a direction." : "Six directions. One living centre."
                font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.dim
            }
            Rectangle {
                id:question
                width:window.atlas ? Math.min(368,window.width*0.38) : window.tide ? Math.min(740,window.width-100) : Math.min(580,window.width*0.50)
                height:58
                x:window.tide ? (window.width-width)/2 : 48
                y:window.tide ? window.height*0.40 : 142
                color:"transparent"; border.width:window.tide ? 0 : 1; border.color:Theme.a(Theme.accent,0.3)
                radius:window.atlas ? 3 : 12
                TextInput {
                    id:input
                    Accessible.name:"Search and ask Martin";Accessible.searchEdit:true
                    anchors.fill:parent; anchors.margins:14
                    font.family:window.tide ? Theme.display : Theme.ui; font.pixelSize:Theme.font(window.tide ? 28 : 19)
                    color:Theme.ink; clip:true; verticalAlignment:TextInput.AlignVCenter
                    onTextChanged: { intent.text=text;window.selected=0 }
                    Text { visible:!input.text; text:window.atlas ? "Ask, open, or go somewhere…" : window.tide ? "What would you like?" : "Ask Martin or find an app…"; font.family:input.font.family; font.pixelSize:input.font.pixelSize; color:Theme.dim; anchors.verticalCenter:parent.verticalCenter }
                    Keys.onPressed:event=> {
                        if(intent.handleCategoryKey(event))return
                        const next=intent.navigationIndex(event,window.selected,intent.items.length,false);if(next!==null){window.selected=next;return}
                        if(event.key===Qt.Key_Escape) {portal.open=false;event.accepted=true}
                        else if(event.key===Qt.Key_Return || event.key===Qt.Key_Enter) {if(intent.run(intent.items[window.selected]))portal.open=false;event.accepted=true}
                    }
                }
            }
            IntentCategories {windowNamespace:"martin-realm-intent";id:categories;visible:!!intent.q;intentModel:intent;x:question.x;y:question.y+question.height+8;width:question.width}
            IntentFeedback { id:feedback; visible:!!intent.q || (!!intent.message && (window.atlas || window.tide)); x:question.x; y:categories.y+(categories.visible ? categories.implicitHeight+8 : 0); width:question.width; intentModel:intent; selectedItem:intent.items[window.selected] || null }
            ListView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                id:search
                visible:!!intent.q
                x:question.x;y:feedback.y+(feedback.visible ? feedback.height+12 : 20);width:question.width
                height:Math.min(contentHeight,window.height-y-64);clip:true;spacing:6
                model:intent.q ? intent.items : [];currentIndex:window.selected
                onCurrentIndexChanged:positionViewAtIndex(currentIndex,ListView.Contain)
                delegate:Direction { required property var modelData; required property int index; width:search.width; item:modelData; selected:index===window.selected; onHovered:window.selected=index; onChosen: {if(intent.run(item))portal.open=false} }
            }
            // Atlas keeps the map visible beyond its route drawer.
            Column {
                visible:window.atlas && !intent.q
                x:48;y:intent.message ? 260 : 242;width:Math.min(368,window.width*0.38);spacing:intent.message ? 8 : 12
                Repeater {
                    model:intent.paths
                    Direction { required property var modelData; required property int index; width:parent.width; item:modelData; number:String(index+1).padStart(2,"0"); selected:index===window.selected; onHovered:window.selected=index; onChosen: {if(intent.run(item))portal.open=false} }
                }
            }
            // Tide's directions appear along the shoreline.
            Grid {
                id:shore
                visible:window.tide && !intent.q
                columns:3;spacing:30;width:Math.min(1000,window.width-100)
                x:(window.width-width)/2;y:window.height*0.62
                Repeater {
                    model:intent.paths
                    SelectionHover {
                        id:way;required property var modelData;required property int index
                        width:(shore.width-shore.spacing*2)/3;height:78;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                        onPointerMoved:window.selected=index
                        onClicked: {if(intent.run(modelData))portal.open=false}
                        Rectangle { width:parent.width;height:1;color:Theme.a(Theme.accent,way.index===window.selected ? 0.8 : 0.20) }
                        Text { y:15;width:parent.width;text:way.modelData.title;font.family:Theme.display;font.pixelSize:Theme.font(21);color:way.index===window.selected ? Theme.accent : Theme.ink;elide:Text.ElideRight }
                        Text { y:47;width:parent.width;text:way.modelData.sub;font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim;elide:Text.ElideRight }
                        Accessible.role:Accessible.Button;Accessible.name:modelData.title+". "+modelData.sub
                        Accessible.onPressAction: {if(intent.run(way.modelData))portal.open=false}
                    }
                }
            }
            // Observatory's actions orbit the living orb.
            Item {
                id:orbit
                visible:!window.atlas && !window.tide && !intent.q
                width:Math.min(window.width*0.56,700);height:Math.min(window.height*0.68,600)
                x:window.width*0.10;y:window.height*0.20
                readonly property real radius:Math.min(width*0.36,height*0.34)
                Canvas {
                    anchors.fill:parent
                    onWidthChanged:requestPaint();onHeightChanged:requestPaint()
                    onPaint: {const g=getContext("2d");g.reset();g.strokeStyle=Theme.accent;g.globalAlpha=0.20;g.lineWidth=1;g.beginPath();g.ellipse(width/2-orbit.radius,height/2-orbit.radius,orbit.radius*2,orbit.radius*2);g.stroke()}
                }
                InteractiveOrb {
                    id:core;shell:portal.shell;sphereScale:0.58
                    readonly property var origin:portal.shell.orbOrigin
                    readonly property real startX:origin ? origin.x-orbit.x : orbit.width/2
                    readonly property real startY:origin ? origin.y-orbit.y : orbit.height/2
                    width:(origin ? origin.size : 150)+(150-(origin ? origin.size : 150))*window.reveal;height:width
                    x:startX+(orbit.width/2-startX)*window.reveal-width/2
                    y:startY+(orbit.height/2-startY)*window.reveal-height/2
                }
                Timer {
                    interval:100;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                    onTriggered: { const p=core.mapToItem(null,core.width/2,core.height/2);portal.testGeometry={x:p.x,y:p.y,size:core.width} }
                }
                Repeater {
                    model:intent.paths
                    SelectionHover {
                        id:star;required property var modelData;required property int index
                        readonly property real angle:index*Math.PI/3-Math.PI/2
                        x:orbit.width/2+Math.cos(angle)*orbit.radius-width/2;y:orbit.height/2+Math.sin(angle)*orbit.radius-height/2
                        width:188;height:64;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                        onPointerMoved:window.selected=index
                        onClicked: {if(intent.run(modelData))portal.open=false}
                        Rectangle { x:parent.width/2-5;y:9;width:10;height:10;radius:5;color:star.index===window.selected ? Theme.accent2 : Theme.accent }
                        Text { y:34;width:parent.width;text:star.modelData.title;horizontalAlignment:Text.AlignHCenter;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:star.index===window.selected ? Theme.accent2 : Theme.ink }
                        Accessible.role:Accessible.Button;Accessible.name:modelData.title+". "+modelData.sub
                        Accessible.onPressAction: {if(intent.run(star.modelData))portal.open=false}
                    }
                }
            }
            Column {
                visible:orbit.visible
                x:window.width*0.74;y:window.height*0.43;width:window.width*0.20;spacing:14
                IntentFeedback { width:parent.width;visible:!!intent.message;intentModel:intent }
                Text { text:"IN THIS DIRECTION";font.family:Theme.mono;font.pixelSize:Theme.font(9);font.letterSpacing:2;color:Theme.accent2 }
                Text { width:parent.width;text:intent.paths[window.selected] ? intent.paths[window.selected].title : "";wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink }
                Text { width:parent.width;text:intent.paths[window.selected] ? intent.paths[window.selected].sub : "";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim }
            }
            Text { x:48;anchors.bottom:parent.bottom;anchors.bottomMargin:28;text:"Click a direction · Type to find · Esc to return";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim }
            ActionButton { anchors.top:parent.top;anchors.right:parent.right;anchors.margins:24;text:"Return";onClicked:portal.open=false }
            component Direction:SelectionHover {
                id:direction
                property var item
                property bool selected:false
                property string number:"↗"
                signal hovered()
                signal chosen()
                height:62;hoverEnabled:true;cursorShape:Qt.PointingHandCursor
                onPointerMoved:hovered()
                onClicked:chosen()
                Accessible.role:Accessible.Button;Accessible.name:item ? item.title+". "+intent.effect(item) : "";Accessible.selectable:true;Accessible.selected:selected
                Accessible.onPressAction:chosen()
                Rectangle { anchors.fill:parent;radius:4;color:direction.selected ? Theme.a(Theme.accent,0.10) : "transparent" }
                Text { x:8;anchors.verticalCenter:parent.verticalCenter;text:direction.number;color:Theme.accent;font.family:Theme.mono;font.pixelSize:Theme.font(14) }
                Column {
                    x:42;anchors.verticalCenter:parent.verticalCenter;spacing:5;width:parent.width-50
                    Text { textFormat:Text.PlainText; width:parent.width;text:direction.item ? direction.item.title : "";elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(16);color:Theme.ink }
                    Text { textFormat:Text.PlainText; width:parent.width;text:direction.item ? direction.item.sub : "";elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(10);color:Theme.dim }
                }
            }
        }
    }
}
