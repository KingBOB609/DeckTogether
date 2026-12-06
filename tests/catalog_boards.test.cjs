const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const root=path.resolve(__dirname,'..','frontend','jack-ui');
function load(){
 const store=new Map(),ctx={window:{},localStorage:{getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)}};
 for(const file of ['catalog-browser.js','expansion/boards.js'])vm.runInNewContext(fs.readFileSync(path.join(root,file),'utf8'),ctx);
 return ctx.window;
}
const filters={search:'',category:'all',mode:'all',level:'all',count:'all',teams:'all',avail:'all',sort:'favorites',favoritesOnly:false};
const items=()=>[{id:'memory',name:'Memory Matching',status:'local',min:1,max:1},{id:'euchre',name:'Euchre',status:'server',category:'Trick Taking',playerCounts:[2,4],documentRules:true},{id:'golf',name:'Golf',status:'expansion',category:'Family and Kids',playerCounts:[2,3,4]},{id:'blackjack',name:'Blackjack',status:'local',category:'Casino',playerCounts:[2,3,4],documentRules:true},{id:'future',name:'Future',status:'planned',min:2,max:6}];
test('favorite order, persistence, removal and separate accounts',()=>{
 const {JACK_BROWSER:B}=load(),xs=items();B.decorate(xs);
 assert.equal(B.toggle('alice','euchre'),true);
 assert.equal(B.favorites('alice').has('euchre'),true);
 assert.equal(B.favorites('bob').size,0);
 assert.equal(B.favorites(null).size,0);
 assert.equal(B.filtered(xs,filters,B.favorites('alice'))[0].id,'euchre');
 assert.equal(B.filtered(xs,{...filters,favoritesOnly:true},B.favorites('alice')).length,1);
 assert.equal(B.toggle('alice','euchre'),false);
 assert.equal(B.filtered(xs,{...filters,favoritesOnly:true},B.favorites('alice')).length,0);
});
test('real categories, exact player counts, mode filtering and tags',()=>{
 const {JACK_BROWSER:B}=load(),xs=items();B.decorate(xs);
 assert.equal(xs[0].category,'Memory');assert.equal(B.countLabel(xs[1]),'2 / 4 players');
 assert.equal(B.filtered(xs,{...filters,count:'3'},new Set()).some(x=>x.id==='euchre'),false);
 assert.equal(B.filtered(xs,{...filters,count:'1'},new Set()).some(x=>x.id==='blackjack'),true);
 assert.equal(B.filtered(xs,{...filters,mode:'both'},new Set()).length,1);
 assert.equal(B.filtered(xs,{...filters,search:'family'},new Set())[0].id,'golf');
 assert.equal(B.tags(xs[1]).includes('Ranked'),true);
 assert.equal(B.tags(xs[4])[0],'Coming soon');
});
test('Kings Corner targets use advertised server actions only',()=>{
 const {JACK_BOARDS:B}=load(),moves=[{type:'play',card:'KS',pile:4},{type:'merge',source:1,pile:0}];
 assert.equal(B.allowed(moves,{type:'card',card:'KS'},4),moves[0]);
 assert.equal(B.allowed(moves,{type:'card',card:'KS'},0),undefined);
 assert.equal(B.allowed(moves,{type:'pile',source:1},0),moves[1]);
 assert.equal(B.allowed(moves,{type:'pile',source:2},0),undefined);
 assert.equal(B.allowed(moves,null,4),undefined);
});
