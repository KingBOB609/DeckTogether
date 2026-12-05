/* Shared offline engine utilities. */
(()=>{
const ranks='23456789TJQKA', suits='SHCD', symbols={S:'♠',H:'♥',C:'♣',D:'♦'};
function shuffle(a){for(let i=a.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[a[i],a[j]]=[a[j],a[i]]}return a}
function deck(){return shuffle([...suits].flatMap(s=>[...ranks].map(r=>r+s)))}
function node(t,s,c){const n=document.createElement(t);if(s!==undefined)n.textContent=s;if(c)n.className=c;return n}
function card(c){return node('span',(c[0]==='T'?'10':c[0])+symbols[c[1]],'local-card'+('HD'.includes(c[1])?' red':''))}
function button(t,fn){const b=node('button',t);b.onclick=fn;return b}
function sortedHand(cards,order,aceLow=false){
  const sequence=aceLow?'A23456789TJQK':ranks;
  const direction=order==='ascending'?1:-1;
  return [...cards].sort((a,b)=>suits.indexOf(a[1])-suits.indexOf(b[1])||direction*(sequence.indexOf(a[0])-sequence.indexOf(b[0])));
}
function area(root,label,cards){const d=node('div',undefined,'local-hand');d.append(node('h3',label),...cards.map(card));root.append(d)}
function lesson(root,step,total,text,expected,advance){const panel=node('section',undefined,'jack-local-lesson');panel.append(node('h3',`Tutorial · Step ${step} of ${total}`),node('p',text));const feedback=node('p','','error');panel.append(feedback);root.append(panel);const actions=[...root.querySelectorAll('button')];for(const b of actions){if(b===expected)b.classList.add('jack-highlight');else b.addEventListener('click',e=>{e.stopImmediatePropagation();e.preventDefault();feedback.textContent='Try the highlighted action first.'},{capture:true})}if(advance){const b=button('Continue',advance);b.classList.add('jack-highlight');panel.append(b)}return panel}
window.JACK_LOCAL_UTILS={sortedHand,lesson,ranks,suits,symbols,shuffle,deck,node,card,button,area};window.JACK_LOCAL_GAMES={};
})();
