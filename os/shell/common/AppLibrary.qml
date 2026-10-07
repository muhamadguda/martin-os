pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import ".."
import "../services"

Item {
    id:library
    required property var shell
    signal opened()
    property string query:""
    property int selected:0
    readonly property var entries:query.trim() ? Apps.all.filter(e=>(e.name+" "+e.genericName+" "+(e.keywords || []).join(" ")).toLowerCase().includes(query.trim().toLowerCase())) : Apps.all.slice().sort((a,b)=>(Apps.uses[b.id] || 0)-(Apps.uses[a.id] || 0) || a.name.localeCompare(b.name))
    onEntriesChanged:selected=Math.max(0,Math.min(selected,entries.length-1))
    function launch(entry) {if(!entry)return;shell.sound("launch");Apps.launch(entry);opened()}
    Rectangle {
        id:searchBox;width:parent.width;height:46;radius:Theme.upper ? 2 : 12;color:Theme.view;border.width:1;border.color:field.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
        TextInput {
            id:field;anchors.fill:parent;anchors.margins:12;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(15);clip:true
            focus:true;Component.onCompleted:forceActiveFocus()
            onTextEdited:library.query=text;Accessible.name:"Find an application"
            Keys.onReturnPressed:library.launch(library.entries[library.selected])
            Keys.onDownPressed: {grid.forceActiveFocus();library.selected=Math.min(library.entries.length-1,library.selected+Math.max(1,Math.floor(grid.width/180)))}
        }
        Text { x:12;anchors.verticalCenter:parent.verticalCenter;visible:!field.text;text:"Find an app by name or capability…";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(15) }
    }
    Text { id:caption;y:searchBox.height+14;text:library.entries.length+" applications · "+(library.query ? "matching your search" : "most used first");font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim }
    GridView {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
        id:grid;anchors { top:caption.bottom;topMargin:18;bottom:parent.bottom;left:parent.left;right:parent.right }
        clip:true
        cellWidth:width/Math.max(1,Math.floor(width/180));cellHeight:144;model:library.entries;currentIndex:library.selected
        onCurrentIndexChanged:positionViewAtIndex(currentIndex,GridView.Contain)
        activeFocusOnTab:true
        Keys.onPressed:event=> {
            const columns=Math.max(1,Math.floor(grid.width/180))
            if([Qt.Key_Left,Qt.Key_Right,Qt.Key_Up,Qt.Key_Down].includes(event.key)) {const step=event.key===Qt.Key_Left ? -1 : event.key===Qt.Key_Right ? 1 : event.key===Qt.Key_Up ? -columns : columns;library.selected=Math.max(0,Math.min(library.entries.length-1,library.selected+step));event.accepted=true}
            else if(event.key===Qt.Key_Return || event.key===Qt.Key_Space) {library.launch(library.entries[library.selected]);event.accepted=true}
        }
        delegate:Rectangle {
            id:app;required property var modelData;required property int index
            width:grid.cellWidth-12;height:grid.cellHeight-12;radius:Theme.upper ? 2 : 12
            color:hover.containsMouse || grid.activeFocus && library.selected===index ? Theme.a(Theme.accent,.12) : Theme.surface
            border.width:1;border.color:grid.activeFocus && library.selected===index ? Theme.accent : Theme.a(Theme.line,.12)
            Image { anchors.horizontalCenter:parent.horizontalCenter;y:14;width:44;height:44;source:Quickshell.iconPath(app.modelData.icon,"application-x-executable") }
            Text { x:10;y:70;width:parent.width-20;text:app.modelData.name;horizontalAlignment:Text.AlignHCenter;wrapMode:Text.WordWrap;maximumLineCount:2;elide:Text.ElideRight;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13) }
            MouseArea { id:hover;anchors.fill:parent;hoverEnabled:true;cursorShape:Qt.PointingHandCursor;onClicked:library.launch(app.modelData) }
            Accessible.role:Accessible.Button;Accessible.name:"Open "+modelData.name;Accessible.onPressAction:library.launch(modelData)
        }
    }
    Column { anchors.centerIn:grid;width:Math.min(420,grid.width);spacing:12;visible:!library.entries.length
        Text { width:parent.width;text:"No apps match that search.";wrapMode:Text.WordWrap;horizontalAlignment:Text.AlignHCenter;font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.ink }
        Text { width:parent.width;text:"Try an application name or a shorter description.";wrapMode:Text.WordWrap;horizontalAlignment:Text.AlignHCenter;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim }
    }
}
