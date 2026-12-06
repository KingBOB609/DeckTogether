/* Visual board families. Every interaction uses the exact server-advertised action. */
(()=>{'use strict';
const trickGames=new Set(['spades','hearts','euchre','hog-it-pig-it','rat','german-whist','pitch','whist','oh-hell','bridge','piquet','pinochle']);
const suits={S:'♠',H:'♥',D:'♦',C:'♣'};
const el=(t,s,c)=>{const x=document.createElement(t);if(s!==undefined)x.textContent=s;if(c)x.className=c;return x};
const box=(t,items,c)=>{const x=el(t,undefined,c);x.append(...items);return x};
const isCard=x=>typeof x==='string'&&/^[2-9TJQKA][SHDC]\d?$/.test(x);
const name=(d,i)=>d.players[i]?.name||'Seat '+(i+1);
const allowed=(actions,selected,pile)=>actions.find(a=>a.pile===pile&&(selected?.type==='card'&&a.type==='play'&&a.card===selected.card||selected?.type==='pile'&&a.type==='merge'&&a.source===selected.source));
function kings(data,card,selection,choose,act){
 const g=data.game,actions=g.actions||[],piles=g.extra?.['Cross piles (1–4), corners (5–8)']||[];
 const board=el('div',undefined,'jack-kings-board');
 const positions=['north','east','south','west','nw','ne','se','sw'];
 for(let i=0;i<8;i++){
  const pile=piles[i]||[],target=allowed(actions,selection,i),source=actions.some(a=>a.type==='merge'&&a.source===i);
  const button=el('button',undefined,'jack-kings-slot '+positions[i]+(i>=4?' corner':'')+(target?' target':'')+(selection?.type==='pile'&&selection.source===i?' selected':''));
  button.type='button';button.disabled=!target&&!source;button.setAttribute('aria-label','Pile '+(i+1)+(i>=4?', king corner':'')+(pile.length?', '+pile.length+' cards':', empty')+(target?', legal destination':source?', select pile to move':''));
  button.append(el('span',(i>=4?'King corner ':'Pile ')+(i+1),'jack-pile-label'));
  const stack=el('span',undefined,'jack-kings-stack');
  if(pile.length){pile.forEach((c,j)=>{const node=card(c);node.style.setProperty('--stack-i',String(j));stack.append(node)});stack.style.setProperty('--stack-size',String(pile.length))}
  else stack.append(el('span',i>=4?'K':'◇','jack-empty-slot'));
  button.append(stack);button.onclick=()=>target?act(target):choose(selection?.type==='pile'&&selection.source===i?null:{type:'pile',source:i});board.append(button);
 }
 const draw=actions.find(a=>a.type==='draw');const stock=el('button',undefined,'jack-kings-stock');stock.type='button';stock.disabled=!draw;stock.append(card('?'),el('span','Stock · '+g.stock));stock.setAttribute('aria-label','Draw one card; '+g.stock+' cards remaining');if(draw)stock.onclick=()=>act(draw);board.append(stock);
 return board;
}
function felt(data,card,format){
 const g=data.game,e=g.extra||{},trick=trickGames.has(data.kind)||data.community_game?.archetype==='trick_taking';
 const felt=el('div',undefined,'jack-expansion-felt'+(trick?' trick':''));
 const info=el('div',undefined,'jack-felt-info');
 if(trick){
  const trump=e.Trump;info.append(el('strong',trump&&trump!=='None'?'Trump '+(suits[trump]||trump):'No trump'),el('small',e.Hierarchy?'Hierarchy: '+e.Hierarchy:data.community_game&&!data.community_game.spec.follow_suit?'Any suit may be played':'Follow suit'));
  const visible=g.table?.length?g.table:e['Last trick']||[];
  const ring=el('div',undefined,'jack-trick-ring');
  const n=data.players.length;
  for(const entry of visible){if(!Array.isArray(entry)||entry.length!==2||!isCard(entry[1]))continue;const [seat,c]=entry;const angle=2*Math.PI*((seat-data.seat+n)%n)/n;const played=box('div',[card(c),el('span',name(data,seat))],'jack-felt-played');played.style.setProperty('--x',(50-36*Math.sin(angle))+'%');played.style.setProperty('--y',(50+36*Math.cos(angle))+'%');ring.append(played)}
  if(!visible.length)ring.append(el('span','Waiting for the next trick','jack-felt-empty'));else if(!g.table?.length)info.append(el('small','Last completed trick'));
  felt.append(info,ring);
  if(data.kind==='euchre'&&['order','call','discard'].includes(g.phase)&&isCard(e.Upcard))felt.append(box('div',[card(e.Upcard),el('small',g.phase==='call'?'Turned down · call another suit':g.phase==='discard'?'Dealer discards one card':'Order up or pass')],'jack-felt-pile'));
  if(data.kind==='german-whist'&&g.stock&&e['Visible stock']){
   const prize=box('div',[box('div',[card(e['Visible stock']),el('small','Winner draws this card')],'jack-felt-pile'),box('div',[card('?'),el('small','Loser draws unknown card')],'jack-felt-pile')],'jack-whist-prize');
   prize.setAttribute('aria-label','Visible prize card and unknown consolation card');felt.append(prize);
  }
  return felt;
 }
 const center=el('div',undefined,'jack-felt-center');
 if(g.stock>0)center.append(box('div',[card('?'),el('small','Stock · '+g.stock)],'jack-felt-pile'));
 if(g.discard)center.append(box('div',[card(g.discard),el('small','Discard')],'jack-felt-pile'));
 if(g.table?.length)center.append(box('div',[el('small','Table'),format(g.table)],'jack-felt-pile'));
 if(!center.childNodes.length)center.append(el('span','Play using the cards and legal actions below.'));
 felt.append(center);return felt;
}
window.JACK_BOARDS={kings,felt,allowed};
})();
