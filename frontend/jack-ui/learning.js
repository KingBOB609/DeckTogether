/* V1.4.0: accessible learning dashboard; data and goal selection stay server-side. */
(()=>{'use strict';
const api=()=> (window.DECK_API||'').replace(/\/$/,'');
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e};
const box=(tag,children,cls)=>{const e=el(tag,undefined,cls);e.append(...children);return e};
const panel=(title,...children)=>box('section',[el('h2',title),...children],'panel jack-journey-card');
const button=(title,click,cls='jack-secondary')=>{const e=el('button',title,cls);e.type='button';e.addEventListener('click',click);return e};
const names={spades:'Spades',euchre:'Euchre',hearts:'Hearts',cheat:'BS / Cheat'};
let chosen='spades',request=0;
const fmt=(value,unit='')=>value==null?'Not measured':Number(value).toLocaleString(undefined,{maximumFractionDigits:2})+(unit==='%'?'%':unit?' '+unit:'');
const date=t=>new Date(t*1000).toLocaleDateString(undefined,{month:'short',day:'numeric'});
const load=async(path,body)=>{const r=await fetch(api()+'/api/jack/'+path,{credentials:'same-origin',...(body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});const d=await r.json();if(!r.ok)throw Error(typeof d.detail==='string'?d.detail:'Could not load learning data');return d};
function meter(value,max){const p=el('progress');p.max=max;p.value=Math.min(max,value);p.setAttribute('aria-label',`${value} of ${max}`);return p}
function chart(title,series,unit,detail){
 const p=panel(title,el('p',detail,'jack-section-note'));
 if(!series?.length){p.append(el('p','No eligible recorded matches yet. Play a match to start your trend.','jack-section-note'));return p}
 const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 480 200');svg.setAttribute('role','img');svg.setAttribute('aria-label',title+' — values also available in the table below');svg.classList.add('jack-journey-chart');
 const vals=series.map(s=>s.value),lo=Math.min(0,...vals),hi=Math.max(lo+1,...vals,unit==='%'?100:0),x=i=>series.length===1?256:44+i*404/(series.length-1),y=v=>160-(v-lo)*132/(hi-lo);
 function draw(tag,attrs){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));svg.append(e);return e}
 for(let i=0;i<=4;i++){const v=lo+(hi-lo)*i/4;draw('line',{x1:44,x2:448,y1:y(v),y2:y(v),class:'journey-grid'});draw('text',{x:38,y:y(v)+4,'text-anchor':'end',class:'journey-tick'}).textContent=fmt(v,unit==='%'?'%':'')}
 draw('polyline',{points:vals.map((v,i)=>`${x(i)},${y(v)}`).join(' '),class:'journey-line'});
 vals.forEach((v,i)=>{const c=draw('circle',{cx:x(i),cy:y(v),r:4,class:'journey-point'});const t=document.createElementNS(ns,'title');t.textContent=`${date(series[i].at)}: ${fmt(v,unit)}`;c.append(t)});
 draw('text',{x:44,y:185,class:'journey-tick'}).textContent=date(series[0].at);if(series.length>1)draw('text',{x:448,y:185,'text-anchor':'end',class:'journey-tick'}).textContent=date(series.at(-1).at);
 const details=el('details');details.append(el('summary','View chart data'));const table=el('table');table.append(box('thead',[box('tr',[el('th','Date'),el('th','Format'),el('th','Value')])]),box('tbody',series.map(s=>box('tr',[el('td',date(s.at)),el('td',s.format),el('td',fmt(s.value,unit))]))));details.append(table);p.append(svg,details);return p;
}
function render(page,account,onLogin){
 const token=++request,owner=account?.id;
 page.replaceChildren(box('div',[el('h1',"Jack’s Learning Journey"),el('p','Build a skill through practice, reflection and evidence.','jack-section-note')],'jack-pagehead'));
 if(!owner){page.append(panel('Your learning profile',el('p','Sign in to save learning goals and track progress across devices.'),button('Sign in / Create account',onLogin)));return}
 const select=el('select');select.setAttribute('aria-label','Learning game');for(const [id,name] of Object.entries(names)){const o=el('option',name);o.value=id;select.append(o)}select.value=chosen;select.onchange=()=>{chosen=select.value;render(page,account,onLogin)};
 const toolbar=box('div',[select,button('Refresh',()=>render(page,account,onLogin)),button('Ask Jack',()=>window.jackOpenAssistant?.('How can I improve at '+names[chosen]+' and reach my learning goal?',chosen))],'jack-tools');page.append(toolbar);
 const content=el('div');content.setAttribute('aria-live','polite');content.append(el('p','Loading your account history…'));page.append(content);
 load('learning?game='+encodeURIComponent(chosen)).then(data=>{
  if(token!==request||page.hidden||sessionStorage.getItem('jackAccountId')!==owner)return;
  const active=data.active,rec=data.recommended,coach=data.coach_goal,goal=active||rec;
  const goalContent=[el('h3',goal.title),el('p',goal.detail),el('p',`Target: ${goal.direction==='up'?'at least':'at most'} ${fmt(goal.target,goal.unit)} over three observed matches.`)];
  if(active){goalContent.push(box('div',[box('div',[el('small','Baseline'),el('strong',fmt(active.baseline,goal.unit))]),box('div',[el('small','Recent value'),el('strong',fmt(active.value,goal.unit))]),box('div',[el('small','Status'),el('strong',active.status==='completed'?'Completed':active.target_met?'Target reached; collecting evidence':'In progress')])],'journey-metrics'),meter(active.observations,active.required),el('p',`${Math.min(active.observations,active.required)} / ${active.required} matches with measurable opportunities. No opportunity is not a failure.`,'jack-section-note'));}
  else goalContent.push(el('p','This is Jack’s recommended measurable goal. Accept it or choose another.','jack-section-note'));
  const selection=el('select');selection.setAttribute('aria-label','Select a learning goal');for(const opt of data.options){const o=el('option',opt.title);o.value=opt.key;selection.append(o)}selection.value=goal.key;
  const status=el('p','','jack-section-note');let saving=false;const save=button(active?'Change / restart goal':'Accept goal',async()=>{if(saving)return;if(active?.key===selection.value&&active.status==='active'){status.textContent='This goal is already active.';return}if(active?.status==='active'&&!confirm('Replace your current goal? Completed achievements are kept.'))return;saving=true;save.disabled=true;try{await load('learning/goal',{key:selection.value});if(token===request&&!page.hidden)render(page,account,onLogin)}catch(e){status.textContent=e.message;save.disabled=false;saving=false}},'');
  goalContent.push(box('div',[selection,save],'jack-tools'),status);
  const suggested=panel('Jack’s saved coaching goals',...(data.saved_goals?.length?data.saved_goals.map(g=>box('div',[el('strong',g.text),el('p',g.principle||'Practice goal','jack-section-note')],'jack-row')):[el('p',coach?.text||'Complete a game and generate an AI reflection to save a coaching goal.')]),el('p','AI suggestions are separate from the measurable goals you accept above.','jack-section-note'));
  const milestone=panel('Learning milestones',...data.milestones.map(m=>box('div',[box('div',[el('strong',m.title),el('p',m.value>=m.target?'Earned':`${m.value} / ${m.target}`,'jack-section-note')]),meter(m.value,m.target)],'jack-row')));
  const graphs=[chart(data.metric.title,data.trend,data.metric.unit,'Per-match observations from server-verified gameplay; legacy records without metrics are omitted.'),chart('Win-rate trend',data.win_trend,'%','Rolling five completed matches; draws count as non-wins. Both formats are labeled in the data table.')];
  if(data.game!=='cheat')graphs.push(chart('Score per hand',data.points_trend,'','Average points per completed hand; lower is better in Hearts.'));
  content.replaceChildren(box('div',[box('div',[el('small','Completed matches'),el('strong',String(data.matches))]),box('div',[el('small','Wins'),el('strong',String(data.wins))]),box('div',[el('small','Legacy matches in recent history'),el('strong',String(data.legacy))])],'journey-metrics'),box('div',[panel('Current learning goal',...goalContent),suggested],'jack-split'),box('div',graphs,'jack-journey-graphs'),milestone);
 }).catch(e=>{if(token===request&&!page.hidden)content.replaceChildren(panel('Learning history unavailable',el('p',e.message),button('Retry',()=>render(page,account,onLogin))))});
}
function reportDetails(data){
 const container=document.getElementById('reportPanel');if(!container)return;document.getElementById('jack-turning-points')?.remove();
 if(!data?.text)return;const points=(data.keyDecisions||[]).slice(0,8);const details=el('section');details.id='jack-turning-points';details.append(el('h3','Match turning points'));
 if(data.hands_completed!=null)details.append(el('p',`${data.hands_completed} completed hand${data.hands_completed===1?'':'s'} · ${data.match_format||'full'} match`,'jack-section-note'));
 if(points.length){const list=el('ol');for(const d of points){const t=typeof d==='string'?d:[d.summary,d.whyImportant].filter(Boolean).join(' — ');list.append(el('li',t))}details.append(list)}else details.append(el('p','No structured turning points were returned; the reflection above is still available.','jack-section-note'));
 if(data.learningGoal)details.append(el('h3','Suggested next goal'),el('p',data.learningGoal));container.append(details);
}
window.JACK_LEARNING={render,reportDetails,invalidate:()=>{request++}};
})();
