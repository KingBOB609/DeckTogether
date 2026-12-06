/* Ranked UI: ratings and results are supplied only by the authenticated server. */
(()=>{'use strict';
const names={spades:'Spades',euchre:'Euchre',hearts:'Hearts',cheat:'BS / Cheat'};
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const box=(tag,children,cls)=>{const e=el(tag,undefined,cls);e.append(...children);return e};
const button=(label,fn)=>{const b=el('button',label,'jack-secondary');b.type='button';b.onclick=fn;return b};
const panel=(title,...items)=>box('section',[el('h2',title),...items],'panel jack-rank-panel');
const label={win:'Win',loss:'Loss',draw:'Draw',forfeit:'Forfeit',no_contest:'No contest',active:'In progress'};
const reason={left_table:'Player left',disconnect_timeout:'Reconnect window expired',turn_timeout:'Turn timer expired',server_restart:'Server restarted'};
const delta=n=>n>0?'+'+n:String(n);
let game='spades',generation=0;
const table=(headers,rows)=>box('div',[box('table',[box('thead',[box('tr',headers.map(s=>el('th',s)))]),box('tbody',rows.map(r=>box('tr',r.map(x=>el('td',String(x))))))])],'jack-rank-scroll');
async function render(page,account,login,join){
 const gen=++generation;
 page.replaceChildren(box('div',[el('h1','Ranked & Leaderboards'),el('p','Compete with four human players. Ratings are separate for each game; practice and casual matches never change them.')],'jack-pagehead'));
 if(!account){page.append(panel('Sign in to compete',el('p','Ranked matchmaking and personal history require an account.'),button('Sign in / Create account',login)));return}
 const select=el('select');select.setAttribute('aria-label','Ranked game');
 for(const [id,name] of Object.entries(names)){const option=el('option',name);option.value=id;select.append(option)}
 select.value=game;select.onchange=()=>{game=select.value;render(page,account,login,join)};
 const find=button('Find ranked match',()=>join(game));find.disabled=!navigator.onLine;
 page.append(box('div',[select,find,button('Refresh',()=>render(page,account,login,join))],'jack-tools'));
 const content=el('div');content.setAttribute('aria-live','polite');content.append(el('p','Loading ranked records…'));page.append(content);
 try{
  const r=await fetch((window.DECK_API||'').replace(/\/$/,'')+'/api/jack/ranked?game='+encodeURIComponent(game),{credentials:'same-origin'});
  const d=await r.json();if(!r.ok)throw Error(d.detail||'Ranked records unavailable');
  if(gen!==generation||page.hidden||sessionStorage.getItem('jackAccountId')!==account.id)return;
  const own=d.ratings.find(x=>x.game===game);
  const cards=box('div',d.ratings.map(x=>panel(names[x.game],el('div',x.rank,'jack-rank-tier'),el('strong',x.rating+' RP','jack-rank-number'),el('p',x.played+' rated matches · '+x.won+' wins · '+x.forfeits+' forfeits','jack-section-note'))),'jack-rank-grid');
  const board=panel(names[game]+' — Global top 100',el('p','Only accounts with at least one rated result appear here.','jack-section-note'),d.leaderboard.length?table(['#','Player','Rank','Rating','W','L','D','Forfeits'],d.leaderboard.map(x=>[x.position,x.name,x.rank,x.rating,x.won,x.lost,x.draws,x.forfeits])):el('p','No rated results yet. Be the first to compete.'));
  const past=panel('Your competitive match history',el('p','The server keeps the last 30 displayed matches per game, including no-contests and interruptions.','jack-section-note'));
  for(const m of d.history){
   const row=box('details',[el('summary',new Date(m.started*1000).toLocaleString()+' · '+(label[m.outcome]||m.outcome)+' · '+delta(m.delta)+' RP'),el('p',(reason[m.reason]||m.status)+' · Your rating: '+m.before+' → '+m.after+' · Disconnects: '+m.disconnects),table(['Player','Result','Before','After','Change'],m.players.map(p=>[p.name,label[p.outcome]||p.outcome,p.before,p.after,delta(p.delta)]))],'jack-rank-history');
   if(m.scores?.length)row.append(el('p','Final / interruption scores by seat: '+m.scores.join(' · '),'jack-section-note'));past.append(row);
  }
  if(!d.history.length)past.append(el('p','No ranked matches recorded for this game.'));
  content.replaceChildren(cards,panel('Your '+names[game]+' record',el('p',own.rating+' RP · '+own.rank+' · '+own.won+' wins / '+own.lost+' losses / '+own.draws+' draws'),el('p','Ranked uses full matches, 60-second turns and a two-minute disconnect window. Leaving or timing out forfeits 32 RP (minimum rating 0); other players receive no contest. Server restarts do not change ratings.','jack-section-note')),board,past);
 }catch(e){if(gen===generation&&!page.hidden)content.replaceChildren(panel('Ranked records unavailable',el('p',e.message),button('Retry',()=>render(page,account,login,join))))}
}
function room(state){
 const status=document.getElementById('status'), start=document.getElementById('start');
 document.getElementById('jack-ranked-result')?.remove();
 if(!state?.ranked)return;
 const count=state.players.filter(p=>p?.online&&!p.bot).length;
 if(!state.game){
  status.textContent='Ranked matchmaking · '+count+' / 4 connected players. The match starts automatically.';
  start.hidden=count!==4;start.textContent='Retry ranked start';
 }else if(state.rank_paused){
  status.textContent='Ranked match paused — waiting for a player to reconnect (up to 2 minutes).';
  for(const e of document.querySelectorAll('#hand button,#moveActions button'))e.disabled=true;
 }else if(state.game.finished){
  const result=state.ranked_result||[];
  if(!result.length){status.textContent='Ranked match finished — saving ratings…';return}
  const own=result.find(x=>x.seat===state.seat);
  status.textContent='Ranked result: '+(label[own?.outcome]||'Complete')+' · '+delta(own?.delta||0)+' RP';
  const details=panel('Ranked results',el('p',reason[state.rank_reason]||'Ratings saved on the server.'),table(['Player','Result','Rating change','New rating'],result.map(x=>[x.name,label[x.outcome]||x.outcome,delta(x.delta),x.after])));
  details.id='jack-ranked-result';status.after(details);
 }
}
window.JACK_RANKED={render,room,invalidate:()=>{generation++}};
})();
