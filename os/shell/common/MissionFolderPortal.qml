pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import ".."
import "../services"
Scope {
    id:portal
    required property var shell
    property var screenModel:Quickshell.screens[0]
    property bool open:false
    property var mission:null
    property string missionName:""
    property string root:""
    property string path:""
    property var entries:[]
    property string message:""
    property string payload:""
    property bool linking:false
    property var testGeometry:({})
    readonly property bool busy:worker.running
    function show(w){testGeometry={};mission=w || Missions.current;missionName=Missions.label(mission);root=Missions.folderOf(mission);path=root;folder.text=root;entries=[];message="Link a local folder to this mission. Its files stay where they are.";open=true;if(root)request(root,false);Qt.callLater(()=>content.forceActiveFocus())}
    function request(value,link){if(busy)return;linking=link;payload=JSON.stringify({action:"list",root:link ? value : root,path:value});worker.stdinEnabled=true;worker.running=true}
    function openItem(value){if(busy)return;linking=false;payload=JSON.stringify({action:"open",root:root,path:value});worker.stdinEnabled=true;worker.running=true}
    Process {id:worker;command:["env","PYTHONPATH="+Commands.root,"python3","-m","martin.mission_portals"]
        onStarted:{write(portal.payload);stdinEnabled=false}
        stdout:StdioCollector {onStreamFinished:{try{const r=JSON.parse(text);portal.message=r.text || "";if(r.ok && r.entries){if(portal.linking){Missions.setFolder(portal.mission,r.root);portal.root=r.root}portal.path=r.path;portal.entries=r.entries;browser.contentY=0}}catch(e){portal.message="The folder response could not be read."}}}
        onExited:(exitCode,exitStatus)=>{if(exitCode!==0)portal.message="The folder worker stopped. Refresh to try again."}
    }
    PanelWindow {id:scene;screen:portal.screenModel;visible:portal.open;color:"transparent";anchors {top:true;bottom:true;left:true;right:true} exclusionMode:ExclusionMode.Ignore
        WlrLayershell.layer:WlrLayer.Overlay;WlrLayershell.namespace:"martin-mission-folder";WlrLayershell.keyboardFocus:portal.open ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
        Rectangle {anchors.fill:parent;color:Theme.bg}
        RealmBackdrop {anchors.fill:parent;opacity:.12}
        Item {id:content;anchors.fill:parent;anchors.margins:28;focus:true;Keys.onEscapePressed:portal.open=false
            Column {id:header;width:parent.width;spacing:14
                Row {width:parent.width;spacing:16
                    Text {width:parent.width-back.width-16;text:portal.missionName+" · Folder";textFormat:Text.PlainText;elide:Text.ElideRight;font.family:Theme.display;font.pixelSize:Theme.font(28);color:Theme.ink}
                    ActionButton {id:back;text:"Return";onClicked:portal.open=false}
                }
                Text {width:parent.width;text:portal.message;wrapMode:Text.WordWrap;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.soft}
                Row {width:parent.width;spacing:12;enabled:!portal.busy
                    Rectangle {width:parent.width-link.width-unlink.width-24;height:44;radius:Theme.corner("field",8);color:Theme.view;border.width:1;border.color:folder.activeFocus ? Theme.accent : Theme.a(Theme.line,.3)
                        TextInput {id:folder;anchors.fill:parent;anchors.margins:12;clip:true;font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.ink;activeFocusOnTab:true;maximumLength:4096;Accessible.name:"Mission folder path";Keys.onReturnPressed:portal.request(text,true)}
                        Text {anchors.fill:parent;anchors.margins:12;visible:!folder.text;text:"Absolute folder path";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                    }
                    ActionButton {id:link;text:"Link folder";primary:true;enabled:!!folder.text;onClicked:portal.request(folder.text,true)}
                    ActionButton {id:unlink;text:"Unlink";enabled:!!portal.root;onClicked:{Missions.setFolder(portal.mission,"");portal.root="";portal.path="";folder.text="";portal.entries=[];portal.message="Folder unlinked. Its files remain unchanged."}}
                }
                Text {width:parent.width;text:portal.path || "No folder linked";textFormat:Text.PlainText;wrapMode:Text.WrapAnywhere;font.family:Theme.mono;font.pixelSize:Theme.font(12);color:Theme.accent}
                Flow {width:parent.width;spacing:10;enabled:!portal.busy && !!portal.root
                    ActionButton {id:up;text:"Up";enabled:portal.path!==portal.root;onClicked:portal.request(portal.path.slice(0,portal.path.lastIndexOf('/')) || '/',false)}
                    ActionButton {id:refresh;text:"Refresh";onClicked:portal.request(portal.path,false)}
                    ActionButton {id:openFolder;text:"Open folder app";onClicked:portal.openItem(portal.path)}
                }
            }
            Flickable {id:browser;anchors {left:parent.left;right:parent.right;top:header.bottom;topMargin:20;bottom:parent.bottom} contentHeight:list.implicitHeight;clip:true;boundsBehavior:Flickable.StopAtBounds
                Controls.ScrollBar.vertical:SurfaceScrollBar {}
                Column {id:list;width:browser.width-12;spacing:10
                    Text {visible:portal.entries.length===0 && !!portal.root;text:"No entries shown. Refresh after reconnecting unavailable storage.";font.family:Theme.ui;font.pixelSize:Theme.font(13);color:Theme.dim}
                    Repeater {id:items;model:portal.entries
                        delegate:Rectangle {id:row;required property var modelData;width:list.width;height:70;radius:Theme.corner("item",10);color:Theme.surface;border.width:1;border.color:Theme.a(Theme.line,.2)
                            Column {x:16;y:12;width:parent.width-action.width-48;spacing:6
                                Text {width:parent.width;text:row.modelData.name;textFormat:Text.PlainText;elide:Text.ElideRight;font.family:Theme.ui;font.pixelSize:Theme.font(15);color:Theme.ink}
                                Text {text:row.modelData.kind+(row.modelData.hidden ? " · hidden" : "");font.family:Theme.ui;font.pixelSize:Theme.font(11);color:Theme.dim}
                            }
                            ActionButton {id:action;anchors.right:parent.right;anchors.rightMargin:12;anchors.verticalCenter:parent.verticalCenter;text:row.modelData.kind==="folder" ? "Browse" : "Open";enabled:!portal.busy && row.modelData.kind!=="unavailable";onClicked:row.modelData.kind==="folder" ? portal.request(row.modelData.path,false) : portal.openItem(row.modelData.path)}
                            function point(){const p=action.mapToItem(null,action.width/2,action.height/2);return {path:modelData.path,kind:modelData.kind,x:p.x,y:p.y}}
                        }
                    }
                }
            }
        }
        Timer {interval:150;repeat:true;running:portal.open && Quickshell.env("MARTIN_OS_TEST")==="1";onTriggered:{const point=c=>{const p=c.mapToItem(null,c.width/2,c.height/2);return {x:p.x,y:p.y}};portal.testGeometry={open:portal.open,busy:portal.busy,root:portal.root,path:portal.path,mission:portal.missionName,message:portal.message,folder:point(folder),link:point(link),unlink:point(unlink),up:point(up),refresh:point(refresh),openFolder:point(openFolder),entries:Array.from({length:items.count},(_,i)=>items.itemAt(i).point())}}}
    }
}
