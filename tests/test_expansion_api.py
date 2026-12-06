"""Real FastAPI two-account smoke test. Requires the existing DeckTogether account modules."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import accounts, coach_history
from backend.expansion import api

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    accounts.limits.clear();api.ROOMS.clear();app=FastAPI();app.include_router(accounts.router);app.include_router(api.router);from backend import community;app.include_router(community.router)
    with TestClient(app) as c:yield c
    accounts.limits.clear();api.ROOMS.clear()

def register(c,name):
    c.cookies.clear();r=c.post('/api/jack/register',json={'name':name,'email':name+'@test.example','password':'long-demo-pass-1234'})
    assert r.status_code==200,r.text
    token=c.cookies.get(accounts.COOKIE);c.cookies.clear();return {'Cookie':accounts.COOKIE+'='+token}

def test_two_accounts_private_table_and_result(client):
    c=client;assert c.post('/api/expansion/create',json={'game':'german-whist','players':2}).status_code==401
    a,b,outsider=[register(c,x) for x in ['Alice','Bob','Carol']]
    res=c.post('/api/expansion/create',json={'game':'german-whist','players':2},headers=a);assert res.status_code==200,res.text
    code=res.json()['code'];assert c.get('/api/expansion/state/'+code,headers=outsider).status_code==403
    assert c.post('/api/expansion/join',json={'code':code},headers=b).status_code==200
    assert c.post('/api/expansion/start',json={'code':code},headers=b).status_code==403
    assert c.post('/api/expansion/start',json={'code':code},headers=a).status_code==200
    one=c.get('/api/expansion/state/'+code,headers=a).json();two=c.get('/api/expansion/state/'+code,headers=b).json()
    assert not set(one['game']['hand'])&set(two['game']['hand'])
    assert c.post('/api/expansion/move',json={'code':code,'revision':one['revision'],'action':{'type':'fake'}},headers=a).status_code==409
    for _ in range(52):
        cur=c.get('/api/expansion/state/'+code,headers=a).json();i=cur['game']['turn'];headers=[a,b][i];cur=c.get('/api/expansion/state/'+code,headers=headers).json();move=cur['game']['actions'][0]
        r=c.post('/api/expansion/move',json={'code':code,'revision':cur['revision'],'action':move},headers=headers);assert r.status_code==200,r.text
    assert r.json()['game']['finished']
    for headers in (a,b):assert len(c.get('/api/expansion/history',headers=headers).json()['matches'])==1
    assert c.get('/api/expansion/history',headers=outsider).json()['matches']==[]
    c.get('/api/expansion/state/'+code,headers=a);assert len(c.get('/api/expansion/history',headers=a).json()['matches'])==1
    # Deal, 52 accepted plays and finish; retries do not duplicate rows.
    with coach_history.database() as (db,p):
        assert db.execute('SELECT COUNT(*) FROM game_events WHERE room=? AND game=?',(code,'german-whist')).fetchone()[0]==54


def test_voice_requires_seat_and_uses_server_log(client,monkeypatch):
    from backend import main
    c=client;a,b=[register(c,x) for x in ['VoicePlayer','VoiceOutsider']]
    d=c.post('/api/expansion/create',headers=a,json={'game':'german-whist','players':2,'bots':True}).json()
    code=d['code'];r=api.ROOMS[code]
    r.game.note('Seat 1 played a card.')
    r.game.note('Seat 2 won the trick.')
    last=r.game.event_total
    calls=[]
    async def fake_synthesize(text):
        calls.append(text)
        return b'mock mp3'
    monkeypatch.setattr(main,'synthesize',fake_synthesize)
    body={'code':code,'first':last-1,'last':last,'offset':0,'text':'Do not narrate arbitrary text.'}
    assert c.post('/api/expansion/voice',json=body).status_code==401
    assert c.post('/api/expansion/voice',json=body,headers=b).status_code==403
    assert not calls
    for _ in range(2):
        res=c.post('/api/expansion/voice',json=body,headers=a)
        assert res.status_code==200,res.text
        assert res.content==b'mock mp3'
        assert res.headers['X-Jack-Next-Offset']=='-1'
    assert calls==['Seat 1 played a card.\nSeat 2 won the trick.']
    assert c.post('/api/expansion/voice',json={**body,'last':last+1},headers=a).status_code==409
    assert len(calls)==1
    assert d['players'][1]['bot'] and d['players'][1]['avatar']=='🤖'


def test_published_community_game_two_players(client):
    from backend import community
    from backend.community_engine import Spec
    c=client
    a,b=[register(c,n) for n in ('Creator','GuestPlayer')]
    owner_id=c.get('/api/jack/session',headers=a).json()['account']
    spec=Spec(name='Community Tricks',description='Take the most tricks',players=2,archetype='trick_taking',hand_size=3)
    draft=community.save(owner_id,community.Design(title=spec.name,players=2,description=spec.description),spec)
    code=draft['id']
    assert c.post('/api/expansion/create',json={'game':code,'players':2},headers=b).status_code==400
    assert c.post('/api/community/publish',json={'id':code,'revision':1},headers=b).status_code==404
    assert c.post('/api/community/publish',json={'id':code,'revision':1},headers=a).status_code==200
    d=c.post('/api/expansion/create',json={'game':code,'players':2},headers=b).json()
    assert d['community_game']['creator']=='Creator'
    room=d['code'];assert c.post('/api/expansion/join',json={'code':room},headers=a).status_code==200
    assert c.post('/api/expansion/start',json={'code':room},headers=b).status_code==200
    for _ in range(6):
        view=c.get('/api/expansion/state/'+room,headers=b).json()
        headers=[b,a][view['game']['turn']]
        view=c.get('/api/expansion/state/'+room,headers=headers).json()
        r=c.post('/api/expansion/move',json={'code':room,'revision':view['revision'],'action':view['game']['actions'][0]},headers=headers)
        assert r.status_code==200,r.text
    assert r.json()['game']['finished']
    with coach_history.database() as (db,p):
        assert db.execute('SELECT COUNT(*) FROM game_events WHERE room=?',(room,)).fetchone()[0]==8
