pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:tools
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property string mode:"behavior"
    readonly property string title:({behavior:"Desktop behavior modes",battery:"Battery planning",recovery:"Recovery timeline",precision:"Precision & accessibility",presentation:"Presentation mode"})[mode] || "Desktop tools"
    property var data:({})
    property string message:""
    property string payload:""
    property string requestedMode:""
    property bool pendingRefresh:false
    property int minutes:60
    property int reserve:20
    property var testGeometry:({})
    readonly property bool busy:worker.running
    function show(value){if(shell.screenLocked)return;mode=value;open=true;data={};message="";testGeometry={};list.contentY=0;if(["battery","recovery","precision"].includes(mode)){if(busy)pendingRefresh=true;else refresh()}Qt.callLater(()=>pane.forceActiveFocus())}
    function refresh(){request(mode==="battery" ? {minutes:minutes,reserve:reserve} : {action:"list"})}
    function request(value){if(busy)return;const module=({battery:"battery_planning",recovery:"recovery_timeline",precision:"precision_tools"})[mode];if(!module)return;payload=JSON.stringify(value);requestedMode=mode;worker.command=["env","PYTHONPATH="+Commands.root,"python3","-m","martin."+module];worker.stdinEnabled=true;worker.running=true}
    Process {id:worker
        onStarted:{write(tools.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{if(tools.requestedMode!==tools.mode)return;try{const r=JSON.parse(text);tools.message=r.text || "";if(r.ok)tools.data=r}catch(e){tools.message="Desktop tool response unavailable. Refresh to inspect it."}}}
        onExited:(code,status)=>{if(code!==0)tools.message="Desktop worker stopped. Refresh to inspect its current state.";if(tools.pendingRefresh){tools.pendingRefresh=false;Qt.callLater(()=>tools.refresh())}}
    }
    PanelWindow {screen:tools.screenModel;visible:tools.open && !tools.shell.screenLocked;anchors {top:true;bottom:true;left:true;right:true}exclusionMode:ExclusionMode.Ignore;color:"transparent"
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-desktop-tools";WlrLayershell.keyboardFocus:tools.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:pane;anchors.fill:parent;anchors.margins:28;focus:true
            Keys.onEscapePressed:{if(tools.mode==="precision" && tools.data.canRestore && !tools.busy)tools.request({action:"restore"});else tools.open=false}
            Row {id:heading;width:parent.width;spacing:16
                Text {width:parent.width-back.width-16;text:tools.title;font.family:Theme.display;font.pixelSize:Theme.font(30);color:Theme.ink}
                ActionButton {id:back;text:"Return";onClicked:tools.open=false}
            }
            Flickable {id:list;y:heading.height+20;width:parent.width;height:Math.max(0,pane.height-y);contentHeight:content.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:content;width:list.width-14;spacing:20
                    Text {width:parent.width;visible:!!tools.message;text:tools.message;textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                    Column {width:parent.width;spacing:18;visible:tools.mode==="behavior"
                        Text {width:parent.width;text:DesktopModes.name+" mode";wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.accent}
                        Text {width:parent.width;text:DesktopModes.receipt || "Choose how the desktop handles interruptions and motion. Returning restores your previous choices.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                        Flow {width:parent.width;spacing:12
                            ActionButton {id:focusMode;text:"Focus · pause banners";onClicked:DesktopModes.choose("focus")}
                            ActionButton {id:calmMode;text:"Calm · pause banners & reduce motion";onClicked:DesktopModes.choose("calm")}
                            ActionButton {id:everyday;text:"Return previous choices";enabled:DesktopModes.canReturn;onClicked:DesktopModes.choose("everyday")}
                        }
                        Text {width:parent.width;text:"Notifications still arrive in history. These modes do not change Martin's listening or voice mode.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                    Column {width:parent.width;spacing:18;visible:tools.mode==="battery"
                        Text {width:parent.width;text:"Plan a session away from power";wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.accent}
                        Flow {width:parent.width;spacing:12
                            ActionButton {id:minuteLess;text:"− 15 min";enabled:tools.minutes>15;onClicked:tools.minutes-=15}
                            Text {height:44;verticalAlignment:Text.AlignVCenter;text:tools.minutes+" minutes";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                            ActionButton {id:minuteMore;text:"+ 15 min";enabled:tools.minutes<480;onClicked:tools.minutes+=15}
                            ActionButton {id:reserveLess;text:"− 5% reserve";enabled:tools.reserve>0;onClicked:tools.reserve-=5}
                            Text {height:44;verticalAlignment:Text.AlignVCenter;text:tools.reserve+"% reserve";font.family:Theme.ui;font.pixelSize:Theme.font(17);color:Theme.ink}
                            ActionButton {id:reserveMore;text:"+ 5% reserve";enabled:tools.reserve<50;onClicked:tools.reserve+=5}
                            ActionButton {id:calculate;text:"Calculate plan";primary:true;enabled:!tools.busy;onClicked:tools.refresh()}
                        }
                        Text {width:parent.width;text:tools.data.caveat || "Runtime needs battery energy and discharge-rate readings.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                        Repeater {model:tools.data.batteries || []
                            delegate:Text {required property var modelData;width:content.width;text:modelData.name+" · "+modelData.status+(modelData.percent!==null ? " · "+modelData.percent+"%" : "")+(modelData.health!==null ? " · "+modelData.health+"% of design capacity" : "");textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(16);color:Theme.ink}
                        }
                    }
                    Column {width:parent.width;spacing:18;visible:tools.mode==="recovery"
                        ActionButton {id:recoveryRefresh;text:"Refresh timeline";enabled:!tools.busy;onClicked:tools.refresh()}
                        Text {width:parent.width;text:tools.data.failed===null ? "User service status unavailable." : tools.data.failed && tools.data.failed.length ? "Currently failed: "+tools.data.failed.join(", ") : "No failed user services reported.";textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                        Text {width:parent.width;visible:!!tools.data.warnings && tools.data.warnings.length>0;text:(tools.data.warnings || []).join("\n");textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                        Text {width:parent.width;visible:!tools.busy && !(tools.data.rows || []).length;text:"No recorded recovery events yet.";font.family:Theme.ui;font.pixelSize:Theme.font(18);color:Theme.dim}
                        Repeater {id:events;model:tools.data.rows || []
                            delegate:Rectangle {id:event;required property var modelData;width:content.width;height:eventContent.implicitHeight+32;radius:Theme.corner("item",12);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.2)
                                Column {id:eventContent;x:16;y:16;width:parent.width-32;spacing:10
                                    Text {width:parent.width;text:event.modelData.kind+" · "+new Date(event.modelData.at*1000).toLocaleString();textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(12);color:Theme.dim}
                                    Text {width:parent.width;text:event.modelData.title;textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(20);color:Theme.ink}
                                    Text {width:parent.width;text:event.modelData.detail;textFormat:Text.PlainText;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                                    ActionButton {id:recover;visible:!!event.modelData.action;text:event.modelData.action==="fileUndo" ? "Review this file undo" : event.modelData.action==="displays" ? "Inspect display setups" : "Open agent work";onClicked:{if(event.modelData.action==="fileUndo")tools.shell.openFileUndo(event.modelData.ref);else if(event.modelData.action==="displays")tools.shell.openDisplays();else tools.shell.openWork()}}
                                }
                                function point(){const p=recover.mapToItem(null,recover.width/2,recover.height/2);return {id:modelData.id,ref:modelData.ref,action:modelData.action,x:p.x,y:p.y}}
                            }
                        }
                    }
                    Column {width:parent.width;spacing:18;visible:tools.mode==="precision"
                        Text {width:parent.width;text:"Read comfortably and inspect details";wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.accent}
                        Flow {width:parent.width;spacing:12
                            Repeater {id:scales;model:[1,1.1,1.25]
                                delegate:ActionButton {required property real modelData;text:"Text "+Math.round(modelData*100)+"%";primary:UiPreferences.textScale===modelData;onClicked:UiPreferences.setScale(modelData);function point(){const p=mapToItem(null,width/2,height/2);return {value:modelData,x:p.x,y:p.y}}}
                            }
                            ActionButton {id:motion;text:UiPreferences.reducedMotion ? "Restore motion" : "Reduce motion";onClicked:UiPreferences.setMotion(!UiPreferences.reducedMotion)}
                        }
                        Text {width:parent.width;text:UiPreferences.receipt;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                        Flow {width:parent.width;spacing:12
                            Repeater {id:zooms;model:[1,1.5,2,3]
                                delegate:ActionButton {required property real modelData;text:"Magnify "+modelData+"×";enabled:!tools.busy;onClicked:tools.request({action:"set",value:modelData});function point(){const p=mapToItem(null,width/2,height/2);return {value:modelData,x:p.x,y:p.y}}}
                            }
                            ActionButton {id:zoomReturn;text:"Return previous magnification";enabled:!!tools.data.canRestore && !tools.busy;onClicked:tools.request({action:"restore"})}
                        }
                        Text {width:parent.width;text:"Magnification follows the pointer. Escape in this view returns the previous magnification. Text and motion choices are saved; magnification is runtime only.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                    Column {width:parent.width;spacing:18;visible:tools.mode==="presentation"
                        Text {width:parent.width;text:Presentation.active ? "Presentation active" : "Make room for your presentation";wrapMode:Text.WordWrap;font.family:Theme.display;font.pixelSize:Theme.font(24);color:Theme.accent}
                        Text {width:parent.width;text:Presentation.receipt || "Temporarily hide notification banners and agent cards, and inhibit display idle while the End control is visible. Explicit locking still works.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.soft}
                        Flow {width:parent.width;spacing:12
                            Repeater {id:durations;model:[30,60,120]
                                delegate:ActionButton {required property int modelData;text:"Start · "+modelData+" min";enabled:!Presentation.active;primary:true;onClicked:Presentation.start(modelData);function point(){const p=mapToItem(null,width/2,height/2);return {minutes:modelData,x:p.x,y:p.y}}}
                            }
                            ActionButton {id:endPresentation;text:"End presentation";enabled:Presentation.active;onClicked:Presentation.stop()}
                        }
                        Text {width:parent.width;text:"App windows, microphone capture and shared screen content are unchanged. Locking, timeout or closing the shell ends Presentation mode. It is not a privacy filter for your apps.";wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(14);color:Theme.dim}
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:tools.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};tools.testGeometry={open:tools.open,mode:tools.mode,busy:tools.busy,message:tools.message,data:tools.data,desktopMode:DesktopModes.state,quiet:Notifs.quiet,motion:UiPreferences.reducedMotion,textScale:UiPreferences.textScale,presentation:Presentation.active,ready:DesktopModes.loaded && Notifs.loaded && UiPreferences.loaded,minutes:tools.minutes,focus:point(focusMode),calm:point(calmMode),everyday:point(everyday),minuteMore:point(minuteMore),calculate:point(calculate),scales:Array.from({length:scales.count},(_,i)=>scales.itemAt(i).point()),zooms:Array.from({length:zooms.count},(_,i)=>zooms.itemAt(i).point()),motionButton:point(motion),durations:Array.from({length:durations.count},(_,i)=>durations.itemAt(i).point()),events:Array.from({length:events.count},(_,i)=>events.itemAt(i).point())}}}
    }
}
