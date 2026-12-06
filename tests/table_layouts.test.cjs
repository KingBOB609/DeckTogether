const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
class Node {
 constructor(tag){this.tagName=tag;this.children=[];this.dataset={};this.attributes={};this.style={setProperty(){}};this.disabled=false;this.textContent=''}
 append(...nodes){this.children.push(...nodes)}
 replaceChildren(...nodes){this.children=nodes}
 setAttribute(k,v){this.attributes[k]=v}
 get childNodes(){return this.children}
}
const root=path.resolve(__dirname,'..','frontend','jack-ui','expansion');
function load(){const ctx={window:{},document:{createElement:t=>new Node(t)}};for(const f of ['boards.js','tables.js'])vm.runInNewContext(fs.readFileSync(path.join(root,f),'utf8'),ctx);return ctx.window}
const card=c=>{const n=new Node('card');n.textContent=c;return n};
const format=v=>{const n=new Node('format');n.textContent=JSON.stringify(v);return n};
function walk(n){return [n,...n.children.flatMap(walk)]}
const fixture=(kind,extra={},actions=[],table=[])=>({kind,seat:0,players:[{name:'Alice'},{name:'Bob'}],game:{extra,actions,table,stock:20,discard:'7H',hand:['KS'],counts:[1,13],phase:'play'}});
test('solitaire stock and foundation submit the exact advertised actions',()=>{
 const T=load().JACK_TABLES,draw={type:'draw',label:'Draw'},move={type:'foundation',source:0,slot:0,label:'Ace to foundation'},chosen=[];
 const d=fixture('solitaire',{Tableau:[['AS'],[],[],[],[],[],[]],Foundations:{S:[],H:[],D:[],C:[]},Waste:['2C','3H','4S'],'Waste size':3},[draw,move]);
 let r=T.render(d,card,format,null,s=>chosen.push(s),a=>chosen.push(a));
 walk(r.board).find(n=>n.attributes['aria-label']==='Stock, 20 remaining').onclick();assert.equal(chosen[0],draw);
 walk(r.board).find(n=>n.attributes['aria-label']==='Column 1 card 1').onclick();assert.equal(chosen[1].source,0);
 r=T.render(d,card,format,chosen[1],()=>{},a=>chosen.push(a));
 walk(r.board).find(n=>n.attributes['aria-label']==='Foundation ♠').onclick();assert.equal(chosen[2],move);
 assert.equal(walk(r.board).find(n=>n.attributes['aria-label']==='Foundation ♥').disabled,true);
});
test('memory hidden card and legal flip',()=>{
 const T=load().JACK_TABLES,move={type:'flip',slot:2,label:'Flip'},sent=[];
 const r=T.render(fixture('memory',{'Memory grid':['?','AS','?']},[move]),card,format,null,()=>{},a=>sent.push(a));
 const nodes=walk(r.board);assert.equal(nodes.find(n=>n.attributes['aria-label']==='Card 1').disabled,true);
 nodes.find(n=>n.attributes['aria-label']==='Card 3').onclick();assert.equal(sent[0],move);
});
test('all registered layout families render with a representative public state',()=>{
 const T=load().JACK_TABLES;
 const games=['spades','hearts','euchre','hog-it-pig-it','copa','rat','screw-your-neighbor','german-whist','ride-the-bus','texas-holdem','crazy-eights','golf','president','blackjack','cheat','go-fish','war','speed','kings-corner','thirty-one','phase-10','old-maid','solitaire','spoons','nertz','gin-rummy','canasta','pitch','durak','egyptian-rat-slap','memory','slap-jack','beggar-my-neighbor','bridge','omaha','rummy','pinochle','500','cribbage','oh-hell','piquet','whist','tichu','big-two','ninety-nine','aces-up','scopa','palace','trash'];
 for(const kind of games){const d=fixture(kind);const r=T.render(d,card,format,null,()=>{},()=>{});assert.ok(r.board,kind)}
});
test('opponent hands use card backs only',()=>{
 const T=load().JACK_TABLES,d=fixture('spades'),players=new Node('div');players.append(new Node('seat'),new Node('seat'));
 const r=T.seated(d,players,new Node('board'),card),cards=walk(r).filter(n=>n.tagName==='card');assert.equal(cards.length,5);assert.ok(cards.every(n=>n.textContent==='?'));
});
test('normal menu has no document-rule mode',()=>{
 const s=fs.readFileSync(path.join(root,'..','shell.js'),'utf8');
 assert.ok(!s.includes('Play document-rule version'));
 for(const name of ['Ranked Match','Casual Match','Create Table','Join Table','Bot practice','Tutorial Mode'])assert.ok(s.includes(name));
});
