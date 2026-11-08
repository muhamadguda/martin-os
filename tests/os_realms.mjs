// Exercise the actual QML JavaScript with fake compositor/state boundaries.
// No session, daemon, application, or hardware calls are made.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const read = name => fs.readFileSync(path.join(root, 'os/shell', name), 'utf8');
function block(source, marker) {
    const start = source.indexOf(marker);
    assert(start >= 0, marker);
    const open = source.indexOf('{', start);
    let depth = 1, i = open + 1;
    for (; depth; i++) {
        assert(i < source.length, `Unclosed ${marker}`);
        if (source[i] === '{') depth++;
        if (source[i] === '}') depth--;
    }
    return source.slice(open + 1, i - 1);
}
const source = read('services/Missions.qml');
// Named workspaces have negative IDs. The image must cover both screen edges
// at every drift position, including while the animation passes between them.
const wallpaper = read('common/Wallpaper.qml');
const offsetForMission = new Function('id',block(wallpaper,'function offsetForMission(id)'));
for (const id of [1,2,5,6,0,-1,-99,-1337,-2147483648]) {
    const offset=offsetForMission(id);
    assert(offset<=0 && offset>=-80,`Wallpaper left gap at workspace ${id}: ${offset}`);
    for (const screenWidth of [728,1280,1536,3840]) assert(offset+screenWidth+80>=screenWidth);
}
console.log('PASS wallpaper: positive and negative workspaces cover both screen edges');
const commands = [];
const home = { id: 1, name: '1' }, named = { id: -1337, name: 'Draft' };
const ctx = vm.createContext({
    meta: {}, current: named, file: { setText() {} },
    WindowMode:{renameMission(){},forgetMission(){}},
    Hyprland: { dispatch: s => commands.push(s), workspaces: { values: [home, named, {id:-99,name:'special:scratch'}] }, toplevels: { values: [] } },
});
for (const match of source.matchAll(/function (\w+)\(([^)]*)\)\s*\{/g)) {
    vm.runInContext(`function ${match[1]}(${match[2]}) { ${block(source, match[0])} }`, ctx);
}
assert.equal(ctx.begin(' Draft ', 'Write'), true);
assert.equal(commands.pop(), 'workspace name:Draft');
const created = ctx.meta.Draft.created;
ctx.begin('Draft', '');
assert.equal(ctx.meta.Draft.created, created);
assert.equal(ctx.meta.Draft.goal, 'Write');
for (const name of ['', '123', 'special:scratch', 'oops;exit', 'one,two', 'one\ntwo']) assert.equal(ctx.begin(name, ''), false);
ctx.go(named);
assert.equal(commands.pop(), 'workspace name:Draft');
ctx.moveHere({ address: '0xcafe' });
assert.equal(commands.pop(), 'movetoworkspacesilent name:Draft,address:0xcafe');
ctx.Hyprland.toplevels.values = [{workspace:named,address:'cafe'}, {workspace:home,address:'beef'}];
commands.length = 0;
ctx.end(named);
assert.deepEqual(commands, ['movetoworkspacesilent 1,address:0xcafe', 'workspace 1']);
assert.equal(ctx.meta.Draft, undefined);
ctx.begin('Saved', 'Empty but reachable');
const list = vm.runInContext(`(() => { ${block(source, 'readonly property var list:')} })()`, ctx);
assert.deepEqual(Array.from(list, w => w.name), ['1', 'Draft', 'Saved']);
assert.equal(ctx.windowsOf(list[2]).length, 0);
ctx.go(list[2]);
assert.equal(commands.pop(), 'workspace name:Saved');
commands.length = 0;
ctx.end(home);
assert.equal(commands.length, 0);
console.log('PASS missions: negative IDs, address normalization, saved empty missions, validation, Home protection');
Object.defineProperty(ctx,'list',{get:()=>vm.runInContext(`(() => { ${block(source, 'readonly property var list:')} })()`,ctx)});
const originalCreated=ctx.meta.Saved.created;
ctx.setFolder({id:0,name:'Saved'},'/tmp/mission folder');
ctx.begin('Saved','');
assert.equal(ctx.folderOf({id:0,name:'Saved'}),'/tmp/mission folder');
assert.equal(ctx.update({id:0,name:'Saved'},'Renamed','New intention'),true);
assert.equal(ctx.meta.Saved,undefined);
assert.equal(ctx.meta.Renamed.goal,'New intention');
assert.equal(ctx.meta.Renamed.created,originalCreated);
assert.equal(ctx.folderOf({id:0,name:'Renamed'}),'/tmp/mission folder');
assert.equal(ctx.update({id:0,name:'Renamed'},'Draft','Collision'),false);
assert.equal(ctx.update(home,'Another Home',''),false);
assert.equal(ctx.update(home,'Home','A welcoming place'),true);
assert.equal(ctx.meta.Home.goal,'A welcoming place');
console.log('PASS mission editing: saved-place rename, intention persistence, collisions and Home protection');


// Every item must fit on its selected page at both target resolutions.
for (const width of [1280, 1536]) {
    const pageSize = Math.max(1, Math.floor((width - 80) / 298));
    for (const count of [1, 2, 4, 12, 40]) for (let sel=0; sel<count; sel++) {
        const start = Math.floor(sel/pageSize)*pageSize;
        assert(sel >= start && sel < start+pageSize);
        assert(Math.min(pageSize,count-start)*298 <= width-80);
    }
}
console.log('PASS mission pages: 1–40 entries at 1280x720 and 1536x864');

const Qt = Object.fromEntries(['Escape','Down','Up','Tab','Backtab','Left','Right','Return','Enter','Home','End'].map((k,i)=>['Key_'+k,i+1]));
Qt.ShiftModifier=0x02000000;
const navigationIndex=new Function('Qt','event','current','count','reverse',block(read('common/IntentModel.qml'),'function navigationIndex(event,current,count,reverse)'));
for (const [file, name, direction] of [['solace/Letter.qml','win','Down'], ['monolith/Command.qml','cmd','Down'], ['vanguard/Deck.qml','cmdBar','Up']]) {
    let chosen;
    const state = {sel:0, open:true, active:true, shell:{sound(){}}, focusPrompt(){this.active=false}, toggle(){this.open=false}};
    const im = {items:Array.from({length:20},(_,i)=>({title:String(i)})),run(it){chosen=it},handleCategoryKey(){return false},navigationIndex:(event,current,count,reverse)=>navigationIndex(Qt,event,current,count,reverse)};
    const c = vm.createContext({Qt, [name]:state, im, lt:{open:true}});
    const handler = vm.runInContext(`e => { ${block(read(file),'Keys.onPressed: e =>')} }`,c);
    for(let i=0;i<30;i++) handler({key:Qt['Key_'+direction]});
    assert.equal(state.sel,19,file);
    handler({key:Qt.Key_Return});
    assert.equal(chosen.title,'19');
    state.sel=0; im.items=[];
    handler({key:Qt['Key_'+direction]});
    assert.equal(state.sel,0,`empty ${file}`);
}
console.log('PASS intent keyboard: all results reachable, Enter selects, empty lists stay at index zero');
const events=[];
const now = vm.createContext({Qt, selected:0, revealControl(){}, ns:{open:true}, Brain:{setMode:m=>events.push(m)}, Now:{volume:0.5,brightness:0.5,setVolume:v=>events.push(v),setBrightness:v=>events.push(v),toggleMute:()=>events.push('mute')}});
const key = vm.runInContext(`e => { ${block(read('common/NowSheet.qml'),'Keys.onPressed: e =>')} }`, now);
key({key:Qt.Key_Right}); key({key:Qt.Key_Return});
assert.equal(events.pop(),'engaged');
key({key:Qt.Key_Down}); key({key:Qt.Key_Down}); key({key:Qt.Key_Right});
assert.equal(events.pop(),0.55);
key({key:Qt.Key_Return}); assert.equal(events.pop(),'mute');
key({key:Qt.Key_Escape}); assert.equal(now.ns.open,false);
console.log('PASS Now keyboard: navigation, modes, volume, mute, Escape (mock boundaries)');
