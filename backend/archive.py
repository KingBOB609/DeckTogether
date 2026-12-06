"""Durable public-action replay archives, scoped to the accounts that played."""
import copy, json, time
from fastapi import APIRouter, Request, HTTPException
from . import accounts, coach_history, match_records

router=APIRouter(prefix='/api/jack')
TRICK_TABLES={'spades','hearts','euchre','hog-it-pig-it','rat','german-whist','pitch','whist','oh-hell','bridge','piquet','pinochle'}
# Deliberately omit arbitrary engine extras, private actions, chat, tokens, and hands.
def frame(g,kind):
    result=dict(phase=g.phase,turn=g.turn,points=list(g.points),counts=[len(h) for h in g.hands],round=getattr(g,'round',getattr(g,'hand_number',1)),finished=g.finished,winners=list(g.winners))
    if kind in TRICK_TABLES or (kind.startswith('community-') and g.spec.archetype=='trick_taking'):
        result['table']=copy.deepcopy(g.table or getattr(g,'last_trick',getattr(g,'last',[])))
        result['trump']=g.trump
    if kind in ('texas-holdem','omaha'):result['community']=list(g.board)
    if kind=='euchre' and getattr(g,'phase','') in ('order','call','discard'):
        result['prize']=getattr(g,'upcard',getattr(g,'up',None))
    if kind in ('scat','gin-rummy','rummy','500','crazy-eights','palace','canasta','phase-10','trash','golf'):
        result['discard']=g.discard[-1] if g.discard else None
        result['stock']=len(g.stock)
    if kind.startswith('community-') and g.spec.archetype=='shedding':result['discard']=g.discard[-1] if g.discard else None;result['stock']=len(g.stock)
    if kind=='german-whist':result['prize']=g.stock[-1] if g.stock else None
    return result

def capture(g,kind,seat=None,action=None):
    # One snapshot per accepted move; do not write to SQL on every turn.
    if not hasattr(g,'replay_frames'):return
    if len(g.replay_frames)>=12000:
        g.replay_truncated=True;return
    g.replay_frames.append(dict(frame(g,kind),seat=seat,action=action))

def schema(db):
    db.execute('''CREATE TABLE IF NOT EXISTS jack_replays (
       id TEXT PRIMARY KEY, game TEXT NOT NULL, finished_at DOUBLE PRECISION NOT NULL, payload TEXT NOT NULL)''')
    db.execute('''CREATE TABLE IF NOT EXISTS jack_replay_owners (
       account_id TEXT NOT NULL, replay_id TEXT NOT NULL, PRIMARY KEY(account_id,replay_id))''')

def write(db,p,mid,kind,players,payload):
    owners=[x.account_id for x in players if x and not x.bot and getattr(x,'account_id',None)]
    if not owners:return
    schema(db)
    db.execute('INSERT INTO jack_replays VALUES ('+','.join([p]*4)+') ON CONFLICT DO NOTHING',(mid,kind,time.time(),json.dumps(payload,separators=(',',':'))))
    for uid in owners:db.execute('INSERT INTO jack_replay_owners VALUES ('+p+','+p+') ON CONFLICT DO NOTHING',(uid,mid))

def save_original(room):
    if getattr(room,'tutorial',False) or not room.game or not room.game.finished:return
    g=room.game
    with coach_history.database() as (db,p):
        write(db,p,match_records.match_id(room),room.kind,room.players,dict(events=g.events,final=frame(g,room.kind),players=[x.name if x else 'Empty' for x in room.players],rules='standard' if getattr(g,'standard',False) else 'legacy'))

@router.get('/replays')
def list_replays(req:Request):
    a=accounts.current(req)
    with coach_history.database() as (db,p):
        schema(db)
        rows=db.execute(f'SELECT r.id,r.game,r.finished_at FROM jack_replays r JOIN jack_replay_owners o ON r.id=o.replay_id WHERE o.account_id={p} ORDER BY r.finished_at DESC LIMIT 100',(a['id'],)).fetchall()
    return {'replays':[dict(id=i,game=g,finished_at=t) for i,g,t in rows]}

@router.get('/replays/{mid}')
def replay(mid:str,req:Request):
    a=accounts.current(req)
    with coach_history.database() as (db,p):
        schema(db)
        row=db.execute(f'SELECT r.payload FROM jack_replays r JOIN jack_replay_owners o ON r.id=o.replay_id WHERE o.account_id={p} AND r.id={p}',(a['id'],mid)).fetchone()
    if not row:raise HTTPException(404,'Replay unavailable')
    return json.loads(row[0])

def watchable(room):
    return bool(room.public and room.game and not getattr(room,'ranked',False) and not getattr(room,'tutorial',False))

def spectator(room,a):
    if not watchable(room) or accounts.blocked(a,room):raise HTTPException(404,'Public table unavailable')
    return dict(code=room.code,game=room.kind,players=[x.name if x else 'Empty' for x in room.players],state=frame(room.game,room.kind))
