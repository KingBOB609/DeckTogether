from fastapi.testclient import TestClient
from backend.main import app,ROOMS

def test_two_clients_multiplayer():
    ROOMS.clear()
    with TestClient(app) as c:
        a=c.post('/api/create',json={'name':'Alice','game':'spades'}).json()
        b=c.post('/api/join',json={'name':'Bob','code':a['code']}).json()
        assert a['code']==b['code'] and a['seat']==0 and b['seat']==1
        assert c.post('/api/report',json={'code':a['code'],'token':'bad'}).status_code==403
        with c.websocket_connect('/ws/'+a['code']) as x:
            x.send_json({'token':a['token']}); assert x.receive_json()['players'][1]['name']=='Bob'
            with c.websocket_connect('/ws/'+b['code']) as y:
                y.send_json({'token':b['token']}); y.receive_json();x.receive_json()
                y.send_json({'type':'start'}); assert y.receive_json()['type']=='error'
                x.send_json({'type':'start'});s=x.receive_json();t=y.receive_json()
                assert s['players'][2]['bot'] and s['players'][3]['bot']
                assert not set(s['game']['hand']) & set(t['game']['hand'])
                y.send_json({'type':'move','action':{'type':'bid','value':2}});assert y.receive_json()['type']=='error'
                x.send_json({'type':'move','action':{'type':'bid','value':2}});assert x.receive_json()['game']['bids'][0]==2;assert y.receive_json()['game']['turn']==1
                y.send_json({'type':'chat','text':'Good luck!'});assert x.receive_json()['chat'][-1]['text']=='Good luck!';assert y.receive_json()['chat'][-1]['name']=='Bob'
    ROOMS.clear()

def test_idle_player_advances_without_client_move(monkeypatch):
    from backend import main
    monkeypatch.setattr(main,'TURN_SECONDS',.25)
    with TestClient(app) as c:
        a=c.post('/api/create',json={'game':'spades'}).json()
        with c.websocket_connect('/ws/'+a['code']) as ws:
            ws.send_json({'token':a['token']})
            ws.receive_json()
            ws.send_json({'type':'start'})
            deadline=ws.receive_json()['deadline']
            ws.send_json({'type':'chat','text':'Hello'})
            assert ws.receive_json()['deadline']==deadline
            game=ws.receive_json()['game']
            assert game['turn']==1 and 1<=game['bids'][0]<=13
            assert any(event['kind']=='timeout' for event in game['events'])
            ws.send_json({'type':'leave'})

def test_public_match():
    ROOMS.clear()
    with TestClient(app) as c:
        a=c.post('/api/match',json={'name':'A','game':'hearts'}).json()
        b=c.post('/api/match',json={'name':'B','game':'hearts'}).json()
        assert a['code']==b['code'] and a['seat']!=b['seat']
    ROOMS.clear()
