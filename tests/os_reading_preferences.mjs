import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
function body(source,marker){let i=source.indexOf(marker);assert(i>=0);i=source.indexOf('{',i)+1;const start=i;let depth=1;for(;depth;i++){if(source[i]==='{')depth++;if(source[i]==='}')depth--}return source.slice(start,i-1)}
const prefs=fs.readFileSync(new URL('../os/shell/services/UiPreferences.qml',import.meta.url),'utf8');
const c=vm.createContext({reducedMotion:false,textScale:1});vm.runInContext('function apply(value){'+body(prefs,'function apply(')+'}',c);
c.apply({reducedMotion:true,textScale:1.25});assert.equal(c.textScale,1.25);assert.equal(c.reducedMotion,true);
for(const value of [[],null,{textScale:3},{textScale:'1.25'},{reducedMotion:'true'}]){assert.throws(()=>c.apply(value));assert.equal(c.textScale,1.25);assert.equal(c.reducedMotion,true)}
c.apply({});assert.equal(c.textScale,1);assert.equal(c.reducedMotion,false);
const theme=fs.readFileSync(new URL('../os/shell/Theme.qml',import.meta.url),'utf8');
vm.runInContext('function motion(milliseconds){'+body(theme,'function motion(')+'}\nfunction timing(key,fallback){'+body(theme,'function timing(')+'}',c);
c.t={motion:{fast:0,base:220}};assert.equal(c.timing('fast',140),0);assert.equal(c.timing('slow',380),380);c.reducedMotion=true;assert.equal(c.timing('base',220),0);
console.log('PASS actual preference validation preserves valid state on malformed data; explicit zero motion and fallback timings');
