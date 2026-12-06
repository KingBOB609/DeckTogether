/* v1.7.1: classic and expanded match receipts, with real status and safe retry. */
(()=>{
  'use strict';
  const base=()=> (window.DECK_API||'').replace(/\/$/,'')+'/api/achievements';
  const n=(tag,text)=>{const x=document.createElement(tag);if(text)x.textContent=text;return x};
  const session=()=>{try{return JSON.parse(sessionStorage.getItem('deckSession')||'null')}catch{return null}};
  async function request(path,body){
    const res=await fetch(base()+path,{credentials:'same-origin',cache:'no-store',...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});
    let data;try{data=await res.json()}catch{throw Error('Achievement server returned an invalid response. Refresh and retry.')}
    if(!res.ok)throw Error(typeof data.detail==='string'?data.detail:'Achievement request failed ('+res.status+')');
    return data;
  }
  const verified=r=>['confirmed','finalized'].includes(r.status);
  function mount(target,claim,preview){
    target.replaceChildren();
    const box=n('section');box.className='jack-achievements';
    const title=n('h3','♛ Solana achievement certificate'),badges=n('p'),status=n('p','Checking eligibility…'),button=n('button','Claim Devnet certificate'),link=n('a'),note=n('small','Optional public Devnet achievement receipt. No name, room code, or chat is published. No real funds or NFTs.');
    const accountId=sessionStorage.getItem('jackAccountId');
    status.setAttribute('role','status');status.setAttribute('aria-live','polite');button.type='button';button.disabled=!!preview;link.hidden=true;link.target='_blank';link.rel='noopener noreferrer';box.append(title,badges,button,status,link,note);target.append(box);
    let busy=false,timer=null,attempts=0;
    const alive=()=>box.isConnected&&sessionStorage.getItem('jackAccountId')===accountId;
    function save(r){
      if(!verified(r)||!alive())return;
      try{const key=accountId?'jackReceipts:'+accountId:'jackReceipts';const old=JSON.parse(localStorage.getItem(key)||'[]');localStorage.setItem(key,JSON.stringify([r,...old.filter(x=>x.signature!==r.signature)].slice(0,100)))}catch{}
    }
    function show(r){
      if(!alive())return;
      badges.textContent=(r.badges||[]).join(' • ');
      link.href='https://explorer.solana.com/tx/'+encodeURIComponent(r.signature)+'?cluster=devnet';link.textContent='View transaction on Solana Explorer ↗';link.hidden=false;
      if(verified(r)){status.textContent='✓ Verified on Solana Devnet ('+r.status+')';button.textContent='Certificate confirmed';button.disabled=true;save(r)}
      else if(r.status==='pending'){status.textContent=r.message||'Waiting for confirmation.';button.textContent='Check / retry same transaction';button.disabled=false;if(attempts<3)timer=setTimeout(()=>run(true),3500)}
      else{status.textContent=r.status==='failed'?'Transaction failed on Devnet. Complete another game to claim a new certificate.':'Transaction expired or could not be verified. No duplicate will be issued for this match.';button.textContent='Not confirmed';button.disabled=true}
    }
    async function run(auto=false){
      if(!alive()||busy)return;
      clearTimeout(timer);if(auto)attempts++;else attempts=0;
      busy=true;button.disabled=true;status.textContent='Contacting Solana Devnet…';
      try{show(await claim())}
      catch(e){if(alive()){status.textContent=e.message;button.textContent='Retry certificate';button.disabled=false}}
      finally{busy=false}
    }
    button.onclick=()=>run();
    if(preview){
      preview().then(data=>{if(!alive())return;badges.textContent=(data.badges||[]).join(' • ');if(data.receipt){show(data.receipt);return}status.textContent=data.enabled?'Earned in this completed match. Claim your on-chain receipt.':'Devnet issuer not configured. Contact the host.';button.disabled=!data.enabled}).catch(e=>{if(alive()){status.textContent=e.message;button.textContent='Retry certificate';button.disabled=false}});
    }else status.textContent='Earned in this completed match. Claim your on-chain receipt.';
  }
  window.JACK_SOLANA={mountExpansion(target,matchId){if(!matchId){target.textContent='Certificate unavailable: missing server match ID. Refresh after deployment.';return}const body={match_id:matchId};mount(target,()=>request('/expansion/claim',body),()=>request('/expansion/preview',body));},request};
  const panel=document.getElementById('reportPanel');
  if(panel){
    const holder=n('div');panel.append(holder);
    let key='';
    function refresh(){
      if(panel.hidden){key='';holder.replaceChildren();return}
      const auth=session();if(!auth){holder.replaceChildren();return}
      if(key===auth.code+':'+auth.token&&holder.childElementCount)return;
      key=auth.code+':'+auth.token;
      const body={code:auth.code,token:auth.token};
      mount(holder,()=>request('/claim',body),()=>request('/preview',body));
    }
    new MutationObserver(refresh).observe(panel,{attributes:true,attributeFilter:['hidden']});refresh();
  }
})();