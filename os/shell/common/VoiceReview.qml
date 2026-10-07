import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import ".."
import "../services"

Scope {
    id: review
    property var screenModel:Quickshell.screens[0]
    required property var shell
    property bool open: false
    property bool editing: false
    property string draft: ""
    property string message: ""
    property var testGeometry: ({})
    onOpenChanged: if (open) testGeometry=({})
    function snapshot() { return Object.assign({},testGeometry,{open:open,editing:editing,draft:draft,status:status,message:message,transcript:transcript}) }
    readonly property string transcript: Brain.state === "listening" ? Brain.link.partial : Brain.link.heard
    readonly property string status: !Brain.online ? "Voice is unavailable while Martin reconnects"
        : Brain.state === "listening" ? "Listening · speak naturally"
        : Brain.state === "thinking" ? "Working on your request"
        : Brain.state === "speaking" ? "Speaking · you can interrupt"
        : "Ready to listen"
    function show() { if (!editing) message="";open=true }
    function edit() {
        draft=transcript || Brain.link.heard || ""
        if (Brain.live) Brain.cancel()
        editing=true;message="Current conversation stopped. Edit your words before sending."
    }
    function send() {
        if (!Brain.online) {message="Martin is reconnecting. Your edited request has not been sent.";return}
        if (!draft.trim()) return
        Brain.ask(draft.trim());editing=false;message="Edited request sent to Martin."
    }
    LazyLoader {
        active: review.open
        PanelWindow {
            screen:review.screenModel
            id: win
            anchors {top:true;bottom:true;left:true;right:true}
            exclusionMode: ExclusionMode.Ignore
            WlrLayershell.layer: WlrLayer.Overlay
            WlrLayershell.namespace: "martin-voice-review"
            WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive
            color:"transparent"
            property real reveal:0
            Component.onCompleted:reveal=1
            Behavior on reveal {NumberAnimation {duration:Theme.base;easing.type:Easing.OutCubic}}
            Rectangle {anchors.fill:parent;color:Theme.a(Theme.bg,.88);opacity:win.reveal}
            MouseArea {anchors.fill:parent;onClicked:review.open=false}
            Rectangle {
                id:card
                anchors.centerIn:parent
                width:Math.min(720,parent.width-48)
                height:Math.min(content.implicitHeight+footer.implicitHeight+82,parent.height-48)
                radius:Theme.upper ? 3 : 24;color:Theme.surface
                border.width:1;border.color:Theme.a(Theme.line,.22)
                opacity:win.reveal
                transform:Translate {y:(1-win.reveal)*12}
                MouseArea {anchors.fill:parent}
                focus:true
                Component.onCompleted:if(review.editing)input.forceActiveFocus();else forceActiveFocus()
                Keys.onEscapePressed:review.open=false
                Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                    anchors {top:parent.top;left:parent.left;right:parent.right;bottom:footer.top;margins:32;bottomMargin:18}
                    contentHeight:content.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                    Column {
                        id:content;width:parent.width;spacing:18
                        Text {text:Theme.label("Voice & transcript");font.family:Theme.display;font.pixelSize:Theme.font(28);color:Theme.ink}
                        Text {width:parent.width;wrapMode:Text.WordWrap;text:review.status;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Brain.online ? Theme.accent : Theme.neu}
                        Rectangle {
                            width:parent.width;height:126;radius:Theme.upper ? 2 : 12;color:Theme.view
                            border.width:1;border.color:review.editing ? Theme.accent : Theme.a(Theme.line,.16)
                            Text {
                                visible:!review.editing;anchors.fill:parent;anchors.margins:16
                                text:review.transcript || (Brain.state==="listening" ? "Your words appear here as Martin hears them." : "Your last spoken request appears here.")
                                wrapMode:Text.WordWrap;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(16);color:review.transcript ? Theme.ink : Theme.dim
                            }
                            Flickable {
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                                id:editorScroll;visible:review.editing;anchors.fill:parent;anchors.margins:16
                                contentHeight:Math.max(height,input.paintedHeight);clip:true;boundsBehavior:Flickable.StopAtBounds
                                TextEdit {
                                    id:input;width:editorScroll.width;height:Math.max(editorScroll.height,paintedHeight)
                                    text:review.draft;onTextChanged:if(review.editing)review.draft=text
                                    wrapMode:TextEdit.Wrap;selectByMouse:true;color:Theme.ink;selectionColor:Theme.select
                                    font.family:Theme.ui;font.pixelSize:Theme.font(16)
                                    Accessible.name:"Edit your spoken request"
                                    onCursorRectangleChanged: {
                                        if(cursorRectangle.y<editorScroll.contentY)editorScroll.contentY=cursorRectangle.y
                                        else if(cursorRectangle.y+cursorRectangle.height>editorScroll.contentY+editorScroll.height)editorScroll.contentY=cursorRectangle.y+cursorRectangle.height-editorScroll.height
                                    }
                                }
                                onVisibleChanged:if(visible){input.forceActiveFocus();input.cursorPosition=input.text.length}
                            }
                        }
                        Text {visible:!!Brain.link.activity; width:parent.width;wrapMode:Text.WordWrap;text:Brain.link.activity;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.soft}
                        Text {visible:Brain.state==="speaking" && !!Brain.link.reply;width:parent.width;wrapMode:Text.WordWrap;text:Brain.link.reply.slice(0,Brain.link.spoken>=0 ? Brain.link.spoken : Brain.link.reply.length);font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                        Text {visible:!!review.message;width:parent.width;wrapMode:Text.WordWrap;text:review.message;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.neu}
                    }
                }
                Column {
                    id:footer;anchors {left:parent.left;right:parent.right;bottom:parent.bottom;margins:32}
                    spacing:12
                        Flow {
                            width:parent.width;spacing:8
                            ActionButton {id:listen;visible:!review.editing;text:Brain.state==="listening" ? "Finish speaking" : Brain.state==="thinking" ? "Stop thinking" : Brain.state==="speaking" ? "Interrupt & listen" : "Start listening";enabled:Brain.online;primary:true;onClicked:Brain.listen()}
                            ActionButton {id:stop;visible:Brain.live;text:"Stop";enabled:Brain.online;onClicked:Brain.cancel()}
                            ActionButton {id:edit;visible:!review.editing;text:Brain.live ? "Stop & edit words" : "Edit words";enabled:!!review.transcript || !!Brain.link.heard;onClicked:review.edit()}
                            ActionButton {id:send;visible:review.editing;text:"Send edited request";primary:true;enabled:Brain.online && !!review.draft.trim();onClicked:review.send()}
                            ActionButton {visible:review.editing;text:"Keep as search draft";onClicked:{IntentDraft.text=review.draft;review.shell.openIntent()}}
                            ActionButton {id:close;text:"Return";onClicked:review.open=false}
                        }
                        Text {width:parent.width;wrapMode:Text.WordWrap;text:"Editing stops the current conversation. It does not undo actions already completed.";font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim}
                }
            }
            Timer {
                interval:100;repeat:true;running:Quickshell.env("MARTIN_OS_TEST")==="1"
                function point(item) {const p=item.mapToItem(null,item.width/2,item.height/2);return {x:p.x,y:p.y}}
                onTriggered:review.testGeometry={ready:win.reveal>.999,listenEnabled:listen.enabled,listenVisible:listen.visible,listenHovered:listen.hovered,listen:point(listen),edit:point(edit),send:point(send),stop:point(stop),input:point(editorScroll),cursorVisible:input.cursorRectangle.y>=editorScroll.contentY && input.cursorRectangle.y+input.cursorRectangle.height<=editorScroll.contentY+editorScroll.height+1}
            }
        }
    }
}
