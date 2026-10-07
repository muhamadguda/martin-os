import fs from 'node:fs';import vm from 'node:vm';import assert from 'node:assert/strict';
const source=fs.readFileSync('os/shell/common/WindowState.qml','utf8');
function body(marker){let i=source.indexOf(marker);assert.ok(i>=0);i=source.indexOf('{',i)+1;const start=i;let depth=1;for(;depth;i++){if(source[i]==='{')depth++;if(source[i]==='}')depth--}return source.slice(start,i-1)}
const a={address:'a'},b={address:'b'},c={address:'c'};
const world={windows:[a,b,c],liveOrder:[a,b,c],selected:2,selectedAddress:'address:c',open:true,cycling:false,frozenOrder:[],testGeometry:{}};
const scheduled=[];const context=vm.createContext({...world,world,Missions:{address:w=>'address:'+w.address},Qt:{callLater:fn=>scheduled.push(fn)}});
const reconcile=vm.runInContext('()=>{'+body('onWindowsChanged:')+'}',context);
context.windows=[b,c];reconcile();assert.equal(context.selected,1);assert.equal(context.selectedAddress,'address:c');
context.windows=[b];reconcile();assert.equal(context.selected,0);assert.equal(context.selectedAddress,'address:b');
context.windows=[];reconcile();assert.equal(context.selected,0);assert.equal(context.selectedAddress,'');
const opened=vm.runInContext('()=>{'+body('function onOpenChanged()')+'}',context);
opened();assert.equal(world.selectedAddress,'');assert.equal(world.frozenOrder.join(','),'address:a,address:b,address:c');scheduled.shift()();assert.equal(world.selected,0);assert.equal(world.selectedAddress,'address:a');
world.selected=2;opened();world.cycling=true;scheduled.shift()();assert.equal(world.selected,2,'Deferred overview reset must not interrupt cycling');
world.open=false;opened();assert.equal(world.cycling,false);assert.equal(world.frozenOrder.length,0);
console.log('PASS actual selection reconciliation, closed-window fallback, deferred opening and cycle-safe reset');
