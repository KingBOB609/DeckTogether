/* Game-specific playing surfaces. Only server-advertised actions can be submitted.
   No hidden cards are inferred or fetched. */
(()=>{'use strict';
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const box=(tag,children,cls)=>{const e=el(tag,undefined,cls);e.append(...children);return e};
const isCard=c=>typeof c==='string'&&(/^[2-9TJQKA][SHDC]\d?$|^[RBYG]\d{2}\d$|^[WX]\d$/.test(c)||['?','M','G','P','Z'].includes(c));
const suits={S:'♠',H:'♥',D:'♦',C:'♣'};
const find=(actions,type,fields={})=>actions.find(a=>a.type===type&&Object.entries(fields).every(([k,v])=>a[k]===v));
const same=(s,fields)=>s&&Object.entries(fields).every(([k,v])=>s[k]===v);
const pileTop=p=>Array.isArray(p)?p.at(-1):p;
const panel=(title,children,cls='')=>box('section',[el('strong',title,'jt-label'),...children],'jt-zone '+cls);
function target(label,contents,action,click,selected=false){
 const b=el('button',undefined,'jt-target'+(action?' legal':'')+(selected?' selected':''));b.type='button';b.disabled=!action&&!click;b.setAttribute('aria-label',label);b.setAttribute('aria-pressed',String(selected));b.append(...contents);if(action)b.onclick=action;else if(click)b.onclick=click;return b;
}
function render(d,card,format,selected,choose,act){
 const g=d.game,e=g.extra||{},actions=g.actions||[],kind=d.kind,used=new Set(),handled=new Set();
 const get=(k,fallback)=>{used.add(k);return e[k]??fallback};
 const hit=(t,f={})=>find(actions,t,f);
 const actionButton=(label,contents,a,select,marked=false)=>{if(a)handled.add(a);return target(label,contents,a?()=>act(a):null,select,marked)};
 const group=(label,cs)=>panel(label,[box('div',(cs||[]).map(c=>isCard(c)?card(c):el('span',String(c))),'jt-cards')]);
 const stock=(a=hit('draw')||hit('recycle'),count=g.stock)=>actionButton('Stock, '+count+' remaining',[card(count?'?':'—'),el('small','Stock · '+count)],a);
 const discard=()=>actionButton('Discard pile',[card(g.discard||'—'),el('small','Discard')],hit('take'));
 const board=el('div',undefined,'jack-expansion-felt jt-board');
 const result=(hint='',chooseCard=false)=>({board,used:[...used],handled:a=>handled.has(a),hint,chooseCard});
 const add=(...x)=>board.append(...x);
 const selectCard=(fields)=>()=>choose(same(selected,fields)?null:fields);
 const top=(c)=>card(c||'—');
 const cardRow=cs=>box('div',cs.map(c=>card(c)),'jt-cards');
 const all=(types)=>actions.filter(a=>types.includes(a.type));
 function slot(label,c,a,sel,marked=false){return actionButton(label,[top(c),el('small',label)],a,sel,marked)}
 if(kind==='kings-corner'){
  const k=window.JACK_BOARDS.kings(d,card,selected,choose,act);
  return {board:k,used:['Cross piles (1–4), corners (5–8)'],chooseCard:true,handled:a=>['play','merge','draw'].includes(a.type),hint:'Select a card or a pile, then a highlighted destination. Draw from the center stock.'};
 }
 if(kind==='solitaire'){
  const cols=get('Tableau',[]),found=get('Foundations',{}),waste=get('Waste',[]),wsize=get('Waste size',waste.length);
  const src=(source,slot)=>({type:'solitaire',source,slot});
  const avail=(source,slot)=>actions.some(a=>['move','foundation'].includes(a.type)&&a.source===source&&a.slot===slot);
  const sc=selected?.type==='solitaire'?selected:null;
  const chosenCard=sc?(sc.source<0?waste.at(-1):cols[sc.source]?.[sc.slot]):null;
  const foundation=(s)=>sc&&chosenCard?.[1]===s?hit('foundation',{source:sc.source,slot:sc.slot}):null;
  const row=el('div',undefined,'jt-sol-top');row.append(stock());
  const w=el('div',undefined,'jt-waste');w.append(el('strong','Waste','jt-label'));
  waste.forEach((c,j)=>{const last=j===waste.length-1,idx=wsize-1;w.append(slot(last?'Playable waste':'Covered waste',c,null,last&&avail(-1,idx)?selectCard(src(-1,idx)):null,last&&same(sc,src(-1,idx))))});
  if(!waste.length)w.append(top(null));row.append(w);
  row.append(box('div',Object.keys(suits).map(s=>slot('Foundation '+suits[s],pileTop(found[s])||suits[s],foundation(s))),'jt-foundations'));add(row);
  const grid=el('div',undefined,'jt-tableau seven');
  cols.forEach((p,i)=>{
   const col=el('div',undefined,'jt-column');const move=sc&&hit('move',{source:sc.source,slot:sc.slot,target:i});
   if(!p.length)col.append(slot('Empty column '+(i+1),null,move));
   else p.forEach((c,j)=>{const last=j===p.length-1;col.append(actionButton('Column '+(i+1)+' card '+(j+1),[top(c)],last?move:null,c!=='?'&&avail(i,j)?selectCard(src(i,j)):null,same(sc,src(i,j))))});
   grid.append(col);
  });add(grid);return result('Draw three cards; only the top waste card is playable. Select an exposed card or run, then a column or foundation.');
 }
 if(kind==='aces-up'){
  const cols=get('Columns',[]);const sc=selected?.type==='aces'?selected.source:null;
  add(box('div',[stock(hit('deal')),slot('Last discarded',get('Last discarded',null),null),el('strong','Removed: '+get('Removed',0))],'jt-row'));
  add(box('div',cols.map((p,i)=>{const col=el('div',undefined,'jt-column');const a=hit('discard',{source:i}),move=sc!=null?hit('move',{source:sc,target:i}):null;const movable=actions.some(x=>x.type==='move'&&x.source===i);
   if(!p.length)col.append(slot('Empty column '+(i+1),null,move));else p.forEach((c,j)=>col.append(actionButton('Column '+(i+1),[top(c)],j===p.length-1?a:null,j===p.length-1&&movable?selectCard({type:'aces',source:i}):null,sc===i&&j===p.length-1)));
   return col;}),'jt-tableau four'));return result('Discard lower exposed cards of matching suits. Select a card to move it to an empty column.');
 }
 if(kind==='nertz'){
  const shared=get('Foundations',[]),work=get('Work piles',[]),nt=get('Nerts tops',[]),nc=get('Nerts counts',[]),wt=get('Waste tops',[]),st=get('Stock counts',[]);
  const ns=selected?.type==='nerts'?selected:null;
  const src=(source,index,count=1)=>({type:'nerts',source,index,count});
  const canSelect=(s)=>actions.some(a=>a.source===s.source&&a.index===s.index&&(a.count||1)===s.count);
  const foundation=(target)=>ns&&ns.count===1?hit('foundation',{source:ns.source,index:ns.index,target}):null;
  add(panel('Shared foundations',[box('div',[...shared.map((c,j)=>slot('Foundation '+(j+1),c,foundation(j))),slot('New Ace foundation',null,foundation(-1))],'jt-cards')]));
  d.players.forEach((p,i)=>{const own=i===d.seat;const header=box('div',[slot('Nerts · '+(nc[i]||0),pileTop(nt[i]),null,own&&canSelect(src('nerts',0))?selectCard(src('nerts',0)):null,same(ns,src('nerts',0))),own?stock(hit('cycle'),st[i]||0):slot('Stock · '+(st[i]||0),'?',null),slot('Waste',pileTop(wt[i]),null,own&&canSelect(src('waste',0))?selectCard(src('waste',0)):null,same(ns,src('waste',0)))],'jt-row');
   const piles=box('div',(work[i]||[]).map((p,j)=>{const col=el('div',undefined,'jt-column');const a=own&&ns?hit('work',{source:ns.source,index:ns.index,target:j,count:ns.count}):null;if(!p.length)col.append(slot('Empty work '+(j+1),null,a));else p.forEach((c,k)=>{const s=src('work',j,p.length-k);col.append(actionButton('Work '+(j+1)+' card '+(k+1),[top(c)],k===p.length-1?a:null,own&&canSelect(s)?selectCard(s):null,same(ns,s)))});return col;}),'jt-tableau four');
   add(panel((p?.name||'Seat '+(i+1))+(own?' (you)':''),[header,piles]));
  });return result('Select an exposed card or work-pile run, then a legal shared foundation or your work pile.');
 }
 if(kind==='memory'){
  const grid=get('Memory grid',[]);add(panel('Match the pairs',[box('div',grid.map((c,j)=>slot('Card '+(j+1),c,hit('flip',{slot:j}))),'jt-memory')]));return result('Flip two cards. A matching pair earns another turn.');
 }
 if(['golf','copa','trash'].includes(kind)){
  const key=kind==='golf'?'Grid':kind==='copa'?'Board':'Layouts',rows=get(key,[]),pick=selected?.type==='grid'?selected:null;
  add(box('div',[stock(),discard(),...(e['Drawn card']?[group('Your drawn card',[get('Drawn card')])]:[])],'jt-row'));
  rows.forEach((r,i)=>{const own=i===d.seat;const cs=r.map((c,j)=>{
   let a=own?(hit('swap',{slot:j})||hit('place',{slot:j})):null;
   if(kind==='copa')a=a||hit('match',{target:i,slot:j})||hit('peek_card',{target:i,slot:j});
   if(kind==='golf'&&own&&g.phase==='reveal'&&pick){a=actions.find(x=>x.type==='reveal'&&x.slots.includes(pick.slot)&&x.slots.includes(j)&&pick.slot!==j)}
   const canPick=kind==='golf'&&own&&actions.some(x=>x.type==='reveal'&&x.slots.includes(j));
   return slot('Slot '+(j+1),c==='empty'?null:c,a,canPick?selectCard({type:'grid',slot:j}):null,pick?.slot===j&&own);
  });add(panel((d.players[i]?.name||'Seat '+(i+1))+(own?' (you)':''),[box('div',cs,'jt-grid '+(kind==='trash'?'ten':kind==='golf'?'six':'four'))]));});
  return result(kind==='golf'?'Select two starting cards, then draw and swap a card into a slot.':'Draw or select a legal card position.');
 }
 if(kind==='speed'||kind==='thirty-one'){
  const key=kind==='speed'?'Active piles':'Widow',p=get(key,[]);const c=selected?.type==='card'?selected.card:null;
  add(box('div',p.map((v,j)=>slot((kind==='speed'?'Pile ':'Exchange ')+(j+1),v,c?hit(kind==='speed'?'play':'swap',kind==='speed'?{card:c,pile:j}:{card:c,slot:j}):null)),'jt-row'));
  if(kind==='speed')add(el('p','Draw counts: '+get('Draw counts',[]).join(' · ')));
  return result('Select a card in your hand, then its highlighted destination.',true);
 }
 if(kind==='old-maid'){
  const options=all(['take']);add(panel('Draw from your neighbor',[box('div',options.map(a=>slot(a.label,'?',a)),'jt-cards')]));return result('Choose a face-down card.');
 }
 if(kind==='palace'){
  const up=get('Face-up palace',[]),down=get('Face-down palace',[]);add(box('div',[stock(),discard()],'jt-row'));
  d.players.forEach((p,i)=>add(panel((p?.name||'Seat '+(i+1))+(i===d.seat?' (you)':''),[box('div',(up[i]||[]).map((c,j)=>slot('Face-up '+(j+1),c,i===d.seat?actions.find(a=>a.type==='play'&&a.cards?.length===1&&a.cards[0]===c&&!g.hand.length):null)),'jt-cards'),box('div',(down[i]||[]).map((c,j)=>slot('Face-down '+(j+1),c,i===d.seat?hit('blind',{slot:j}):null)),'jt-cards')])));
  return result('Play from your hand, then face-up and finally face-down palace cards.');
 }
 if(['texas-holdem','omaha','blackjack'].includes(kind)){
  if(kind==='blackjack'){
   add(group('Dealer',get('Dealer',[])));const hands=get('Player face-up hands',[]);
   hands.forEach((hs,i)=>add(panel(d.players[i]?.name||'Seat '+(i+1),(hs||[]).map(h=>cardRow(h)))));
   used.add('Your split hands');
  }else{
   add(el('strong','Pot · '+get('Pot (virtual chips)',0)+' virtual chips','jt-pot'));
   const cs=get('Community cards',[]);add(panel('Community cards',[box('div',Array.from({length:5},(_,j)=>top(cs[j])),'jt-cards')]));
  }
  return result('Your cards and betting or play controls are below the table.');
 }
 if(kind==='durak'){
  add(box('div',[stock(),slot('Trump',get('Talon bottom',null),null),el('strong','Trump: '+(suits[e.Trump]||e.Trump||'—'))],'jt-row'));used.add('Trump');
  add(panel('Attack / defense',[box('div',(g.table||[]).map(pair=>box('div',[top(pair[0]),top(pair[1])],'jt-durak-pair')),'jt-cards')]));return result('Select an attacking card or a card that beats the exposed attack.');
 }
 if(['egyptian-rat-slap','slap-jack','beggar-my-neighbor','war'].includes(kind)){
  const pile=(g.table||[]).filter(isCard);const flip=hit('reveal')||hit('flip'),slap=hit('slap');
  add(box('div',[slot('Reveal top card','?',flip),slot('Center pile',pile.at(-1),slap),...(slap?[actionButton('Slap pile',[el('strong','SLAP')],slap)]:[])],'jt-row'));
  if(!pile.length&&g.table?.length)add(format(g.table));
  return result('Reveal a card from your face-down pile. Slap the center when the rules allow it.');
 }
 if(kind==='spoons'){
  const count=get('Spoons remaining',0);add(box('div',[stock(),panel('Spoons',[box('div',Array.from({length:Math.max(0,count)},(_,i)=>actionButton('Grab spoon '+(i+1),[el('span','🥄')],hit('grab'))),'jt-cards')])],'jt-row'));return result('Collect four of a kind, then grab a spoon before they run out.');
 }
 if(kind==='cribbage'){
  add(box('div',[slot('Starter',get('Starter',null),null),slot('Crib · '+get('Crib size',0),'?',null),el('strong','Count: '+get('Running total',0))],'jt-row'));add(group('Pegging sequence',get('Pegging sequence',[])));return result();
 }
 if(kind==='scopa'){
  const cs=g.table||[],c=selected?.type==='card'?selected.card:null;add(panel('Capture table',[cardRow(cs)]));if(c)for(const a of actions.filter(x=>x.type==='play'&&x.card===c))add(actionButton(a.label,[el('span',a.label)],a));return result('Select a card and choose one of its legal captures.',true);
 }
 if(['gin-rummy','rummy','500','canasta','phase-10'].includes(kind)){
  add(box('div',[stock(),discard()],'jt-row'));
  for(const key of ['Melds','Team melds','Laid groups','Discard pile','Red threes'])if(key in e)add(panel(key,[format(get(key))]));
  return result('Draw from the stock or discard, then select cards for a legal meld, layoff, or discard.');
 }
 const tricks=['spades','hearts','euchre','hog-it-pig-it','rat','german-whist','pitch','whist','oh-hell','bridge','piquet','pinochle'];
 if(tricks.includes(kind)||d.community_game?.archetype==='trick_taking'){
  const b=window.JACK_BOARDS.felt(d,card,format);return {board:b,used:['Last trick','Trump','Hierarchy',...(kind==='german-whist'?['Visible stock']:[]),...(kind==='euchre'?['Upcard']:[])],hint:'Play a highlighted card from your hand when it is your turn.'};
 }
 add(box('div',[...(g.stock?[stock()]:[]),...(g.discard?[discard()]:[])],'jt-row'));
 if(g.table?.length)add(panel('Played cards',[g.table.every(isCard)?cardRow(g.table):format(g.table)]));
 if(kind==='go-fish')add(panel('Completed books',[format(get('Books',[]))]));
 if(kind==='ninety-nine')add(el('strong','Running total: '+get('Running total',0),'jt-pot'));
 if(kind==='cheat')add(panel('Claimed cards',[card('?'),el('span','Pile · '+get('Pile count',0)),el('span','Required rank: '+get('Required rank','—'))]));
 if(!board.children.length)add(el('p','Choose a legal card or action.'));
 return result();
}
function teamCount(kind,n){if(n===4&&['spades','euchre','hog-it-pig-it','bridge','whist','canasta','tichu'].includes(kind))return 2;if(kind==='scopa'&&[4,6].includes(n))return n/2;return 0}
function seated(d,players,board,card){
 const g=d.game,n=d.players.length;
 const ring=n===4&&['spades','hearts','euchre','hog-it-pig-it','bridge','whist','pitch','oh-hell'].includes(d.kind);
 const outer=el('div',undefined,'jt-seated'+(ring?' jack-classic-seats':''));
 const opponents=el('div',undefined,'jt-opponents');const own=el('div',undefined,'jt-own');
 [...players.children].forEach((p,i)=>{
   if(i!==d.seat&&g.counts[i]>0){const backs=el('div',undefined,'jt-opponent-cards');for(let j=0;j<Math.min(5,g.counts[i]);j++)backs.append(card('?'));p.append(backs)}
   p.dataset.relative=String((i-d.seat+n)%n);if(i===d.seat)own.append(p);else opponents.append(p);
 });
 const ordered=[...opponents.children].sort((a,b)=>Number(a.dataset.relative)-Number(b.dataset.relative));opponents.replaceChildren(...ordered);
 if(n>1)outer.append(opponents);outer.append(board,own);return outer;
}
window.JACK_TABLES={render,seated,find,same,teamCount};
})();
