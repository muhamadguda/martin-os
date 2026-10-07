// Inspect actual work, target one decision, stop a job, and review recorded file recovery.
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id: work
    property var screenModel:Quickshell.screens[0]
    property var shell
    property bool open: false
    onOpenChanged:if(!open){planEditor.open=false;delegation.open=false;recoveryRequestId="";recoveryWaiting=false;recoveryDeadline.stop()}
    PlanEditor {id:planEditor;screenModel:work.screenModel}
    DelegationSheet {id:delegation;screenModel:work.screenModel}
    property alias delegationGeometry:delegation.testGeometry
    property alias planGeometry:planEditor.testGeometry
    property string selectedId: ""
    property string filter: "active"
    property bool filesMode: false
    property var turns: []
    property var review: null
    property string receipt: ""
    property string recoveryRequestId:""
    property bool recoveryWaiting:false
    property string recoveryPath:""
    property string copyPayload:""
    function checkpoint(action,extra){if(recoveryWaiting || !Brain.online)return;recoveryRequestId="recovery-"+Date.now()+Math.random();recoveryWaiting=true;recoveryDeadline.restart();Brain.link.send(Object.assign({cmd:"checkpoint",action:action,requestId:recoveryRequestId},extra || {}))}
    Timer {id:recoveryDeadline;interval:6000;onTriggered:{work.recoveryWaiting=false;work.recoveryRequestId="";work.receipt="No acknowledgement arrived. Refresh file recovery before retrying."}}
    Process {id:copyRecovery;stdinEnabled:true;command:["wl-copy","--type","text/plain;charset=utf-8"];onStarted:{write(work.copyPayload);stdinEnabled=false} onExited:code=>work.receipt=code===0 ? "Recovery folder path copied." : "The recovery path could not be copied."}
    readonly property var shownJobs: Brain.recentJobs.filter(job => filter === "all" || filter === "active" && ["running", "queued"].includes(job.status) || filter === "decisions" && (job.pending || []).length || filter === "finished" && ["done", "failed", "cancelled"].includes(job.status))
    readonly property var selectedJob: Brain.recentJobs.find(job => job.id === selectedId) || shownJobs[0] || null
    function show(id) { selectedId = id || ""; filesMode = false; receipt = ""; Brain.jobActionMessage = ""; open = true; Brain.link.send({cmd:"jobs"}) }
    function point(item) {
        if (!item || !item.visible) return null
        const where = item.mapToItem(window.contentItem, item.width / 2, item.height / 2)
        return {x:where.x, y:where.y}
    }
    function geometry() {
        const decisions = []
        for (let i=0; i<pendingItems.count; i++) {
            const item = pendingItems.itemAt(i)
            decisions.push({id:item.modelData.id, approve:point(item.approveButton), deny:point(item.denyButton), answer:point(item.answerField), send:point(item.sendButton)})
        }
        const filters = []
        for (let i=0; i<filterButtons.count; i++) filters.push(point(filterButtons.itemAt(i)))
        const choices = []
        for (let i=0; i<railItems.count; i++) {
            const item = railItems.itemAt(i), position = point(item)
            choices.push(position ? Object.assign(position, {id:item.modelData.id}) : null)
        }
        return {filters:filters, choices:choices,filesMode:filesMode, open:open, online:Brain.online, selected:selectedJob ? selectedJob.id : "", decisions:decisions, stop:point(stopJobButton), delegate:point(delegateButton),plan:point(planButton),planEditor:planEditor.testGeometry,result:point(resultButton), recovery:point(recoveryButton), undo:point(undoButton), review:review,waiting:recoveryWaiting,recoveryPath:recoveryPath,copyRecovery:point(copyRecoveryButton), receipt:receipt}
    }
    function recovery() { filesMode = true; review = null; receipt = "";recoveryPath=""; work.checkpoint("list") }
    Connections {
        target: Brain.link
        function onJobResult(result) { if (result.action === "result" && result.ok) work.open = false }
        function onCheckpointResult(result) {
            if(!work.open || !result.requestId || result.requestId!==work.recoveryRequestId)return
            work.recoveryWaiting=false;recoveryDeadline.stop();work.recoveryRequestId=""
            if(result.recoveryPath)work.recoveryPath=result.recoveryPath
            if (result.turns) work.turns = result.turns
            if (result.preview) {work.review = result.preview;work.recoveryPath=result.preview.recoveryPath || ""}
            if (result.action === "undo") { work.review = null; work.checkpoint("list") }
            if (result.text || !result.ok) work.receipt = result.text || "Recovery unavailable"
        }
    }
    PanelWindow {
            screen:work.screenModel
        id: window
        visible: work.open
        anchors { top:true; bottom:true; left:true; right:true }
        exclusionMode: ExclusionMode.Ignore
        color: "transparent"
        WlrLayershell.layer: WlrLayer.Overlay
        WlrLayershell.namespace: "martin-agent-work"
        WlrLayershell.keyboardFocus: work.open && !planEditor.open && !delegation.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        onVisibleChanged: if (visible) pane.forceActiveFocus()
        MouseArea { anchors.fill:parent; onClicked:work.open=false }
        Rectangle { anchors.fill:parent; color:Qt.rgba(0,0,0,.46) }
        Rectangle {
            id: pane
            anchors.centerIn:parent
            width:Math.min(1060, parent.width-64); height:parent.height-64
            radius:Theme.upper ? 3 : 26
            color:Theme.bg
            border.width:1; border.color:Theme.a(Theme.accent,.25)
            focus:true
            SurfaceDetail { anchors.fill:parent; radius:pane.radius }
            Keys.onEscapePressed:work.open=false
            MouseArea { anchors.fill:parent }
            Column {
                id: header
                x:26; y:22; width:parent.width-52; spacing:8
                Row {
                    width:parent.width; spacing:12
                    Text { width:parent.width-110; text:work.filesMode ? "Review file changes" : "Agent activity"; font.family:Theme.display; font.pixelSize:Theme.font(28); color:Theme.ink }
                    ActionButton { text:"Close"; onClicked:work.open=false }
                }
                Text { width:parent.width; text:!Brain.online ? "Reconnecting. Actions become available when Martin is online." : work.filesMode ? "Preview recorded files before choosing Undo." : "Live work, decisions and recent results."; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:!Brain.online ? Theme.neu : Theme.dim }
                Flow {
                    width:parent.width; spacing:8
                    Repeater {
                        id:filterButtons
                        model:[["active","Active"],["decisions","Needs you"],["finished","Recent results"],["all","All"]]
                        ActionButton { text:modelData[1]; primary:work.filter===modelData[0] && !work.filesMode; onClicked:{work.filesMode=false;work.filter=modelData[0];work.selectedId="";work.receipt="";Brain.jobActionMessage=""} }
                    }
                    ActionButton {text:"Results shelf";onClicked:work.shell.openResults()}
                    ActionButton {id:delegateButton;text:"Delegate task";enabled:Brain.online;onClicked:delegation.show()}
                    ActionButton { id:recoveryButton; text:"File recovery"; primary:work.filesMode; enabled:Brain.online; onClicked:work.recovery() }
                }
                Text { visible:!!work.receipt || !!Brain.jobActionMessage || work.recoveryWaiting; width:parent.width; wrapMode:Text.WordWrap; text:work.filesMode ? work.recoveryWaiting ? "Checking recorded file recovery…" : work.receipt : Brain.jobActionMessage; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.soft }
            }
            Rectangle { x:26; width:parent.width-52; height:1; y:header.y+header.implicitHeight+18; color:Theme.a(Theme.ink,.1) }
            Row {
                id: body
                x:26; y:header.y+header.implicitHeight+36
                width:parent.width-52; height:parent.height-y-24; spacing:22
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id: rail
                    width:Math.min(280,body.width*.32); height:parent.height
                    contentHeight:list.implicitHeight; clip:true; boundsBehavior:Flickable.StopAtBounds
                    Column {
                        id:list; width:parent.width; spacing:8
                        Text { visible:!work.filesMode && Brain.live; width:parent.width; wrapMode:Text.WordWrap; text:"With you now · "+Brain.line; font.family:Theme.ui; font.pixelSize:Theme.font(13); color:Theme.accent }
                        Text { visible:!work.filesMode && !work.shownJobs.length; width:parent.width; wrapMode:Text.WordWrap; text:work.filter==="decisions" ? "No decisions waiting." : work.filter==="finished" ? "No recent results yet." : "No background agents working."; font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.dim }
                        Repeater {
                            id:railItems
                            model:work.filesMode ? work.turns : work.shownJobs
                            delegate:Rectangle {
                                required property var modelData
                                width:list.width; height:labels.implicitHeight+24; radius:Theme.upper ? 2 : 14
                                readonly property bool picked:work.filesMode ? work.review && work.review.turn===modelData.id : work.selectedJob && work.selectedJob.id===modelData.id
                                color:picked ? Theme.a(Theme.accent,.13) : select.containsMouse ? Theme.surface2 : Theme.surface
                                border.width:1; border.color:picked ? Theme.a(Theme.accent,.55) : Theme.a(Theme.ink,.07)
                                Column {
                                    id:labels; x:12; y:12; width:parent.width-24; spacing:6
                                    Text { width:parent.width; wrapMode:Text.WordWrap; maximumLineCount:2; elide:Text.ElideRight; text:work.filesMode ? Qt.formatDateTime(new Date(modelData.at*1000),"d MMM · HH:mm") : modelData.title || "Background job"; font.family:Theme.ui; font.pixelSize:Theme.font(13); font.weight:Font.Medium; color:Theme.ink }
                                    Text { width:parent.width; wrapMode:Text.WordWrap; text:work.filesMode ? modelData.files+" recorded files"+(modelData.recovered ? " · "+modelData.recovered+" recovered" : "")+(modelData.errors && modelData.errors.length ? " · retry available" : modelData.undone ? " · finished" : "") : (modelData.pending||[]).length ? "Needs your decision" : modelData.status; font.family:Theme.mono; font.pixelSize:Theme.font(10); color:(modelData.pending||[]).length ? Theme.neu : Theme.dim }
                                }
                                MouseArea { id:select; anchors.fill:parent; hoverEnabled:true; cursorShape:Qt.PointingHandCursor; enabled:!work.filesMode || !modelData.undone && Brain.online && !work.recoveryWaiting; onClicked:{if(work.filesMode){work.review=null;work.receipt="";work.checkpoint("preview",{turn:modelData.id})}else work.selectedId=modelData.id} }
                                activeFocusOnTab:true
                                Accessible.role:Accessible.Button; Accessible.name:labels.children[0].text
                                Keys.onReturnPressed:select.clicked(null)
                                Keys.onSpacePressed:select.clicked(null)
                            }
                        }
                        Text { visible:work.filesMode && !work.turns.length; width:parent.width; wrapMode:Text.WordWrap; text:"No recorded file changes available."; font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.dim }
                    }
                }
                Rectangle { width:1; height:parent.height; color:Theme.a(Theme.ink,.08) }
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    id: detail
                    width:body.width-rail.width-body.spacing*2-1; height:parent.height
                    contentHeight:details.implicitHeight; clip:true; boundsBehavior:Flickable.StopAtBounds
                    Column {
                        id:details; width:parent.width; spacing:16
                        Column {
                            width:parent.width; spacing:12; visible:!work.filesMode
                            Text { width:parent.width; wrapMode:Text.WordWrap; text:work.selectedJob ? work.selectedJob.title : Brain.live ? "With you now" : "Ready when you are"; font.family:Theme.display; font.pixelSize:Theme.font(25); color:Theme.ink }
                            Text { visible:!!work.selectedJob; width:parent.width; text:work.selectedJob ? work.selectedJob.status.toUpperCase()+"  ·  "+(work.selectedJob.brain || "agent")+"  ·  "+(work.selectedJob.steps || 0)+" observed tool calls" : ""; font.family:Theme.mono; font.pixelSize:Theme.font(10); color:Theme.dim }
                            Text {visible:!!work.selectedJob && !!work.selectedJob.policy && work.selectedJob.policy!=="standard";width:parent.width;wrapMode:Text.WordWrap;text:work.selectedJob ? (work.selectedJob.policy==="read_only" ? "Read & report" : "Review changes")+" · "+(work.selectedJob.connectors ? "Connected services included" : "Connected services excluded")+" · Starts in "+work.selectedJob.working_dir : "";textFormat:Text.PlainText;color:Theme.accent;font.family:Theme.ui;font.pixelSize:Theme.font(12)}
                            Text { width:parent.width; wrapMode:Text.WordWrap; text:work.selectedJob ? work.selectedJob.summary || work.selectedJob.error || work.selectedJob.activity || "Waiting to start" : Brain.line || "Select a job to inspect its activity and decisions."; font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.soft }
                            Flow {
                                width:parent.width; spacing:8
                                ActionButton {id:planButton;text:"Task brief & plan";visible:!!work.selectedJob;enabled:Brain.online;onClicked:planEditor.show(work.selectedJob)}
                                ActionButton { id:stopJobButton; visible:work.selectedJob && ["running","queued"].includes(work.selectedJob.status); text:work.selectedJob && work.selectedJob.status==="queued" ? "Cancel queued job" : "Stop this job"; enabled:Brain.online; onClicked:Brain.stopJob(work.selectedJob) }
                                ActionButton { id:resultButton; visible:work.selectedJob && work.selectedJob.status==="done"; text:work.selectedJob && work.selectedJob.artifact ? "Open result" : "No saved result"; enabled:Brain.online && work.selectedJob && !!work.selectedJob.artifact; onClicked:Brain.link.send({cmd:"job",action:"result",ref:work.selectedJob.id}) }
                                ActionButton { visible:Brain.live; text:"Stop current conversation"; enabled:Brain.online; onClicked:Brain.cancel() }
                                ActionButton { text:"Voice & transcript"; onClicked:work.shell.openVoice() }
                            }
                            Repeater {
                                id:pendingItems
                                model:work.selectedJob ? work.selectedJob.pending || [] : []
                                Column {
                                    required property var modelData
                                    property alias approveButton: approveButton
                                    property alias denyButton: denyButton
                                    property alias answerField: answerField
                                    property alias sendButton: sendButton
                                    width:details.width; spacing:10
                                    Rectangle { width:parent.width; height:1; color:Theme.a(Theme.neu,.25) }
                                    Text { text:modelData.kind==="approval" ? "YOUR APPROVAL" : "YOUR ANSWER"; font.family:Theme.mono; font.pixelSize:Theme.font(10); font.letterSpacing:1; color:Theme.neu }
                                    Text { width:parent.width; wrapMode:Text.WordWrap; text:modelData.text; font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.ink }
                                    Row {
                                        visible:modelData.kind==="approval"; spacing:8
                                        ActionButton { id:approveButton; text:"Approve this action"; primary:true; enabled:Brain.online; onClicked:Brain.approve(work.selectedJob,true,modelData) }
                                        ActionButton { id:denyButton; text:"Deny"; enabled:Brain.online; onClicked:Brain.approve(work.selectedJob,false,modelData) }
                                    }
                                    Rectangle {
                                        id:answerField
                                        visible:modelData.kind==="question"; width:parent.width; height:72; radius:8; color:Theme.surface
                                        border.width:1; border.color:answer.activeFocus ? Theme.accent : Theme.a(Theme.ink,.15)
                                        TextEdit { id:answer; anchors.fill:parent; anchors.margins:12; wrapMode:TextEdit.Wrap; color:Theme.ink; font.family:Theme.ui; font.pixelSize:Theme.font(14); selectByMouse:true; Accessible.name:"Answer to "+modelData.text }
                                    }
                                    ActionButton { id:sendButton; visible:modelData.kind==="question"; text:"Send answer"; enabled:Brain.online && answer.text.trim().length>0; onClicked:Brain.answerJob(work.selectedJob,modelData,answer.text) }
                                }
                            }
                            Column {
                                visible:Brain.live; width:parent.width; spacing:8
                                Text { text:"CURRENT CONVERSATION ACTIVITY"; font.family:Theme.mono; font.pixelSize:Theme.font(10); font.letterSpacing:1; color:Theme.dim }
                                Repeater { model:Brain.link.thoughts; Text { required property var modelData; width:details.width; wrapMode:Text.WordWrap; text:modelData.text; font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.soft } }
                            }
                        }
                        Column {
                            visible:work.filesMode; width:parent.width; spacing:12
                            Text { width:parent.width; text:work.review ? "Before you undo" : "Choose a file change"; font.family:Theme.display; font.pixelSize:Theme.font(25); color:Theme.ink }
                            Text { width:parent.width; wrapMode:Text.WordWrap; text:work.review ? work.review.scope+" Later edits to these files will also be replaced by the saved versions." : "Undo covers files saved by Martin’s checkpoint hooks. Review every affected path first."; font.family:Theme.ui; font.pixelSize:Theme.font(14); color:Theme.soft }
                            Repeater { model:work.review ? work.review.files : []; Column { required property var modelData; width:details.width; spacing:4; Text { width:parent.width; wrapMode:Text.WrapAnywhere; text:modelData.path; font.family:Theme.mono; font.pixelSize:Theme.font(11); color:Theme.ink } Text { width:parent.width; wrapMode:Text.WordWrap; text:modelData.action+(modelData.reason ? " · "+modelData.reason : ""); font.family:Theme.ui; font.pixelSize:Theme.font(12); color:Theme.dim } } }
                            TextEdit {width:parent.width;visible:!!work.recoveryPath;readOnly:true;selectByMouse:true;wrapMode:TextEdit.Wrap;textFormat:TextEdit.PlainText;text:work.recoveryPath;font.family:Theme.mono;font.pixelSize:Theme.font(11);color:Theme.dim;Accessible.name:"Recovery copies folder"}
                            ActionButton {id:copyRecoveryButton;text:"Copy recovery folder path";visible:!!work.recoveryPath;enabled:!copyRecovery.running;onClicked:{work.copyPayload=work.recoveryPath;copyRecovery.stdinEnabled=true;copyRecovery.running=true}}
                            ActionButton { id:undoButton; visible:!!work.review; text:"Undo these recorded file changes"; enabled:Brain.online && !!work.review && !work.recoveryWaiting; onClicked:work.checkpoint("undo",{token:work.review.token}) }
                        }
                    }
                }
            }
        }
    }
}
