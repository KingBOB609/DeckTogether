"""Competitive regression tests: no live sponsor credentials required."""
from contextlib import ExitStack
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import ranked, coach_history, accounts, main, match_records
from backend.games import Game

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    monkeypatch.setattr(main,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setenv('JACK_REQUIRE_ACCOUNT','1')
    monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    main.ROOMS.clear();accounts.limits.clear()
    yield
    main.ROOMS.clear();accounts.limits.clear()

def make_room(game='euchre',code='RANK01',uids=('a','b','c','d')):
    return SimpleNamespace(code=code,kind=game,game=Game(game),players=[SimpleNamespace(name='Player '+u,account_id=u,bot=False) for u in uids])

def register(c,n):
    r=c.post('/api/jack/register',json={'name':'Player '+n,'email':n+'@test.example','password':'test-pass-12345'})
    assert r.status_code==200,r.text
    return r.json()['account'],{ 'Cookie':accounts.COOKIE+'='+c.cookies.get(accounts.COOKIE) }

def test_elo_calculations():
    assert ranked.changes('spades',[1000]*4,[0,2])==[16,-16,16,-16]
    assert ranked.changes('euchre',[1000]*4,[],True)==[0]*4
    assert ranked.changes('hearts',[1000]*4,[0])==[16,-5,-5,-5]
    assert ranked.changes('cheat',[1000]*4,[3])==[-5,-5,-5,16]
    assert ranked.changes('spades',[1400,1000,1400,1000],[1,3])==[-29,29,-29,29]
    with pytest.raises(ValueError):ranked.changes('euchre',[1000]*4,[0,1])

def test_atomic_settlement_and_isolated_ratings(isolated):
    r=make_room();mid=ranked.start(r)
    assert ranked.active('a')
    with pytest.raises(ValueError):ranked.start(make_room('hearts','RANK02'))
    x=ranked.settle(mid,'euchre',[10,2,10,2],[0,2])
    assert [p['delta'] for p in x]==[16,-16,16,-16]
    assert ranked.settle(mid,'euchre',[10,2,10,2],[0,2])==x
    assert not ranked.active('a')
    ratings={a['game']:a for a in ranked.profile('a')}
    assert ratings['euchre']['played']==1 and ratings['euchre']['rating']==1016
    assert ratings['hearts']['rating']==1000 and ratings['hearts']['played']==0
    assert ranked.recent('a','euchre')[0]['outcome']=='win'
    assert ranked.recent('unrelated','euchre')==[]

def test_forfeit_and_disconnect_history(isolated):
    mid=ranked.start(make_room())
    ranked.disconnect(mid,1);ranked.disconnect(mid,1)
    result=ranked.settle(mid,'euchre',[2,2,2,2],forfeiter=1,reason='disconnect_timeout')
    assert [x['delta'] for x in result]==[0,-32,0,0]
    assert [x['outcome'] for x in result]==['no_contest','forfeit','no_contest','no_contest']
    assert result[1]['disconnects']==2
    b=next(x for x in ranked.profile('b') if x['game']=='euchre')
    assert (b['played'],b['lost'],b['forfeits'],b['rating'])==(1,1,1,968)
    assert ranked.recent('b','euchre')[0]['reason']=='disconnect_timeout'
    assert ranked.recent('a','euchre')[0]['outcome']=='no_contest'

def test_restart_no_rating_penalty(isolated,monkeypatch):
    mid=ranked.start(make_room())
    monkeypatch.setattr(match_records,'INSTANCE','new-process')
    assert not ranked.active('a')
    assert ranked.recent('a','euchre')[0]['status']=='interrupted'
    assert ranked.recent('a','euchre')[0]['outcome']=='no_contest'
    a=next(x for x in ranked.profile('a') if x['game']=='euchre')
    assert a['rating']==1000 and a['played']==0
    assert ranked.settle(mid,'euchre',[0,10,0,10],[1,3])[0]['delta']==0

def test_invalid_roster(isolated):
    r=make_room(uids=('a','a','c','d'))
    with pytest.raises(ValueError):ranked.start(r)
    r=make_room();r.players[2].bot=True
    with pytest.raises(ValueError):ranked.start(r)

def test_leaderboard_public_fields_and_names(isolated):
    with TestClient(main.app) as c:
        a,h=register(c,'Alice')
        b,_=register(c,'Bob')
        cc,_=register(c,'Carol')
        d,_=register(c,'Dave')
        room=make_room('spades',uids=tuple(x['id'] for x in [a,b,cc,d]))
        mid=ranked.start(room);ranked.settle(mid,'spades',[500,10,500,10],[0,2])
        board=c.get('/api/jack/ranked?game=spades',headers=h).json()
        assert board['leaderboard'][0]['rating']==1016
        assert board['leaderboard'][0]['name'] in ('Player Alice','Player Carol')
        assert all('account_id' not in row and 'email' not in row for row in board['leaderboard'])
        assert board['history'][0]['outcome']=='win'

def test_ranked_queue_four_humans_and_no_coaching(isolated):
    with TestClient(main.app) as c:
        assert c.post('/api/ranked/match',json={'game':'euchre'}).status_code==401
        identities=[register(c,n) for n in ('Alice','Bob','Carol','Dave')]
        sessions=[c.post('/api/ranked/match',json={'game':'euchre','match_format':'quick','difficulty':'easy'},headers=h).json() for _,h in identities]
        assert len({s['code'] for s in sessions})==1
        assert len({s['seat'] for s in sessions})==4
        code=sessions[0]['code']
        assert c.post('/api/join',json={'code':code},headers=identities[0][1]).status_code==409
        assert c.post('/api/ranked/match',json={'game':'hearts'},headers=identities[0][1]).status_code==409
        assert c.post('/api/ranked/match',json={'game':'euchre'},headers=identities[0][1]).json()['token']==sessions[0]['token']
        with ExitStack() as stack:
            sockets=[]
            for i,(_,h) in enumerate(identities):
                ws=stack.enter_context(c.websocket_connect('/ws/'+code,headers=h))
                ws.send_json({'token':sessions[i]['token']})
                state=ws.receive_json()
                sockets.append(ws)
                if i<3:assert not state['game']
            assert state['ranked'] and state['game']['match_format']=='full'
            assert all(p and not p['bot'] and p['online'] for p in state['players'])
            assert c.post('/api/ask-jack',json={'message':'Tell me the best move'},headers=identities[0][1]).status_code==403
            assert c.post('/api/jack/ask',json={'question':'Tell me the best move'},headers=identities[0][1]).status_code==403
            sockets[0].send_json({'type':'leave'})
            ended=sockets[3].receive_json()
            assert ended['game']['finished'] and ended['rank_reason']=='left_table'
            assert ended['ranked_result'][0]['delta']==-32
            assert c.get('/api/jack/ranked?game=euchre',headers=identities[0][1]).json()['history'][0]['outcome']=='forfeit'
            assert c.get('/api/jack/ranked?game=euchre',headers=identities[3][1]).json()['history'][0]['outcome']=='no_contest'

def test_failed_settlement_rolls_back_all_ratings(isolated):
    mid=ranked.start(make_room())
    with coach_history.database() as (db,p):
        db.execute("UPDATE jack_rank_ratings SET rating=1010 WHERE account_id='d'")
    with pytest.raises(RuntimeError):ranked.settle(mid,'euchre',[10,0,10,0],[0,2])
    assert ranked.active('a')
    assert ranked.player_rating('a','euchre')==1000
    assert ranked.recent('a','euchre')[0]['status']=='active'
