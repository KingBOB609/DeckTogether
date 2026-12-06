/* Catalog metadata, filters and account-scoped browser favorites. */
(()=>{'use strict';
const categories={memory:'Memory',spoons:'Matching / shedding',nertz:'Solitaire / speed','gin-rummy':'Rummy',canasta:'Rummy',pitch:'Trick Taking',durak:'Shedding','egyptian-rat-slap':'Reaction / speed','slap-jack':'Reaction / speed',scat:'Casino / hand management','beggar-my-neighbor':'Luck',bridge:'Trick Taking',omaha:'Poker',rummy:'Rummy',pinochle:'Trick Taking','500':'Trick Taking',cribbage:'Counting / strategy','oh-hell':'Trick Taking',piquet:'Trick Taking',whist:'Trick Taking',tichu:'Shedding','big-two':'Shedding','ninety-nine':'Counting / strategy','aces-up':'Solitaire',scopa:'Matching / strategy',palace:'Shedding'};
function decorate(items){for(const x of items){x.category=x.category||categories[x.id]||'Card games';x.playerCounts=x.playerCounts||(x.min!=null&&x.max!=null?Array.from({length:x.max-x.min+1},(_,i)=>x.min+i):[]);if(x.id==='blackjack'&&!x.playerCounts.includes(1))x.playerCounts=[1,...x.playerCounts];}}
function storageKey(owner){return 'jackFavorites:v1:'+(owner||'guest')}
function favorites(owner){try{const v=JSON.parse(localStorage.getItem(storageKey(owner))||'[]');return new Set(Array.isArray(v)?v.filter(x=>typeof x==='string'):[])}catch{return new Set()}}
function toggle(owner,id){const list=favorites(owner);if(list.has(id))list.delete(id);else list.add(id);localStorage.setItem(storageKey(owner),JSON.stringify([...list]));return list.has(id)}
function online(x){return x.status==='server'||x.status==='expansion'||!!x.documentRules}
function offline(x){return x.status==='local'}
function countLabel(x){const a=x.playerCounts;if(!a?.length)return 'Players TBD';return (a.length===1?String(a[0]):a.every((n,i)=>i===0||n===a[i-1]+1)?a[0]+'–'+a.at(-1):a.join(' / '))+' player'+(a.length===1&&a[0]===1?'':'s')}
function tags(x){return [x.status==='planned'?'Coming soon':online(x)&&offline(x)?'Online + offline':online(x)?'Online':'Offline practice',x.category,countLabel(x),...(x.status==='server'?['Ranked']:[])]}
function filtered(items,f,starred){return items.filter(x=>{
 const q=f.search.trim().toLowerCase();
 return (!q||[x.name,x.category,...tags(x)].join(' ').toLowerCase().includes(q))&&(f.category==='all'||x.category===f.category)&&(f.mode==='all'||f.mode==='server'&&online(x)||f.mode==='local'&&offline(x)||f.mode==='both'&&online(x)&&offline(x)||f.mode==='planned'&&x.status==='planned')&&(f.level==='all'||x.level===+f.level)&&(f.count==='all'||x.playerCounts.includes(+f.count))&&(f.teams==='all'||x.teams===(f.teams==='yes'))&&(f.avail==='all'||x.status!=='planned')&&(!f.favoritesOnly||starred.has(x.id));
 }).sort((a,b)=>Number(starred.has(b.id))-Number(starred.has(a.id))||(f.sort==='name'?a.name.localeCompare(b.name):f.sort==='players'?(a.playerCounts[0]??99)-(b.playerCounts[0]??99)||a.name.localeCompare(b.name):Number(a.status==='planned')-Number(b.status==='planned')))}
window.JACK_BROWSER={decorate,favorites,toggle,filtered,tags,countLabel};
})();
