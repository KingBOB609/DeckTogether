/* Shared presentation-only helpers. Never invent an action or alter server state. */
(function(root){
  'use strict';
  const suits='SHCD',ranks='23456789TJQKA',standard=/^[2-9TJQKA][SHDC]\d*$/;
  const modes={high:'High',low:'Low',S:'♠ Spades',H:'♥ Hearts',C:'♣ Clubs',D:'♦ Diamonds'};
  const levels=[1,2,3,4,5,6,7,8],modeOrder=['high','low','S','H','C','D'];
  const levelName=n=>n===7?'Pig It':n===8?'Hog It':String(n);
  function sortedHand(cards,order,aceLow=false){
    const seq=aceLow?'A23456789TJQK':ranks,dir=order==='ascending'?1:-1;
    // Leave positional/nonstandard hands alone; sort standard cards by suit and rank.
    if(!cards.every(c=>typeof c==='string'&&standard.test(c)))return [...cards];
    return [...cards].sort((a,b)=>suits.indexOf(a[1])-suits.indexOf(b[1])||dir*(seq.indexOf(a[0])-seq.indexOf(b[0]))||a.localeCompare(b));
  }
  function matches(actions,c){return actions.filter(a=>a.card===c||a.cards?.includes(c)||a.rank===c?.[0]||a.groups?.some(g=>g.cards?.includes(c)))}
  function directActions(actions,hand,chooseCard){
    if(chooseCard)return new Set();
    const direct=new Set();
    for(const c of hand){const ms=matches(actions,c);if(ms.length===1&&ms[0].card===c)direct.add(ms[0]);}
    return direct;
  }
  function bidLabel(b){return b==null?'Not bid yet':b.pass?'Pass':levelName(b.level)+' · '+(modes[b.mode]||b.mode)}
  function legalBid(actions,level,mode){return actions.find(a=>a.type==='bid'&&a.level===level&&a.mode===mode)}
  function scoreboard(kind,g,n){
    const e=g.extra||{},hog=kind==='hog-it-pig-it',spades=kind==='spades';
    if(!hog&&!spades)return [];
    const partnered=n===4,groups=partnered?[[0,2],[1,3]]:Array.from({length:n},(_,i)=>[i]);
    const tricks=e.Tricks||g.tricks||[],bids=e.Bids||g.bids||[],bags=e.Bags||g.bags||[];
    return groups.map((members,i)=>{
      const total=members.reduce((v,j)=>v+(tricks[j]||0),0);
      let contract=null,progress=total,waiting=false,description='';
      if(spades){
        waiting=members.some(j=>bids[j]==null);
        contract=members.reduce((v,j)=>v+(bids[j]||0),0);
        progress=members.reduce((v,j)=>v+(bids[j]>0?(tricks[j]||0):0),0);
        const nil=members.filter(j=>bids[j]===0);
        description=(waiting?'Bidding in progress':nil.length?'Nil tricks excluded from contract':'Combined bid')+(bags[members[0]]!=null?' · '+bags[members[0]]+' bags':'');
      }else{
        const maker=e.Maker==null?null:e.Maker-1;
        if(maker==null){waiting=true;description='Bidding in progress';}
        else if(members.includes(maker)){contract=Math.min(e.Bid,6);description=(g.phase==='bid'?'Current high bid: ':'Contract: ')+levelName(e.Bid)+' · '+(modes[e.Trump]||modes[e.Hierarchy]||'High');}
        else description='Defending · no team bid';
      }
      return {members,name:partnered?(i?'Red Team':'Purple Team'):'Seat '+(i+1),color:partnered?(i?'jack-team-red':'jack-team-purple'):'',points:g.points[members[0]]??0,total,progress,contract,waiting,description};
    });
  }
  const api={sortedHand,matches,directActions,bidLabel,legalBid,scoreboard,levels,modeOrder,levelName,modes};
  root.JACK_GAME_CONTROLS=api;
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
})(typeof window!=='undefined'?window:globalThis);
