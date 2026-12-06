/* Authenticated archives and public-table watching. Never join as a player. */
(()=>{'use strict';
const el=(t,s,c)=>{const e=document.createElement(t);if(s!==undefined)e.textContent=s;if(c)e.className=c;return e};
const b=(s,f)=>{const x=el('button',s,'jack-secondary');x.type='button';x.onclick=f;return x};
const box=(tag,children,c)=>{const e=el(tag,undefined,c);e.append(...children);return e};
const base=()=> (window.DECK_API||'').replace(/\/$/,'');
async function req(path,post=false){const r=await fetch(base()+path,{credentials:'same-origin',method:post?'POST':'GET',cache:'no-store'});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Request failed');return d}
const face=c=>el('span',typeof c==='string'?c.replace('T','10').replace('S','♠').replace('H','♥').replace('D','♦').replace('C','♣'):'—','jack-watch-card'+(/[HD]/.test(c||'')?' red':''));
function publicBoard(s,names){
 const board=el('div',undefined,'jack-watch-board');board.append(el('p','Round '+s.round+' · '+s.phase+(s.turn!=null?' · '+(names[s.turn]||'Seat '+(s.turn+1))+' to act':'')));
 board.append(box('div',names.map((name,i)=>box('div',[el('strong',name),el('p',(s.counts[i]??0)+' cards · '+(s.points[i]??0)+' points')],'jack-watch-seat')),'jack-watch-seats'));
 const cards=[];for(const pair of s.table||[])if(Array.isArray(pair)&&pair.length===2&&typeof pair[1]==='string')cards.push(box('div',[face(pair[1]),el('small',names[pair[0]]||'Seat '+(pair[0]+1))],'jack-watch-play'));
 for(const c of s.community||[])cards.push(face(c));if(s.discard)cards.push(box('div',[face(s.discard),el('small','Discard')],'jack-watch-play'));if(s.prize)cards.push(box('div',[face(s.prize),el('small','Visible prize')],'jack-watch-play'));
 if(cards.length)board.append(box('div',cards,'jack-watch-cards'));if(s.trump)board.append(el('p','Trump: '+s.trump));if(s.finished)board.append(el('strong','Match finished'));return board;
}
let generation=0,timer=null;
function render(page,account,login){
 const id=++generation;clearTimeout(timer);page.replaceChildren(el('h1','Watch & Replays'),el('p','Watch public casual tables or review completed online matches. Private cards, chat and ranked tables are excluded.'));
 if(!account){page.append(b('Sign in',login));return}
 const code=el('input');code.placeholder='Six-character table code';code.maxLength=6;code.setAttribute('aria-label','Public table code');
 const live=el('section',undefined,'panel');const history=el('section',undefined,'panel');
 function stop(){clearTimeout(timer);timer=null;live.replaceChildren(el('p','Not watching.'))}
 let watchId=0;
 function watch(){const value=code.value.trim().toUpperCase();if(!/^[A-Z0-9]{6}$/.test(value)){live.replaceChildren(el('p','Enter a valid table code.'));return}const token=++watchId;clearTimeout(timer);
 async function poll(){if(id!==generation||token!==watchId||page.hidden)return;try{const d=await req('/api/jack/spectate/'+encodeURIComponent(value));if(id!==generation||token!==watchId||page.hidden)return;live.replaceChildren(el('h2',d.game+' · Watching'),publicBoard(d.state,d.players));if(!d.state.finished)timer=setTimeout(poll,2500)}catch(e){if(id===generation&&token===watchId)live.replaceChildren(el('p',e.message))}}poll()}
 page.append(box('div',[code,b('Watch public table',watch),b('Stop watching',()=>{watchId++;stop()})],'jack-tools'),live,history);
 async function list(){history.replaceChildren(el('h2','Saved online replays'));try{const d=await req('/api/jack/replays');if(id!==generation||page.hidden)return;if(!d.replays.length)history.append(el('p','No server replays yet. Finish an online match.'));for(const r of d.replays)history.append(box('div',[el('span',r.game+' · '+new Date(r.finished_at*1000).toLocaleString()),b('Review',()=>open(r))],'jack-row'))}catch(e){history.append(el('p',e.message))}}
 async function open(r){try{const d=await req('/api/jack/replays/'+encodeURIComponent(r.id));if(id!==generation||page.hidden)return;const frames=d.frames||d.events||[],names=d.players||[];let step=0;
 function draw(){history.replaceChildren(el('h2',r.game+' replay'),b('Back to replay list',list));if(d.truncated)history.append(el('p','Replay reached the recording limit; final state is saved.'));const prev=b('Previous',()=>{step--;draw()}),next=b('Next',()=>{step++;draw()});prev.disabled=step===0;next.disabled=step>=frames.length-1;history.append(box('div',[prev,el('span',frames.length?(step+1)+' / '+frames.length:'No recorded steps'),next],'jack-tools'));const f=frames[step];if(d.frames&&f){history.append(el('p',(f.seat!=null?(names[f.seat]||'Seat '+(f.seat+1))+': ':'')+(f.action||'Initial state')),publicBoard(f,names))}else if(f){history.append(el('p',f.text||f.kind));const table=[];for(const ev of frames.slice(0,step+1)){if(ev.kind==='deal'||ev.kind==='trick')table.length=0;else if(ev.kind==='play')table.push([ev.seat,ev.card])}if(table.length)history.append(box('div',table.map(([i,c])=>box('div',[face(c),el('small',names[i]||'Seat '+(i+1))],'jack-watch-play')),'jack-watch-cards'))}if(d.final&&step>=frames.length-1)history.append(publicBoard(d.final,names))}draw()}catch(e){history.append(el('p',e.message))}}
 list();
}
async function receipts(page,account){if(!account)return;const section=box('section',[el('h2','Account certificates'),el('p','Loading saved Solana receipts…')],'panel');page.append(section);try{const d=await req('/api/achievements/receipts');if(!section.isConnected)return;section.replaceChildren(el('h2','Account certificates'));if(!d.receipts.length)section.append(el('p','No new server-stored receipts yet. Older browser certificates remain above.'));for(const r of d.receipts){const a=el('a','Solana Explorer');a.href='https://explorer.solana.com/tx/'+encodeURIComponent(r.signature)+'?cluster=devnet';a.target='_blank';a.rel='noopener noreferrer';const status=el('span',r.status);const row=box('div',[el('strong',(r.badges||[]).join(' · ')),status,a],'jack-row');if(r.status==='pending')row.append(b('Refresh status',async()=>{try{const x=await req('/api/achievements/receipts/status?match_id='+encodeURIComponent(r.match_id),true);status.textContent=x.status}catch(e){status.textContent=e.message}}));section.append(row)}}catch(e){section.replaceChildren(el('h2','Account certificates'),el('p',e.message))}}
window.JACK_ARCHIVE={render,receipts};
})();
