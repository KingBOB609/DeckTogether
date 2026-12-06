import random
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import main, accounts, coach_history, coach_bridge, match_records
from backend.games import Game

@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    monkeypatch.setattr(main,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setenv('JACK_REQUIRE_ACCOUNT','1')
    monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    main.ROOMS.clear(); accounts.limits.clear()
    yield
    main.ROOMS.clear(); accounts.limits.clear()

def register(client,name):
    r=client.post('/api/jack/register',json={'name':name,'email':name.lower()+'@example.com','password':'test-password-long'})
    assert r.status_code==200,r.text
    return r.json()['account']

@pytest.mark.parametrize('kind',['spades','euchre','hearts'])
@pytest.mark.parametrize('fmt',['full','quick'])
def test_totals(kind,fmt):
    g=Game(kind,random.Random(20),match_format=fmt)
    for _ in range(4000):
        if g.finished:break
        g.act(g.turn,g.bot_action(g.turn,'medium'))
    assert g.finished
    assert len(g.hand_summaries)==g.hand_number
    assert (g.hand_number==1)==(fmt=='quick')
    assert sum(g.total_tricks)==g.hand_number*(5 if kind=='euchre' else 13)
    for i in range(4):
        summary=match_records.summary(g,i)
        assert summary['total_tricks']==g.total_tricks[i]
        assert summary['points']==sum(h['points'][i] for h in g.hand_summaries)
        assert summary['hands_completed']==g.hand_number
        if kind=='spades':assert summary['total_bid']==sum(h['bids'][i] for h in g.hand_summaries)

def test_quick_draw():
    g=Game('hearts',match_format='quick');g.hand_points=[2,2,10,12];g.finish()
    assert g.finished and g.draw and g.winners==[]

def test_durable_forfeit_and_interruption(isolated,monkeypatch):
    with TestClient(main.app) as a, TestClient(main.app) as b:
        register(a,'Alice');register(b,'Bob')
        s=a.post('/api/create',json={'game':'euchre','match_format':'quick'}).json()
        t=b.post('/api/join',json={'code':s['code']}).json()
        assert a.post('/api/join',json={'code':s['code']}).status_code==409
        with a.websocket_connect('/ws/'+s['code']) as x:
            x.send_json({'token':s['token']});x.receive_json()
            with a.websocket_connect('/ws/'+s['code']) as y:
                y.send_json({'token':t['token']});y.receive_json();x.receive_json()
                x.send_json({'type':'start'});assert x.receive_json()['game']['match_format']=='quick';y.receive_json()
                x.send_json({'type':'leave'});assert y.receive_json()['players'][0]['bot']
                stats=a.get('/api/jack/stats').json();assert stats['games'][0]['forfeited']==1 and stats['games'][0]['played']==0
                assert stats['recent_rounds'][0]['outcome']=='forfeit'
                assert b.get('/api/jack/stats').json()['games'][0]['active']==1
                monkeypatch.setattr(match_records,'INSTANCE','restarted')
                stats=b.get('/api/jack/stats').json();assert stats['games'][0]['interrupted']==1 and stats['games'][0]['lost']==0

def test_matchmaking_separates_formats(isolated):
    with TestClient(main.app) as a, TestClient(main.app) as b:
        register(a,'Alice');register(b,'Bob')
        s=a.post('/api/match',json={'game':'euchre','match_format':'quick'}).json()
        t=b.post('/api/match',json={'game':'euchre','match_format':'full'}).json()
        assert s['code']!=t['code']
        assert b.post('/api/create',json={'game':'euchre','match_format':'bad'}).status_code==400

def test_legacy_unchanged_and_draw_stats(isolated):
    identity='a'*64
    with coach_history.database() as (db,ph):
        coach_history.prepare(db)
        db.execute('INSERT INTO jack_coach_rounds VALUES (?,?,?,?,?,?)',(identity,'old:1:0','hearts',1,1,'{"won":true,"points":10,"tricks":4,"bid":null,"metrics":{}}'))
    g=Game('hearts',match_format='quick');g.hand_points=[2,2,10,12];g.finish()
    room=SimpleNamespace(code='NEW001',game=g,players=[SimpleNamespace(bot=False,coach_profile_hash=identity),None,None,None])
    coach_history.save_round(room);coach_history.save_round(room)
    stats=coach_bridge.profile_history(identity,include_room=True)
    row=stats['games'][0]
    assert (row['played'],row['won'],row['lost'],row['draw'],row['legacy_matches'])==(2,1,0,1,1)
    assert stats['recent_rounds'][1]['total_tricks'] is None
