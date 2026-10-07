import QtQuick
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
 id:form
 required property var shell
 property var screenModel:Quickshell.screens[0]
 property bool open:false
 property var row:null
 property string requestId:""
 property string receipt:""
 property bool failed:false
 property var drafts:({})
 property var testGeometry:({})
 readonly property bool busy:!!requestId
 function show(item,values){row=item;receipt="";failed=false;testGeometry=({});const saved=values || drafts[item.id] || {};fields.model=item.parameters;for(let i=0;i<fields.count;i++){const field=fields.itemAt(i);if(field)field.value=String(saved[field.modelData.key]!==undefined ? saved[field.modelData.key] : field.modelData.default)}open=true;Qt.callLater(()=>{const first=fields.itemAt(0);if(first)first.input.forceActiveFocus()})}
 function values(){const result={};for(let i=0;i<fields.count;i++){const field=fields.itemAt(i);if(field)result[field.modelData.key]=field.value}return result}
 function valid(){for(let i=0;i<fields.count;i++){const field=fields.itemAt(i);if(!field || !field.valid)return false}return !!row}
 function run(){if(busy || !valid())return;const supplied=values();drafts=Object.assign({},drafts,{[row.id]:supplied});failed=false;receipt="Applying "+row.title.toLowerCase()+"…";requestId=Commands.executeParameters(row.id,supplied);if(!requestId){failed=true;receipt=row.id==="os.timer" && !Brain.online ? "Martin must be online to save reminders." : "Another command is still starting."}}
 onOpenChanged:if(!open && row)drafts=Object.assign({},drafts,{[row.id]:values()})
 Connections {target:Commands;function onCompleted(id,result){if(id!==form.requestId)return;form.requestId="";form.failed=!result.ok;form.receipt=result.text || "No outcome was received."}}
 PanelWindow {
  id:window;screen:form.screenModel;visible:form.open;anchors {top:true;bottom:true;left:true;right:true}
  exclusionMode:ExclusionMode.Ignore;color:"transparent";WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-command-parameters";WlrLayershell.keyboardFocus:form.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
  Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.72)}
  MouseArea {anchors.fill:parent;onClicked:if(!form.busy)form.open=false}
  Rectangle {
   id:pane;anchors.centerIn:parent;width:Math.min(640,parent.width-48);height:Math.min(parent.height-48,body.implicitHeight+48);color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.accent,.3)
   SurfaceDetail {anchors.fill:parent;radius:pane.radius}
   MouseArea {anchors.fill:parent}
   Keys.onEscapePressed:form.open=false
   Column {id:body;x:24;y:24;width:parent.width-48;spacing:16
    Text {width:parent.width;text:form.row ? form.row.title : "Command";textFormat:Text.PlainText;color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(28)}
    Text {width:parent.width;text:form.row ? form.row.sub : "";textFormat:Text.PlainText;wrapMode:Text.WordWrap;color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
    Repeater {id:fields;model:[]
     Column {
      required property var modelData
      property string value:String(modelData.default)
      property alias input:input
      readonly property bool valid:modelData.type==="integer" ? /^\d{1,4}$/.test(value) && Number(value)>=modelData.minimum && Number(value)<=modelData.maximum : value.trim().length>0 && value.length<=modelData.maximumLength
      width:body.width;spacing:8
      Text {text:modelData.label;textFormat:Text.PlainText;color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
      Rectangle {width:parent.width;height:48;radius:Theme.upper ? 2 : 10;color:Theme.surface;border.width:1;border.color:input.activeFocus ? Theme.accent : Theme.a(Theme.line,.18)
       TextInput {id:input;anchors.fill:parent;anchors.margins:12;text:parent.parent.value;onTextEdited:parent.parent.value=text;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(16);selectByMouse:true;clip:true;Accessible.name:parent.parent.modelData.label;Keys.onReturnPressed:form.run()}
      }
      Text {visible:!parent.valid;text:modelData.type==="integer" ? "Choose a whole number from "+modelData.minimum+" to "+modelData.maximum+"." : "Enter 1–"+modelData.maximumLength+" characters.";color:Theme.neu;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
     }
    }
    Text {width:parent.width;wrapMode:Text.WordWrap;text:form.receipt || "Review these values before running. Escape keeps your edits.";textFormat:Text.PlainText;color:form.failed ? Theme.neu : Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
    Row {spacing:8
     ActionButton {id:runCommand;text:form.busy ? "Working…" : "Run command";primary:true;enabled:!form.busy && form.valid() && (!form.row || form.row.id!=="os.timer" || Brain.online);onClicked:form.run()}
     ActionButton {id:back;text:"Return";onClicked:form.open=false}
    }
   }
  }
 }
 Timer {interval:120;repeat:true;running:form.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled,focused:item.activeFocus}};form.testGeometry={open:form.open,id:form.row ? form.row.id : "",values:form.values(),fields:Array.from({length:fields.count},(_,i)=>point(fields.itemAt(i).input)),run:point(runCommand),back:point(back),receipt:form.receipt,failed:form.failed,busy:form.busy,pane:{x:pane.x,y:pane.y,width:pane.width,height:pane.height}}}}
}
