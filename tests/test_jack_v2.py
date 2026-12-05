import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import main,accounts,coach_history,coach_bridge,tutorials
from backend.games import Game

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path);monkeypatch.setattr(main,'ROOT',tmp_path)
    # The static mount captured the original path at import; API tests don't need static files.
    for key in ['DATABASE_URL','MASTRA_URL','JACK_MASTRA_GENERATE_URL','GEMINI_API_KEY','GEMINI_MODEL','JACK_MASTRA_TOKEN']:
        monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv('JACK_REQUIRE_ACCOUNT','1');monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    accounts.limits.clear();main.ROOMS.clear()
    yield
    main.ROOMS.clear();accounts.limits.clear()

def register(c,name,email=None):
    r=c.post('/api/jack/register',json={'name':name,'email':email or name.lower()+'@example.com','password':'long-password-demo'})
    assert r.status_code==200,r.text
    return r.json()['account']

@pytest.mark.parametrize('kind',list(tutorials.SEEDS))
def test_scripted_tutorials(kind):
    g=tutorials.start(kind);other=tutorials.start(kind)
    assert g.tutorial_script==other.tutorial_script
    seen_player=seen_bot=False
    while not tutorials.view(g)['complete']:
        v=tutorials.view(g);idx=g.tutorial_index
        if v['continue']:
            seen_bot=True;assert v['action'] is None
            with pytest.raises(ValueError):tutorials.advance(g,{'type':'bid','value':99})
            tutorials.advance(g)
        else:
            seen_player=True
            with pytest.raises(ValueError):tutorials.advance(g,{'type':'invalid'})
            assert g.tutorial_index==idx
            assert v['action'] in g.legal_actions(0)
            tutorials.advance(g,v['action'])
        assert g.tutorial_index==idx+1
    assert seen_player and seen_bot

def test_account_gate_identity_stats_and_login(isolated):
    with TestClient(main.app) as a, TestClient(main.app) as b:
        assert a.post('/api/create',json={}).status_code==401
        alice=register(a,'Alice');bob=register(b,'Bob')
        assert 'email' not in alice and 'password_hash' not in alice
        assert b.post('/api/jack/register',json={'name':'ALICE','email':'else@example.com','password':'long-password-demo'}).status_code==409
        created=a.post('/api/create',json={'name':'Impostor','game':'spades','coach_identity':bob['id']}).json()
        room=main.ROOMS[created['code']];assert room.players[0].name=='Alice'
        assert room.players[0].coach_profile_hash==accounts.digest('account:'+alice['id'])
        room.game=Game('spades');room.game.finished=True;room.game.winners=[0];room.game.note('Finished','finish')
        main.save_events(room)
        assert a.get('/api/jack/stats').json()['games'][0]['played']==1
        assert b.get('/api/jack/stats').json()['games']==[]
        a.post('/api/jack/logout');assert a.get('/api/jack/stats').status_code==401
        assert a.post('/api/jack/login',json={'email':'alice@example.com','password':'bad'}).status_code==401
        with TestClient(main.app) as new_device:
            assert new_device.post('/api/jack/login',json={'email':'ALICE@example.com','password':'long-password-demo'}).status_code==200
            assert new_device.get('/api/jack/stats').json()['games'][0]['played']==1

def test_friends_block_and_invite(isolated):
    with TestClient(main.app) as a, TestClient(main.app) as b:
        alice=register(a,'Alice');bob=register(b,'Bob')
        assert [p['name'] for p in a.get('/api/jack/people?q=bo').json()['people']]==['Bob']
        assert a.post('/api/jack/relation',json={'target':bob['id'],'relation':'friend'}).status_code==200
        assert a.get('/api/jack/people?friends=true').json()['people'][0]['name']=='Bob'
        room=a.post('/api/create',json={'game':'hearts'}).json()
        assert a.post('/api/jack/invite',json={'target':bob['id'],'code':room['code'],'token':'bad'}).status_code==403
        assert a.post('/api/jack/invite',json={'target':bob['id'],'code':room['code'],'token':room['token']}).status_code==200
        invitations=b.get('/api/jack/invites').json()['invites'];assert invitations[0]['room']==room['code']
        assert a.post('/api/jack/dismiss-invite',json={'id':invitations[0]['id']}).status_code==200
        assert len(b.get('/api/jack/invites').json()['invites'])==1
        b.post('/api/jack/relation',json={'target':alice['id'],'relation':'blocked'})
        assert b.get('/api/jack/invites').json()['invites']==[]
        assert b.post('/api/join',json={'code':room['code']}).status_code==409
        b.post('/api/jack/relation',json={'target':alice['id'],'relation':''})
        assert b.post('/api/join',json={'code':room['code']}).status_code==200

def test_tutorial_socket_no_credit_or_bot_autoplay(isolated):
    with TestClient(main.app) as c:
        register(c,'Learner');a=c.post('/api/create',json={'game':'spades','tutorial':True}).json()
        with c.websocket_connect('/ws/'+a['code']) as ws:
            ws.send_json({'token':a['token']});ws.receive_json();ws.send_json({'type':'start'});m=ws.receive_json()
            assert m['tutorial']['step']==1
            ws.send_json({'type':'move','action':{'type':'bid','value':99}});assert ws.receive_json()['type']=='error'
            while not m['tutorial']['complete']:
                t=m['tutorial'];ws.send_json({'type':'tutorial_continue'} if t['continue'] else {'type':'move','action':t['action']});m=ws.receive_json();assert m['type']=='state'
            assert c.get('/api/jack/stats').json()['games']==[]
            assert c.post('/api/report',json={'code':a['code'],'token':a['token']}).status_code==409
            assert c.post('/api/achievements/preview',json={'code':a['code'],'token':a['token']}).status_code==409
            ws.send_json({'type':'leave'})
        assert a['code'] not in main.ROOMS

def test_display_name_uniqueness(isolated):
    with TestClient(main.app) as c:
        register(c,'FirstPlayer')
        second=register(c,'SecondPlayer')
        assert c.post('/api/jack/name',json={'name':'FIRSTPLAYER'}).status_code==409
        changed=c.post('/api/jack/name',json={'name':'NewPlayer'}).json()['account']
        assert changed['id']==second['id']
        assert c.get('/api/jack/session').json()['account']['name']=='NewPlayer'

def test_final_move_persists_before_broadcast(isolated):
    with TestClient(main.app) as c:
        register(c,'Finisher');a=c.post('/api/create',json={'game':'hearts'}).json();r=main.ROOMS[a['code']]
        with c.websocket_connect('/ws/'+a['code']) as ws:
            ws.send_json({'token':a['token']});ws.receive_json();ws.send_json({'type':'start'});ws.receive_json()
            # Force a legal final trick for a deterministic completion test.
            g=r.game;g.hands=[['AS'],[],[],[]];g.turn=0;g.tricks=[3,3,3,3];g.table=[(1,'2S'),(2,'3S'),(3,'4S')];g.last_trick=[]
            g.points=[95,20,45,65];g.hand_points=[5,0,11,10]
            ws.send_json({'type':'move','action':{'type':'play','card':'AS'}});m=ws.receive_json();assert m['game']['finished']
            assert r.saved
            assert c.get('/api/jack/stats').json()['games'][0]['played']==1
            with coach_history.database() as (db,p): assert db.execute('SELECT COUNT(*) FROM game_events').fetchone()[0]>0

def test_mastra_gets_authenticated_history(isolated,monkeypatch):
    requests=[]
    class Fake:
        def __init__(self,*a,**k):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,**kw):
            requests.append((url,kw));return SimpleNamespace(raise_for_status=lambda:None,json=lambda:{'text':'Your recorded performance.'})
    monkeypatch.setattr(coach_bridge.httpx,'AsyncClient',Fake)
    monkeypatch.setenv('JACK_MASTRA_GENERATE_URL','https://example.invalid/api/agents/jack/generate')
    with TestClient(main.app) as a:
        account=register(a,'Analyst');sess=a.post('/api/create',json={'game':'spades'}).json();r=main.ROOMS[sess['code']];r.game=Game('spades');r.game.finished=True;r.game.winners=[0];r.game.metrics[0]['plays']=13;r.game.note('Finished','finish');main.save_events(r)
        data=a.post('/api/jack/ask',json={'question':'What are my stats?','game':'spades'}).json();assert data['source']=='Mastra' and data['history_status']=='available'
        prompt=requests[-1][1]['json']['messages'][0]['content'];assert '"played": 1' in prompt and '"plays": 13' in prompt
        assert account['id'] not in prompt and 'long-password-demo' not in prompt
        stale=a.post('/api/ask-jack',json={'message':'Teach me Euchre','code':'EXPIRED','token':'old'})
        assert stale.status_code==200 and stale.json()['source']=='Mastra'
        report=a.post('/api/report',json={'code':sess['code'],'token':sess['token']}).json();assert report['source']=='Mastra'
        assert 'SERVER-VERIFIED PLAYER HISTORY' in requests[-1][1]['json']['messages'][0]['content']

def test_voice_offset_and_log(isolated,monkeypatch):
    class Fake:
        def __init__(self,*a,**k):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,**kw):
            sent.append(kw['json']['text']);return SimpleNamespace(raise_for_status=lambda:None,content=b'audio')
    sent=[];monkeypatch.setattr(main.httpx,'AsyncClient',Fake);monkeypatch.setenv('ELEVENLABS_API_KEY','mock');monkeypatch.setenv('ELEVENLABS_VOICE_ID','mock')
    with TestClient(main.app) as c:
        register(c,'Reader');s=c.post('/api/create',json={}).json();r=main.ROOMS[s['code']];r.game=Game('spades');r.game.note('Second line','play')
        auth={'code':s['code'],'token':s['token']};r.reports[0]={'text':'First.\nSecond.'}
        assert c.post('/api/voice',json={**auth,'offset':7}).status_code==200 and sent[-1]=='Second.'
        assert c.post('/api/voice',json={**auth,'log':True}).status_code==200 and sent[-1]=='Game started.\nSecond line'
        assert c.post('/api/voice',json={**auth,'log':True,'event':2}).status_code==200 and sent[-1]=='Second line'
