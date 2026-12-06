"""Account-scoped learning goals. Scores come only from completed server matches."""
import json, time, secrets
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from . import coach_history as history
from . import accounts

# key: (game, title, unit, direction, target, explanation)
GOALS = {
 'bid_accuracy': ('spades','Improve bid accuracy','%', 'up',60,'Percentage of hands where your individual bid equals your tricks. Team bidding is still cooperative.'),
 'underbid': ('spades','Reduce underbidding','%', 'down',25,'Percentage of hands with more tricks than your individual bid.'),
 'overbid': ('spades','Reduce overbidding','%', 'down',25,'Percentage of hands with fewer tricks than your individual bid.'),
 'spades_support': ('spades','Improve partner support','%', 'down',20,'Overtakes when your partner is winning and another legal play would not overtake. These are review opportunities, not automatically mistakes.'),
 'trump_call': ('euchre','Improve trump-call success','%', 'up',65,'Percentage of hands you called trump and your team won at least three tricks.'),
 'euchre_support': ('euchre','Reduce avoidable partner overtakes','%', 'down',20,'Overtakes when your partner is winning and another legal play would not overtake. Sometimes overtaking is strategically appropriate.'),
 'trick_efficiency': ('euchre','Improve trick efficiency','%', 'up',40,'Individual tricks won divided by cards played.'),
 'trump_efficiency': ('euchre','Use trump effectively','%', 'up',60,'Tricks you won with trump divided by trump cards you played.'),
 'hearts_penalty': ('hearts','Reduce penalty points','points/hand','down',5,'Scored penalty points per completed hand, including shooting-the-moon scoring.'),
 'queen': ('hearts','Avoid capturing the Queen of Spades','%','down',15,'Percentage of hands in which you captured the Queen of Spades.'),
 'safe_lead': ('hearts','Improve safe leads','%','up',80,'Percentage of tricks you led that did not result in you taking penalty cards.'),
 'endgame': ('hearts','Improve endgame card management','points/hand','down',2,'Raw penalty points captured in the final three tricks per hand.'),
 'bluff': ('cheat','Improve bluff success','%','up',70,'Percentage of false claims not caught by the next player.'),
 'challenge': ('cheat','Improve challenge accuracy','%','up',65,'Successful challenges divided by challenges made.'),
 'failed_challenge': ('cheat','Reduce failed challenges','%','down',35,'Unsuccessful challenges divided by challenges made.'),
}

def samples(g, seat):
    """Numerator/denominator pairs; zero opportunities mean no observation."""
    out={}; hands=getattr(g,'hand_summaries',[]); m=g.metrics[seat]
    def put(key,n,d):
        if d>0:out[key]=[n,d]
    if g.kind=='spades':
        hs=[h for h in hands if h['bids'][seat] is not None]
        for key,fn in [('bid_accuracy',lambda a,b:a==b),('underbid',lambda a,b:a>b),('overbid',lambda a,b:a<b)]:
            put(key,sum(fn(h['tricks'][seat],h['bids'][seat]) for h in hs),len(hs))
    if g.kind in ('spades','euchre'):
        put(g.kind+'_support',m.get('avoidable_overtakes',0),m.get('avoidable_overtake_opportunities',0))
    if g.kind=='euchre':
        hs=[h for h in hands if h['maker']==seat]
        put('trump_call',sum(h['tricks'][seat]+h['tricks'][(seat+2)%4]>=3 for h in hs),len(hs))
        put('trick_efficiency',sum(h['tricks'][seat] for h in hands),m['plays'])
    if g.kind in ('hearts','euchre'):
        table=[]; trump=None; number=0; trump_plays=trump_wins=queen=safe=leads=end=0
        for e in g.events:
            k=e['kind']
            if k=='deal':table=[];trump=None;number=0
            elif k=='trump':trump=e.get('suit')
            elif k=='play':table.append((e['seat'],e['card']))
            elif k=='trick' and len(table) in (3,4):
                number+=1; winner=e['seat']; own=next((c for i,c in table if i==seat),None)
                if g.kind=='euchre' and trump and own:
                    effective=own[1]==trump or (own[0]=='J' and (own[1] in 'HD')==(trump in 'HD'))
                    trump_plays+=int(effective);trump_wins+=int(effective and winner==seat)
                if g.kind=='hearts':
                    penalty=sum(int(c[1]=='H')+13*int(c=='QS') for _,c in table)
                    if winner==seat:
                        queen+=int(any(c=='QS' for _,c in table))
                        if number>=11:end+=penalty
                    if table[0][0]==seat:leads+=1;safe+=int(winner!=seat or penalty==0)
                table=[]
        if g.kind=='hearts':
            put('hearts_penalty',g.points[seat],len(hands));put('queen',queen,len(hands));put('safe_lead',safe,leads);put('endgame',end,len(hands))
        else:put('trump_efficiency',trump_wins,trump_plays)
    if g.kind=='cheat':
        caught=sum(e['kind']=='challenge' and e.get('target')==seat and e.get('success') is True for e in g.events)
        put('bluff',max(0,m['bluffs']-caught),m['bluffs']);put('challenge',m['successful_challenges'],m['challenges']);put('failed_challenge',m['challenges']-m['successful_challenges'],m['challenges'])
    return out

DDL='''CREATE TABLE IF NOT EXISTS jack_journey_goals (
 id TEXT PRIMARY KEY, profile_hash TEXT NOT NULL, game TEXT NOT NULL, goal_key TEXT NOT NULL,
 selected_at DOUBLE PRECISION NOT NULL, baseline DOUBLE PRECISION, completed_at DOUBLE PRECISION,
 status TEXT NOT NULL)'''
IMPROVEMENT_DDL='''CREATE TABLE IF NOT EXISTS jack_journey_improvements (profile_hash TEXT NOT NULL, game TEXT NOT NULL, goal_key TEXT NOT NULL, earned_at DOUBLE PRECISION NOT NULL, improvement DOUBLE PRECISION NOT NULL, PRIMARY KEY(profile_hash,game,goal_key))'''
MAS_TRA_DDL='''CREATE TABLE IF NOT EXISTS jack_mastra_goals (profile_hash TEXT NOT NULL, game TEXT NOT NULL, room TEXT NOT NULL, goal TEXT NOT NULL, pbm_principle TEXT NOT NULL, created_at DOUBLE PRECISION NOT NULL, PRIMARY KEY(profile_hash, game, room))'''

def prepare(db):
    history.prepare(db);db.execute(DDL);db.execute(MAS_TRA_DDL);db.execute(IMPROVEMENT_DDL)
    db.execute('CREATE INDEX IF NOT EXISTS jack_journey_owner ON jack_journey_goals(profile_hash,game,status)')
    db.execute("CREATE UNIQUE INDEX IF NOT EXISTS jack_journey_active ON jack_journey_goals(profile_hash,game) WHERE status='active'")

def description(key):
    game,title,unit,direction,target,detail=GOALS[key]
    return dict(key=key,game=game,title=title,unit=unit,direction=direction,target=target,detail=detail)

def rows(db,p,owner,game):
    # Newest 100 per game; legacy matches are not used for new goal metrics.
    raw=db.execute(f'SELECT finished_at,payload FROM jack_coach_rounds WHERE profile_hash={p} AND game={p} ORDER BY finished_at DESC LIMIT 100',(owner,game)).fetchall()
    return [dict(json.loads(payload),finished_at=t) for t,payload in reversed(raw)]

def sample(row,key):
    pair=row.get('learning_samples',{}).get(key)
    return pair if isinstance(pair,list) and len(pair)==2 and pair[1]>0 else None

def aggregate(data,key):
    pairs=[sample(r,key) for r in data]; pairs=[x for x in pairs if x]
    if not pairs:return None
    return round(sum(x[0] for x in pairs)/sum(x[1] for x in pairs)*(100 if GOALS[key][2]=='%' else 1),2)

def evaluate(data,key,selected,baseline):
    observed=[r for r in data if r['finished_at']>=selected and sample(r,key)]
    recent=observed[-3:];value=aggregate(recent,key);spec=description(key);target=spec['target']
    def meets(v):return v is not None and (v>=target if spec['direction']=='up' else v<=target)
    met=meets(value)
    achieved=next((observed[i]['finished_at'] for i in range(2,len(observed)) if meets(aggregate(observed[i-2:i+1],key))),None)
    # Progress is number of required observations, not a fabricated skill rating.
    return dict(value=value,baseline=baseline,observations=len(observed),required=3,
        target_met=met,complete=achieved is not None,achieved_at=achieved,progress=min(100,round(len(recent)/3*100)),
        series=[dict(at=r['finished_at'],value=aggregate([r],key),format=r.get('format','legacy')) for r in observed[-12:]])

def award_improvement(db,p,owner,game,key,selected,baseline,data):
    # Record actual improvement relative to the baseline, not merely reaching a fixed target.
    if baseline is None:return
    observed=[r for r in data if r['finished_at']>=selected and sample(r,key)]
    threshold=10 if GOALS[key][2]=='%' else 1
    for i in range(2,len(observed)):
        value=aggregate(observed[i-2:i+1],key)
        delta=round(value-baseline if GOALS[key][3]=='up' else baseline-value,2)
        if delta>=threshold:
            db.execute('INSERT INTO jack_journey_improvements VALUES ('+','.join([p]*5)+') ON CONFLICT DO NOTHING',(owner,game,key,observed[i]['finished_at'],delta))
            break

def update_completed(db,p,owner,game):
    # Called in the same transaction that stores the finished match.
    prepare(db)
    row=db.execute(f"SELECT id,goal_key,selected_at,baseline,status FROM jack_journey_goals WHERE profile_hash={p} AND game={p} AND status IN ('active','completed') ORDER BY selected_at DESC LIMIT 1",(owner,game)).fetchone()
    if row and row[1] in GOALS:
        data=rows(db,p,owner,game);progress=evaluate(data,row[1],row[2],row[3])
        if row[4]=='active' and progress['complete']:
            db.execute(f"UPDATE jack_journey_goals SET status='completed',completed_at={p} WHERE id={p} AND profile_hash={p} AND status='active'",(progress['achieved_at'],row[0],owner))
        award_improvement(db,p,owner,game,row[1],row[2],row[3],data)

def recommend(data,game):
    keys=[k for k,v in GOALS.items() if v[0]==game]
    def gap(k):
        v=aggregate(data[-5:],k);s=description(k)
        if v is None:return -1000
        return (s['target']-v if s['direction']=='up' else v-s['target'])/(100 if s['unit']=='%' else max(1,s['target']))
    return max(keys,key=gap)

def snapshot(owner,game):
    with history.database() as (db,p):
        prepare(db);data=rows(db,p,owner,game)
        current=db.execute(f"SELECT id,goal_key,selected_at,baseline,status,completed_at FROM jack_journey_goals WHERE profile_hash={p} AND game={p} AND status IN ('active','completed') ORDER BY selected_at DESC LIMIT 1",(owner,game)).fetchone()
        active=None
        if current and current[1] in GOALS:
            gid,key,selected,base,status,completed=current;progress=evaluate(data,key,selected,base)
            if status=='active' and progress['complete']:
                completed=progress['achieved_at'];db.execute(f"UPDATE jack_journey_goals SET status='completed',completed_at={p} WHERE id={p} AND profile_hash={p} AND status='active'",(completed,gid,owner));status='completed'
            award_improvement(db,p,owner,game,key,selected,base,data)
            active=dict(description(key),**progress,status=status,completed_at=completed)
        rec=recommend(data,game);coaches=db.execute(f'SELECT goal,pbm_principle FROM jack_mastra_goals WHERE profile_hash={p} AND game={p} ORDER BY created_at DESC LIMIT 5',(owner,game)).fetchall();coach=coaches[0] if coaches else None
        completed_count=db.execute(f"SELECT COUNT(DISTINCT goal_key) FROM jack_journey_goals WHERE profile_hash={p} AND game={p} AND status='completed'",(owner,game)).fetchone()[0]
        counts=db.execute(f'SELECT COUNT(*),COALESCE(SUM(CASE WHEN won=1 THEN 1 ELSE 0 END),0) FROM jack_coach_rounds WHERE profile_hash={p} AND game={p}',(owner,game)).fetchone()
        n,w=map(int,counts);metric_key=active['key'] if active else rec
        trend=[dict(at=r['finished_at'],value=aggregate([r],metric_key),format=r.get('format','legacy')) for r in data if sample(r,metric_key)][-12:]
        win_trend=[dict(at=r['finished_at'],value=round(100*sum(x.get('won',False) is True for x in data[max(0,i-4):i+1])/len(data[max(0,i-4):i+1]),1),format=r.get('format','legacy')) for i,r in enumerate(data) if i>=max(0,len(data)-12)]
        points_trend=[dict(at=r['finished_at'],value=round(r['points']/r['hands_completed'],2),format=r.get('format','legacy')) for r in data if r.get('hands_completed') and isinstance(r.get('points'),(int,float))][-12:] if game!='cheat' else []
        milestones=[dict(title='First completed match',value=n,target=1),dict(title='Dedicated player',value=n,target=10),dict(title='Three victories',value=w,target=3),dict(title='First personalized goal',value=int(completed_count),target=1),dict(title='Three distinct learning goals completed',value=int(completed_count),target=3)]
        improvements=db.execute(f'SELECT goal_key,improvement FROM jack_journey_improvements WHERE profile_hash={p} AND game={p} ORDER BY earned_at DESC',(owner,game)).fetchall()
        milestones.append(dict(title='First measured improvement',value=len(improvements),target=1))
        for key,delta in improvements:
            if key in GOALS:
                unit='percentage points' if GOALS[key][2]=='%' else 'points/hand'
                milestones.append(dict(title=GOALS[key][1]+f' — {delta:g} {unit} better than baseline',value=1,target=1))
        return dict(game=game,active=active,recommended=description(rec),coach_goal=dict(text=coach[0],principle=coach[1]) if coach else None,saved_goals=[dict(text=c[0],principle=c[1]) for c in coaches],options=[description(k) for k,v in GOALS.items() if v[0]==game],matches=n,wins=w,metric=description(metric_key),trend=trend,win_trend=win_trend,points_trend=points_trend,milestones=milestones,legacy=sum(not r.get('learning_samples') for r in data))

router=APIRouter(prefix='/api/jack')
class Choice(BaseModel):
    key:str

@router.get('/learning')
def journey(req:Request,game:str='spades'):
    a=accounts.current(req);owner=accounts.digest('account:'+a['id'])
    if game not in ('spades','euchre','hearts','cheat'):raise HTTPException(400,'Choose an implemented server game')
    return snapshot(owner,game)

@router.post('/learning/goal')
def choose(data:Choice,req:Request):
    accounts.check_origin(req);a=accounts.current(req);owner=accounts.digest('account:'+a['id'])
    if data.key not in GOALS:raise HTTPException(400,'Unknown learning goal')
    game=GOALS[data.key][0]
    # Evaluate the previous goal before changing it; completed achievements are preserved.
    snapshot(owner,game)
    with history.database() as (db,p):
        prepare(db);prior=db.execute(f"SELECT goal_key FROM jack_journey_goals WHERE profile_hash={p} AND game={p} AND status='active'",(owner,game)).fetchone()
        if not prior or prior[0]!=data.key:
            db.execute(f"UPDATE jack_journey_goals SET status='replaced' WHERE profile_hash={p} AND game={p} AND status='active'",(owner,game))
            baseline=aggregate(rows(db,p,owner,game)[-5:],data.key)
            db.execute('INSERT INTO jack_journey_goals VALUES ('+','.join([p]*8)+')',(secrets.token_hex(16),owner,game,data.key,time.time(),baseline,None,'active'))
    return snapshot(owner,game)

def coach_context(owner,game):
    if not owner:return None
    try:
        games=[game] if game in ('spades','euchre','hearts','cheat') else ['spades','euchre','hearts','cheat']
        return [dict(game=g,active=s['active'],recommended=s['recommended'],saved_coach_goal=s['coach_goal']) for g in games for s in [snapshot(owner,g)]]
    except Exception as exc:
        print('Jack learning context unavailable:',type(exc).__name__,flush=True);return None
