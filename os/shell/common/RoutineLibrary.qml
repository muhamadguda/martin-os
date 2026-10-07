import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:form
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string draftId:""
    property string fileVersion:"missing"
    property string mission:""
    property var steps:[]
    property bool dirty:false
    property string receipt:""
    property string action:""
    property string payload:""
    property var run:null
    property string requestId:""
    property bool automatic:false
    property bool stopPending:false
    property bool deleting:false
    property var testGeometry:({})
    readonly property bool busy:writer.running || !!requestId
    readonly property var saved:Routines.items.find(item=>item.id===draftId) || null
    onOpenChanged:if(!open)automatic=false
    function show(id){open=true;Routines.refresh();if(id){const item=Routines.items.find(item=>item.id===id);if(item)load(item)}else if(!steps.length && !nameInput.text)fileVersion=Routines.version}
    function presented(step){const row=Commands.rows.find(item=>item.id===step.id);return Object.assign({},step,{schema:row ? row.parameters || [] : []})}
    function load(item){draftId=item ? item.id : "";nameInput.text=item ? item.name : "";mission=item ? item.mission : Missions.currentName;steps=item ? item.steps.map(presented) : [];fileVersion=Routines.version;dirty=false;deleting=false;run=null;receipt=item ? "Review the saved actions before running." : "Choose up to eight stored actions. Saving never runs them."}
    function values(){const out=[];for(let i=0;i<stepRows.count;i++){const row=stepRows.itemAtIndex(i);out.push(row ? Object.assign({},steps[i],{parameters:row.values}) : steps[i])}return out}
    function add(row){if(busy || steps.length>=8)return;const params={};(row.parameters || []).forEach(field=>params[field.key]=field.default);steps=values().concat([{id:row.id,title:row.title,parameters:params,schema:row.parameters || [],confirmation:!!row.confirmation}]);dirty=true}
    function move(index,delta){const next=values();const target=index+delta;if(target<0 || target>=next.length)return;const item=next.splice(index,1)[0];next.splice(target,0,item);steps=next;dirty=true}
    function remove(index){const next=values();next.splice(index,1);steps=next;dirty=true}
    function persist(verb){if(busy)return;action=verb;payload=JSON.stringify({id:draftId,name:nameInput.text,mission:mission,steps:values(),version:fileVersion,confirmed:deleting});writer.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin.routines",verb];writer.stdinEnabled=true;writer.running=true}
    Process {id:writer
        onStarted:{write(form.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const result=JSON.parse(text);form.receipt=result.text || "No save outcome was received.";if(result.ok){Routines.items=result.items;Routines.version=result.version;form.fileVersion=result.version;form.draftId=form.action==="delete" ? "" : result.id;form.dirty=false;form.deleting=false;if(form.action==="delete"){nameInput.text="";form.steps=[]}}}catch(e){form.receipt="Saved routines could not be updated."}}}
    }
    function send(action,extra){if(requestId || !Brain.online)return;requestId="routine-"+Date.now()+Math.random();deadline.restart();Brain.link.send(Object.assign({cmd:"routine",action:action,requestId:requestId},extra || {}))}
    function start(){if(!saved || dirty || busy)return;automatic=true;run=null;send("start",{routine:saved.id,version:saved.version})}
    function next(approved){if(!open || !run || busy)return;send("step",{run:run.id,index:run.next,confirmed:!!approved})}
    Timer {id:deadline;interval:7000;onTriggered:{form.requestId="";form.automatic=false;form.receipt="No acknowledgement arrived. Review the saved run receipt; steps will not replay."}}
    Connections {target:Brain.link;function onRoutineResult(result){if(!form.requestId || result.requestId!==form.requestId)return;form.requestId="";deadline.stop();form.receipt=result.text || "No run outcome received.";if(result.run!==undefined)form.run=result.run;if(!result.ok || result.needsApproval || result.started)form.automatic=false;if(form.run && form.run.status==="done"){form.automatic=false;form.receipt=form.run.results.some(item=>item.state==="started") ? "All steps dispatched. Inspect started actions in their apps." : "All saved steps completed."}if(form.stopPending && form.run){form.stopPending=false;Qt.callLater(()=>form.send("stop",{run:form.run.id}));return}if(form.automatic && form.open && form.run && form.run.status==="paused")Qt.callLater(()=>form.next(false))}}
    PanelWindow {
        id:window;screen:form.screenModel;visible:form.open
        anchors {top:true;bottom:true;left:true;right:true}
        exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-routines"
        WlrLayershell.keyboardFocus:form.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged:if(visible)Qt.callLater(()=>nameInput.forceActiveFocus())
        Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.68)}
        MouseArea {anchors.fill:parent;onClicked:form.open=false}
        Rectangle {
            id:pane;anchors.centerIn:parent;width:Math.min(1120,parent.width-48);height:parent.height-48;color:Theme.bg;radius:Theme.upper ? 2 : 24;border.width:1;border.color:Theme.a(Theme.line,.25)
            SurfaceDetail {anchors.fill:parent;radius:pane.radius}
            MouseArea {anchors.fill:parent}
            Keys.onEscapePressed:form.open=false
            Column {id:header;x:24;y:24;width:parent.width-48;spacing:10
                Row {width:parent.width
                    Text {width:parent.width-closeButton.width;text:"Saved routines";font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                    ActionButton {id:closeButton;text:"Close";onClicked:form.open=false}
                }
                Text {width:parent.width;text:"A few reviewed actions, ready when you need them.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
            }
            Row {id:body;x:24;y:header.y+header.height+20;width:parent.width-48;height:footer.y-y-18;spacing:20
                Column {width:Math.min(260,body.width*.28);height:parent.height;spacing:10
                    ActionButton {id:newButton;text:"New routine";enabled:!form.busy;onClicked:form.load(null)}
                    ListView {id:savedList;width:parent.width;height:parent.height-y;model:Routines.items;clip:true;spacing:8;boundsBehavior:Flickable.StopAtBounds
                        Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        delegate:ActionButton {required property var modelData;width:savedList.width;text:modelData.name;primary:form.draftId===modelData.id;enabled:!form.busy;onClicked:form.load(modelData)}
                        Text {anchors.centerIn:parent;width:parent.width;visible:!savedList.count;text:"No saved routines yet.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim;wrapMode:Text.WordWrap}
                    }
                }
                Rectangle {width:1;height:parent.height;color:Theme.a(Theme.line,.14)}
                Column {id:builder;width:body.width-body.children[0].width-body.spacing*2-1;height:parent.height;spacing:10
                    Rectangle {width:parent.width;height:44;radius:10;color:Theme.surface;border.width:1;border.color:nameInput.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                        TextInput {id:nameInput;activeFocusOnTab:true;anchors.fill:parent;anchors.margins:12;maximumLength:80;clip:true;selectByMouse:true;color:Theme.ink;font.family:Theme.display;font.pixelSize:Theme.font(17);Accessible.name:"Routine name";onTextEdited:form.dirty=true}
                        Text {anchors.fill:nameInput;visible:!nameInput.text;text:"Name this routine";font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.dim}
                    }
                    Text {width:parent.width;text:form.mission ? "For "+form.mission : "Available across missions";font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.dim;wrapMode:Text.WordWrap}
                    Rectangle {width:parent.width;height:40;radius:10;color:Theme.surface;border.width:1;border.color:addQuery.activeFocus ? Theme.accent : Theme.a(Theme.line,.2)
                        TextInput {id:addQuery;activeFocusOnTab:true;anchors.fill:parent;anchors.margins:10;maximumLength:200;selectByMouse:true;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);Accessible.name:"Find a stored action to add"}
                        Text {anchors.fill:addQuery;visible:!addQuery.text;text:"Find an action to add…";font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                    ListView {id:choices;width:parent.width;height:90;model:addQuery.text ? Commands.search(addQuery.text).slice(0,4) : [];clip:true;spacing:4;boundsBehavior:Flickable.StopAtBounds
                        Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        delegate:ActionButton {required property var modelData;width:choices.width;text:"Add · "+modelData.title;enabled:!form.busy && form.steps.length<8;onClicked:form.add(modelData)}
                    }
                    ListView {id:stepRows;width:parent.width;height:Math.max(70,parent.height-y);model:form.steps;clip:true;spacing:8;boundsBehavior:Flickable.StopAtBounds
                        Controls.ScrollBar.vertical:SurfaceScrollBar {}
                        delegate:Rectangle {
                            id:step;required property var modelData;required property int index
                            property var values:Object.assign({},modelData.parameters || {})
                            readonly property var outcome:form.run && form.saved && !form.dirty && form.run.routine.version===form.saved.version ? form.run.results.find(result=>result.index===index) || null : null
                            width:stepRows.width;height:stepColumn.implicitHeight+24;radius:Theme.upper ? 2 : 14;color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.16)
                            Column {id:stepColumn;x:12;y:12;width:parent.width-24;spacing:8
                                Text {width:parent.width;text:(step.index+1)+" · "+step.modelData.title+(step.modelData.confirmation ? " · approval required" : "");textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.ink}
                                Text {width:parent.width;visible:!!step.outcome;text:step.outcome ? step.outcome.text : "";textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:step.outcome && !step.outcome.ok ? Theme.neu : Theme.dim}
                                Flow {width:parent.width;spacing:8
                                    ActionButton {text:"Up";enabled:!form.busy && step.index>0;onClicked:form.move(step.index,-1)}
                                    ActionButton {text:"Down";enabled:!form.busy && step.index<form.steps.length-1;onClicked:form.move(step.index,1)}
                                    ActionButton {text:"Remove";enabled:!form.busy;onClicked:form.remove(step.index)}
                                }
                                Repeater {id:parameterFields;model:step.modelData.schema || []
                                    Column {required property var modelData;width:stepColumn.width;spacing:6
                                        Text {text:modelData.label;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                                        Rectangle {width:parent.width;height:40;radius:8;color:Theme.bg;border.width:1;border.color:parameter.activeFocus ? Theme.accent : Theme.a(Theme.line,.18)
                                            TextInput {id:parameter;activeFocusOnTab:true;anchors.fill:parent;anchors.margins:10;text:String(step.values[parent.parent.modelData.key]!==undefined ? step.values[parent.parent.modelData.key] : parent.parent.modelData.default);selectByMouse:true;clip:true;color:Theme.ink;font.family:Theme.ui;font.pixelSize:Theme.font(14);Accessible.name:parent.parent.modelData.label;onTextEdited:{step.values=Object.assign({},step.values,{[parent.parent.modelData.key]:text});form.steps[step.index].parameters=Object.assign({},step.values);form.dirty=true}onActiveFocusChanged:if(activeFocus){const p=mapToItem(stepRows.contentItem,0,0);stepRows.contentY=Math.max(0,Math.min(stepRows.contentHeight-stepRows.height,p.y-stepRows.height/2))}}
                                        }
                                        property alias input:parameter
                                    }
                                }
                            }
                            property alias fields:parameterFields
                        }
                        Text {anchors.centerIn:parent;width:parent.width;visible:!stepRows.count;text:"Add stored actions above.\nThey run in this order.";horizontalAlignment:Text.AlignHCenter;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                }
            }
            Column {id:footer;x:24;y:parent.height-height-24;width:parent.width-48;spacing:10
                Text {width:parent.width;text:form.receipt || Routines.error || "Save a routine before running. Sensitive steps require their own approval.";textFormat:Text.PlainText;wrapMode:Text.WordWrap;maximumLineCount:3;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                Text {visible:!!form.run;width:parent.width;text:form.run ? (form.run.status==="executing" ? "Interrupted or running action: inspect the outcome; it cannot replay." : form.run.status.toUpperCase())+" · "+form.run.next+" / "+form.run.routine.steps.length+" dispatched" : "";font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.accent;wrapMode:Text.WordWrap}
                Flow {width:parent.width;spacing:8
                    ActionButton {id:saveButton;text:"Save routine";primary:true;enabled:!form.busy && !!nameInput.text.trim() && form.steps.length>0;onClicked:form.persist("save")}
                    ActionButton {id:runButton;text:"Run saved routine";enabled:!form.busy && Brain.online && !!form.saved && !form.dirty;onClicked:form.start()}
                    ActionButton {id:continueButton;visible:!!form.run && ["paused","review"].includes(form.run.status);text:form.run && form.run.status==="review" ? "Approve next action" : "Continue next step";enabled:!form.busy && Brain.online;onClicked:{form.automatic=true;form.next(form.run.status==="review")}}
                    ActionButton {id:stopButton;visible:!!form.run && ["paused","review","executing"].includes(form.run.status);text:form.stopPending ? "Stopping…" : "Stop future steps";enabled:!writer.running && Brain.online && !form.stopPending;onClicked:{form.automatic=false;if(form.requestId){form.stopPending=true;form.receipt="Stopping after the current action is acknowledged."}else form.send("stop",{run:form.run.id})}}
                    ActionButton {id:receiptButton;text:"Review last run";enabled:!form.busy && Brain.online && !!form.saved;onClicked:{form.automatic=false;form.send("recent",{routine:form.saved.id})}}
                    ActionButton {text:"Reload saved";enabled:!form.busy && !!form.saved;onClicked:form.load(form.saved)}
                    ActionButton {id:deleteButton;text:form.deleting ? "Delete saved routine" : "Delete";enabled:!form.busy && !!form.saved;onClicked:{if(form.deleting)form.persist("delete");else{form.deleting=true;form.receipt="Delete this definition? Started actions and saved run receipts remain."}}}
                }
            }
        }
    }
    Timer {interval:120;repeat:true;running:form.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=item=>{const p=item.mapToItem(window.contentItem,item.width/2,item.height/2);return {x:p.x,y:p.y,enabled:item.enabled}};const picks=[];for(let i=0;i<choices.count;i++){const item=choices.itemAtIndex(i);if(item)picks.push({id:item.modelData.id,point:point(item)})}const fields=[];for(let i=0;i<stepRows.count;i++){const item=stepRows.itemAtIndex(i);if(item){for(let j=0;j<item.fields.count;j++)fields.push(point(item.fields.itemAt(j).input))}}form.testGeometry={open:form.open,busy:form.busy,name:point(nameInput),nameText:nameInput.text,query:point(addQuery),picks:picks,new:point(newButton),steps:form.values(),fields:fields,save:point(saveButton),run:point(runButton),next:point(continueButton),stop:point(stopButton),last:point(receiptButton),deleteAction:point(deleteButton),receipt:form.receipt,currentRun:form.run,id:form.draftId,dirty:form.dirty,saved:form.saved}}}
}
