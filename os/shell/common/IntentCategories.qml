import QtQuick
import Quickshell
import ".."

Flow {
    id:categories
    required property var intentModel
    property string windowNamespace:""
    readonly property var choices:[{id:"all",label:"All"},{id:"apps",label:"Apps"},{id:"missions",label:"Missions"},{id:"commands",label:"Commands"},{id:"ask",label:"Ask"},{id:"files",label:"Files"},{id:"memory",label:"Memory"},{id:"results",label:"Results"}]
    spacing:5
    Repeater {
        id:options
        model:categories.choices
        Rectangle {
            id:chip
            required property var modelData
            required property int index
            readonly property bool selected:categories.intentModel.category===modelData.id
            width:label.implicitWidth+20;height:28
            radius:Theme.upper ? 2 : 14
            color:selected ? Theme.a(Theme.accent,.16) : hover.hovered ? Theme.surface2 : "transparent"
            border.width:1;border.color:selected || activeFocus ? Theme.accent : Theme.a(Theme.line,.14)
            activeFocusOnTab:true
            Accessible.role:Accessible.PageTab
            Accessible.selectable:true;Accessible.selected:selected
            Accessible.name:modelData.label+" results"+(selected ? ", selected" : "")
            Accessible.description:"Alt+"+(index+1)+" selects this category."
            Accessible.onPressAction:categories.intentModel.category=modelData.id
            Keys.onReturnPressed:categories.intentModel.category=modelData.id
            Keys.onSpacePressed:categories.intentModel.category=modelData.id
            Text {id:label;anchors.centerIn:parent;text:Theme.label(chip.modelData.label);font.family:Theme.ui;font.pixelSize:Theme.font(11);color:chip.selected ? Theme.accent : Theme.soft}
            HoverHandler {id:hover;cursorShape:Qt.PointingHandCursor}
            TapHandler {gesturePolicy:TapHandler.ReleaseWithinBounds;onTapped:categories.intentModel.category=chip.modelData.id}
        }
    }
    Timer {
        interval:100;repeat:true;running:categories.visible && Quickshell.env("MARTIN_OS_TEST")==="1"
        onTriggered:categories.intentModel.categoryGeometry={namespace:categories.windowNamespace,buttons:categories.choices.map((choice,index)=>{const chip=options.itemAt(index);if(!chip)return null;const point=chip.mapToItem(null,chip.width/2,chip.height/2);return {id:choice.id,x:point.x,y:point.y}}).filter(point=>!!point)}
    }
}
