import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
const c=vm.createContext({});vm.runInContext(fs.readFileSync('os/shell/services/WindowArrange.js','utf8').replace('.pragma library',''),c);
for(const screen of [{x:-1280,y:0,width:1280,height:720},{x:1536,y:-864,width:1536,height:864}]) for(const count of [1,2,3,6,12]) {
 const positions=c.grid(count,screen);assert.equal(positions.length,count);
 for(const p of positions){assert.ok(p.at[0]>=screen.x+16&&p.at[0]+p.size[0]<=screen.x+screen.width-16);assert.ok(p.at[1]>=screen.y+46&&p.at[1]+p.size[1]<=screen.y+screen.height-90)}
 for(let i=0;i<count;i++)for(let j=0;j<i;j++){const a=positions[i],b=positions[j];assert.ok(a.at[0]+a.size[0]<=b.at[0]||b.at[0]+b.size[0]<=a.at[0]||a.at[1]+a.size[1]<=b.at[1]||b.at[1]+b.size[1]<=a.at[1])}
}
assert.equal(c.grid(100,{x:0,y:0,width:1280,height:720}).length,0);
const recorded={pid:10,workspace:{id:3},floating:true,fullscreen:0,at:[100,50],size:[400,300]};
assert.ok(c.unchanged(recorded,recorded));
for(const update of [{monitor:2},{pid:11},{workspace:{id:4}},{floating:false},{fullscreen:1},{at:[109,50]},{size:[400,310]}])assert.ok(!c.unchanged({...recorded,...update},recorded));
assert.ok(!c.unchanged(null,recorded));console.log('PASS bounded non-overlapping multi-monitor layouts and stale/closed/moved/reused/fullscreen undo guards');
// Exercise actual mission rename/close helpers with their persisted state boundary.
const source=fs.readFileSync('os/shell/services/WindowMode.qml','utf8');
function body(marker){let i=source.indexOf(marker);assert.ok(i>=0);i=source.indexOf('{',i)+1;const start=i;let depth=1;for(;depth;i++){if(source[i]==='{')depth++;if(source[i]==='}')depth--}return source.slice(start,i-1)}
const state=vm.createContext({styles:{Draft:'free',Other:'tiles'},minimized:{a:'name:Draft',b:'name:Other'},lastFocus:{Draft:{address:'a',pid:1}},arrangementUndo:{mission:'Draft'},save(){}});
vm.runInContext('function renameMission(oldName,newName){'+body('function renameMission(')+'}\nfunction forgetMission(name){'+body('function forgetMission(')+'}',state);
state.renameMission('Draft','Published');assert.equal(state.styles.Published,'free');assert.equal(state.styles.Draft,undefined);assert.equal(state.minimized.a,'name:Published');assert.equal(state.lastFocus.Published.address,'a');assert.equal(state.arrangementUndo.mission,'Published');
state.forgetMission('Published');assert.equal(state.minimized.a,'1');assert.equal(state.minimized.b,'name:Other');assert.equal(state.styles.Other,'tiles');assert.equal(state.arrangementUndo,null);console.log('PASS actual rename/close preserve or redirect window associations');
