const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const source=fs.readFileSync(path.join(__dirname,'..','frontend','jack-ui','audio.js'),'utf8');
function setup({fail=false,settings={}}={}){
 const calls=[],voices=[],audio=[];
 const speech={speak:u=>voices.push(u),pause(){this.paused=true},resume(){this.paused=false},cancel(){this.canceled=true}};
 const window={speechSynthesis:speech,SpeechSynthesisUtterance:function(t){this.text=t},addEventListener(){}};
 class Node{constructor(){this.children=[];this.disabled=false;this.textContent=''} append(...n){this.children.push(...n)} after(n){this.wrapper=n} setAttribute(){}}
 class Audio{constructor(){audio.push(this)}play(){this.paused=false;return Promise.resolve()}pause(){this.paused=true}removeAttribute(){}}
 class Abort{constructor(){this.signal={}}abort(){this.signal.aborted=true}}
 const ctx={window,document:{getElementById:()=>null,createElement:()=>new Node(),addEventListener(){}},localStorage:{getItem:()=>JSON.stringify(settings)},session:null,narrate:()=>{},audio:null,API:'',AbortController:Abort,URL:{createObjectURL:()=> 'blob:test',revokeObjectURL(){}},Audio,SpeechSynthesisUtterance:window.SpeechSynthesisUtterance,fetch:async(url,opts)=>{calls.push([url,JSON.parse(opts.body)]);return fail?{ok:false,json:async()=>({detail:'Unavailable'})}:{ok:true,headers:{get:()=>'-1'},blob:async()=>({})}}};
 vm.runInNewContext(source,ctx);
 const play=new Node();
 const state={code:'ABC123',game:{events:['Seat 1 played a card.','Seat 2 won the trick.'],event_total:8}};
 window.JACK_AUDIO.attachExpansion(play,()=>state);
 return {api:window.JACK_AUDIO,play,controls:play.wrapper.children,calls,voices,audio,speech,state,settings};
}
const flush=async()=>{for(let i=0;i<12;i++)await Promise.resolve()};
test('expansion voice sends event range, then pause/resume/stop',async()=>{
 const x=setup();x.play.onclick();await flush();
 assert.equal(x.calls.length,1);assert.equal(x.calls[0][0],'/api/expansion/voice');
 assert.equal(JSON.stringify(x.calls[0][1]),JSON.stringify({code:'ABC123',first:7,last:8,offset:0}));
 assert.equal(x.audio.length,1);assert.equal(x.controls[3].textContent,'Playing · ElevenLabs');
 x.controls[1].onclick();assert.equal(x.audio[0].paused,true);assert.equal(x.controls[1].textContent,'Resume');
 x.controls[1].onclick();assert.equal(x.audio[0].paused,false);
 x.controls[2].onclick();assert.equal(x.audio[0].paused,true);assert.equal(x.play.disabled,false);
});
test('ElevenLabs failure has labeled device fallback, no new server request',async()=>{
 const x=setup({fail:true});x.api.readExpansion(x.state,1);await flush();
 assert.equal(x.calls[0][1].first,8);assert.equal(x.voices[0].text,'Seat 2 won the trick.');
 assert.ok(x.controls[3].textContent.includes('Device voice'));
 x.controls[1].onclick();assert.equal(x.speech.paused,true);
 x.controls[1].onclick();assert.equal(x.speech.paused,false);
 x.api.stopExpansion();assert.equal(x.speech.canceled,true);assert.equal(x.calls.length,1);
});
test('muted settings block voice requests and automatic narration does not interrupt manual playback',async()=>{
 const x=setup({settings:{muteVoice:true}});x.play.onclick();await flush();assert.equal(x.calls.length,0);assert.ok(x.controls[3].textContent.includes('muted'));
 const y=setup();y.play.onclick();await flush();y.api.readExpansion(y.state,1,true);await flush();assert.equal(y.calls.length,1);
});
