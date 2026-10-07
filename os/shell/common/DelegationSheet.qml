import QtQuick
import QtQuick.Controls.Basic as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
 id:delegate
 property var screenModel:Quickshell.screens[0]
 property bool open:false
 property string policy:"read_only"
 property string mission:""
 property string receipt:""
 property string requestId:""
 property bool failed:false
 property var testGeometry:({})
 readonly property bool busy:!!requestId
 function show(){mission=Missions.currentName;receipt="";failed=false;testGeometry=({});open=true;Qt.callLater(()=>title.forceActiveFocus())}
 function submit(){if(busy || !Brain.online || !title.text.trim() || !brief.text.trim())return;requestId=Date.now()+"-"+Math.random();failed=false;receipt="Creating the reviewed task…";Brain.link.send({cmd:"delegate",requestId:requestId,title:title.text.trim(),instructions:brief.text.trim(),working_dir:folder.text.trim(),policy:policy,connectors:connections.checked,mission:mission});deadline.restart()}
 Timer {id:deadline;interval:6000;onTriggered:{delegate.requestId="";delegate.failed=true;delegate.receipt="No confirmation received. Check agent activity before retrying."}}
 Connections {target:Brain.link;function onDelegationResult(result){if(result.requestId!==delegate.requestId)return;delegate.requestId="";deadline.stop();delegate.failed=!result.ok;delegate.receipt=result.text || "No outcome received.";if(result.ok){title.text="";brief.text=""}}}
 PanelWindow {
  id:window;screen:delegate.screenModel;visible:delegate.open;anchors {top:true;bottom:true;left:true;right:true}
  exclusionMode:ExclusionMode.Ignore;color:"transparent";WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-delegation";WlrLayershell.keyboardFocus:delegate.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
  Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.75)}
  MouseArea {anchors.fill:parent;onClicked:delegate.open=false}
  Rectangle {
   id:pane;anchors.centerIn:parent;width:Math.min(840,parent.width-48);height:parent.height-48;color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.accent,.3)
   SurfaceDetail {anchors.fill:parent;radius:pane.radius}
   MouseArea {anchors.fill:parent}
   Keys.onEscapePressed:delegate.open=false
   Column {id:header;x:24;y:24;width:parent.width-48;spacing:10
    Text {text:"Delegate a task";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(28)}
    Text {width:parent.width;text:"For "+delegate.mission;textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
   }
   Flickable {id:content;x:24;y:header.y+header.height+18;width:parent.width-48;height:footer.y-y-18;clip:true;contentHeight:body.implicitHeight;boundsBehavior:Flickable.StopAtBounds;Controls.ScrollBar.vertical:SurfaceScrollBar {}
    Column {id:body;width:parent.width;spacing:14
     Text {text:"Task title";color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
     Rectangle {width:parent.width;height:48;radius:10;color:Theme.surface;border.width:1;border.color:title.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
      TextInput {id:title;anchors.fill:parent;anchors.margins:12;maximumLength:80;clip:true;selectByMouse:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(16);Accessible.name:"Task title"}
     }
     Text {text:"Task brief and desired result";color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
     Rectangle {width:parent.width;height:Math.max(140,brief.contentHeight+28);radius:12;color:Theme.surface;border.width:1;border.color:brief.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
      TextEdit {id:brief;x:14;y:14;width:parent.width-28;wrapMode:TextEdit.Wrap;selectByMouse:true;textFormat:TextEdit.PlainText;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);Accessible.name:"Task brief and desired result";onActiveFocusChanged:if(activeFocus)Qt.callLater(()=>{const p=parent.mapToItem(body,0,0);content.contentY=Math.max(0,Math.min(p.y,content.contentHeight-content.height))})}
     }
     Text {text:"Starting folder";color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
     Rectangle {width:parent.width;height:48;radius:10;color:Theme.surface;border.width:1;border.color:folder.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
      TextInput {id:folder;anchors.fill:parent;anchors.margins:12;text:Quickshell.env("HOME")+"/Martin";selectByMouse:true;clip:true;color:Theme.ink;font.family:Theme.mono;font.pixelSize:Theme.font(12);Accessible.name:"Starting folder"}
     }
     Flow {width:parent.width;spacing:8
      ActionButton {id:readOnly;text:"Read & report";primary:delegate.policy==="read_only";Accessible.checkable:true;Accessible.checked:primary;onClicked:delegate.policy="read_only"}
      ActionButton {id:review;text:"Review changes";primary:delegate.policy==="review_changes";Accessible.checkable:true;Accessible.checked:primary;onClicked:delegate.policy="review_changes"}
     }
     Text {width:parent.width;wrapMode:Text.WordWrap;text:delegate.policy==="read_only" ? "Reading tools and task-local result files are allowed. Other actions are blocked." : "Reading tools and task-local results are allowed. Other actions require your exact approval.";color:Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
     Controls.Switch {id:connections;text:"Include connected services";checked:false;palette.windowText:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(13);Accessible.name:text}
     Text {width:parent.width;wrapMode:Text.WordWrap;text:"Requires Claude and Martin’s tool gate. The starting folder is not a filesystem sandbox.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(11)}
    }
   }
   Column {id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:12
    Text {width:parent.width;wrapMode:Text.WordWrap;text:delegate.receipt || (!Brain.online ? "Martin is reconnecting. Your task draft stays here." : "Review the brief and scope before creating the task.");textFormat:Text.PlainText;maximumLineCount:3;elide:Text.ElideRight;color:delegate.failed ? Theme.neu : Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
    Flow {width:parent.width;spacing:8
     ActionButton {id:start;text:delegate.busy ? "Creating…" : "Create reviewed task";primary:true;enabled:!delegate.busy && Brain.online && title.text.trim().length>0 && brief.text.trim().length>0 && brief.text.length<=32000;onClicked:delegate.submit()}
     ActionButton {id:back;text:"Return";onClicked:delegate.open=false}
    }
   }
  }
 }
 Timer {interval:120;repeat:true;running:delegate.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};delegate.testGeometry={open:delegate.open,title:title.text,brief:brief.text,folder:folder.text,policy:delegate.policy,connectors:connections.checked,mission:delegate.mission,receipt:delegate.receipt,busy:delegate.busy,failed:delegate.failed,titleInput:point(title),briefInput:point(brief),folderInput:point(folder),readOnly:point(readOnly),review:point(review),connections:point(connections),start:point(start),back:point(back),contentY:content.contentY}}}
}
