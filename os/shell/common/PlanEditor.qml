import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"
Scope {
 id:editor
 property var screenModel:Quickshell.screens[0]
 property bool open:false
 property string jobId:""
 property var job:null
 property var plan:null
 property var drafts:({})
 property string requestId:""
 property string receipt:""
 property string savedReceipt:""
 property bool failed:false
 property var testGeometry:({})
 readonly property var currentJob:Brain.recentJobs.find(item=>item.id===jobId) || null
 readonly property bool busy:!!requestId
 readonly property bool queued:!!currentJob && currentJob.status==="queued"
 readonly property bool steerable:!!currentJob && currentJob.status==="running" && currentJob.brain!=="codex"
 function load(){if(busy || !Brain.online)return;requestId=Date.now()+"-"+Math.random();receipt="Reading the saved task brief…";Brain.link.send({cmd:"job",action:"plan",ref:jobId,requestId:requestId});deadline.restart()}
 function show(item){requestId="";deadline.stop();savedReceipt="";job=item;jobId=item.id;plan=null;receipt="";failed=false;testGeometry=({});draft.text="";open=true;load()}
 function submit(){if(busy || !plan || !Brain.online || !draft.text.trim())return;requestId=Date.now()+"-"+Math.random();failed=false;receipt=queued ? "Saving queued task brief…" : "Sending revised plan as guidance…";Brain.link.send({cmd:"job",action:queued ? "plan_update" : "tell",ref:jobId,text:queued ? draft.text : "Revised task plan from the user:\n"+draft.text,version:plan.version,requestId:requestId});deadline.restart()}
 onOpenChanged:if(!open && plan){const next=Object.assign({},drafts);next[jobId]={text:draft.text,version:plan.version};const keys=Object.keys(next);while(keys.length>20)delete next[keys.shift()];drafts=next}
 Timer {id:deadline;interval:6000;onTriggered:{editor.requestId="";editor.failed=true;editor.receipt="No confirmation received. Review job activity before retrying."}}
 Connections {target:Brain.link;function onJobResult(result){
  if(result.requestId!==editor.requestId || result.ref!==editor.jobId)return
  editor.requestId="";deadline.stop();editor.failed=!result.ok;editor.receipt=result.text || "No outcome received."
  if(result.plan){if(editor.savedReceipt){editor.receipt=editor.savedReceipt;editor.savedReceipt=""}editor.plan=result.plan;const saved=editor.drafts[editor.jobId];draft.text=saved ? saved.text : result.plan.instructions;if(saved && saved.version!==result.plan.version){editor.plan=Object.assign({},result.plan,{version:saved.version});editor.receipt="The saved brief changed. Your draft is retained; choose Reload latest to review the new version."}Qt.callLater(()=>draft.forceActiveFocus())}
  if(result.ok && result.action==="plan_update"){delete editor.drafts[editor.jobId];editor.savedReceipt=result.text;editor.plan=null;editor.load()}
 }}
 PanelWindow {
  id:window;screen:editor.screenModel;visible:editor.open;anchors {top:true;bottom:true;left:true;right:true}
  exclusionMode:ExclusionMode.Ignore;color:"transparent"
  WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-plan-editor";WlrLayershell.keyboardFocus:editor.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
  Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.75)}
  MouseArea {anchors.fill:parent;onClicked:editor.open=false}
  Rectangle {
   id:pane;anchors.centerIn:parent;width:Math.min(900,parent.width-48);height:parent.height-48;color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.accent,.3)
   SurfaceDetail {anchors.fill:parent;radius:pane.radius}
   MouseArea {anchors.fill:parent}
   Keys.onEscapePressed:editor.open=false
   Column {id:header;x:24;y:24;width:parent.width-48;spacing:12
    Text {width:parent.width;text:"Task brief & plan";color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(28)}
    Text {width:parent.width;text:editor.job ? editor.job.title : "";textFormat:Text.PlainText;elide:Text.ElideRight;color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(14)}
    Text {width:parent.width;wrapMode:Text.WordWrap;text:editor.queued ? "Edit the queued task before it starts. Saving checks that its original brief has not changed." : editor.steerable ? "Send this revision as guidance to the running agent. This does not rewind completed actions." : editor.currentJob && editor.currentJob.brain==="codex" ? "This Codex job cannot receive guidance. Stop it and restart with revised instructions." : "This task is no longer accepting changes.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
   }
   Flickable {id:content;x:24;y:header.y+header.height+18;width:parent.width-48;height:footer.y-y-18;clip:true;contentHeight:body.implicitHeight;boundsBehavior:Flickable.StopAtBounds;Controls.ScrollBar.vertical:SurfaceScrollBar {}
    Column {id:body;width:parent.width;spacing:16
     Text {visible:!!editor.plan && editor.plan.truncated; width:parent.width;wrapMode:Text.WordWrap;text:"This brief exceeds the editor limit. Review its complete job file before changing it.";color:Theme.neu;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
     Rectangle {width:parent.width;height:Math.max(220,draft.contentHeight+28);radius:12;color:Theme.surface;border.width:1;border.color:draft.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
      TextEdit {id:draft;x:14;y:14;width:parent.width-28;wrapMode:TextEdit.Wrap;selectByMouse:true;textFormat:TextEdit.PlainText;readOnly:!editor.plan || !editor.queued && !editor.steerable;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);Accessible.name:"Editable task plan";onCursorRectangleChanged:if(activeFocus)Qt.callLater(()=>{const p=mapToItem(body,0,cursorRectangle.y);if(p.y<content.contentY)content.contentY=p.y;else if(p.y+cursorRectangle.height>content.contentY+content.height)content.contentY=p.y+cursorRectangle.height-content.height})}
     }
     Text {text:"AGENT-REPORTED STEPS";color:Theme.accent;font.family:Theme.mono;font.pixelSize:Theme.font(10)}
     Text {visible:!editor.plan || !editor.plan.steps.length;text:"No steps have been reported yet.";color:Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
     Repeater {model:editor.plan ? editor.plan.steps : []
      Text {required property var modelData;width:body.width;text:({pending:"Planned",in_progress:"In progress",completed:"Reported complete"})[modelData.status]+" · "+modelData.text;textFormat:Text.PlainText;wrapMode:Text.WordWrap;color:modelData.status==="in_progress" ? Theme.accent : Theme.soft;font.family:Theme.ui;font.pixelSize:Theme.font(13)}
     }
    }
   }
   Column {id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:12
    Text {width:parent.width;text:editor.receipt;wrapMode:Text.WordWrap;maximumLineCount:3;elide:Text.ElideRight;textFormat:Text.PlainText;color:editor.failed ? Theme.neu : Theme.dim;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
    Flow {width:parent.width;spacing:8
     ActionButton {id:apply;text:editor.queued ? "Save task brief" : "Send revised plan";primary:true;enabled:!editor.busy && Brain.online && !!editor.plan && !editor.plan.truncated && (editor.queued || editor.steerable) && draft.text.trim().length>0 && draft.text.length<=(editor.queued ? 32000 : 7900);onClicked:editor.submit()}
     ActionButton {id:reload;text:"Reload latest";enabled:!editor.busy && Brain.online;onClicked:{delete editor.drafts[editor.jobId];editor.load()}}
     ActionButton {id:back;text:"Return";onClicked:editor.open=false}
    }
   }
  }
 }
 Timer {interval:120;repeat:true;running:editor.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};editor.testGeometry={open:editor.open,id:editor.jobId,plan:editor.plan,draft:draft.text,busy:editor.busy,receipt:editor.receipt,failed:editor.failed,input:point(draft),apply:point(apply),reload:point(reload),back:point(back),queued:editor.queued,steerable:editor.steerable}}}
}
