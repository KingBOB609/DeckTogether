import json
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import accounts, coach_history, community
from backend.community_engine import Spec, CommunityGame, simulate


def spec(n=4,kind='trick_taking',**kw):
    return dict(name='Purple Cards',description='A custom card game',players=n,archetype=kind,hand_size=5,**kw)


@pytest.mark.parametrize('n',range(2,7))
@pytest.mark.parametrize('kind',['trick_taking','shedding'])
def test_simulated_games_and_privacy(n,kind):
    raw=spec(n,kind,**(dict(rounds=3,trump_mode='caller_chooses',teams=n==4) if kind=='trick_taking' else dict(wild_ranks=['8'],skip_ranks=['Q'],reverse_ranks=['K'],draw_two_ranks=['2'])))
    assert simulate(raw)['games_tested']==5
    g=CommunityGame(raw,seed=2)
    assert len(g.view(0)['hand'])==5
    assert all(c not in g.view(0)['hand'] for c in g.hands[1])
    with pytest.raises(ValueError):g.act(g.turn,{'type':'play','card':'XX','score':999})
    with pytest.raises(ValueError):g.act((g.turn+1)%n,g.legal(g.turn)[0])


@pytest.mark.parametrize('raw',[dict(spec(6),hand_size=13),dict(spec(),teams=True,players=3),dict(spec(),suits=['S','S']),dict(spec(),code='exec'),dict(spec(),point_cards={'bad':100}),dict(spec(),trump_mode='none',must_break_trump=True)])
def test_rejects_invalid_rules(raw):
    with pytest.raises(ValueError):Spec.model_validate(raw)


@pytest.fixture
def clients(tmp_path,monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False)
    monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    accounts.limits.clear()
    app=FastAPI();app.include_router(accounts.router);app.include_router(community.router)
    with TestClient(app) as a,TestClient(app) as b:
        for c,name in [(a,'Alice'),(b,'Bobby')]:
            r=c.post('/api/jack/register',json={'name':name,'email':name+'@test.example','password':'long-test-password'})
            assert r.status_code==200,r.text
        yield a,b
    accounts.limits.clear()


def test_design_revision_publish_and_search(clients,monkeypatch):
    a,b=clients
    async def fake(body,old):
        return Spec.model_validate(dict(spec(body.players),name=body.title,hand_size=4 if old else 3)),'Design ready'
    monkeypatch.setattr(community,'generate',fake)
    body={'title':'Purple Tricks','players':3,'description':'Take the most tricks'}
    res=a.post('/api/community/design',json=body);assert res.status_code==200,res.text
    d=res.json()['game'];assert d['creator']=='Alice' and d['counts']==[3]
    assert len(d['preview']['hand'])==3
    assert community.resolve(d['id']) is None
    assert b.get('/api/community/drafts').json()['games']==[]
    assert b.get('/api/community/catalog').json()['games']==[]
    pub={'id':d['id'],'revision':d['revision']}
    assert b.post('/api/community/publish',json=pub).status_code==404
    assert b.post('/api/community/design',json=dict(body,draft_id=d['id'],revision=1)).status_code==404
    res=a.post('/api/community/design',json=dict(body,description='Increase hand size',draft_id=d['id'],revision=1));assert res.status_code==200,res.text
    d=res.json()['game'];assert d['revision']==2 and d['spec']['hand_size']==4
    assert a.post('/api/community/publish',json=pub).status_code==404
    assert a.post('/api/community/publish',json=dict(pub,revision=2)).status_code==200
    listing=b.get('/api/community/catalog?q=alice&archetype=trick_taking').json()['games']
    assert len(listing)==1 and listing[0]['creator']=='Alice'
    assert 'owner' not in listing[0] and 'preview' not in listing[0]
    assert b.get('/api/community/catalog?q=missing').json()['games']==[]
    assert b.get('/api/community/catalog?archetype=shedding').json()['games']==[]
    assert community.resolve(d['id'])['counts']==[3]
    assert a.get('/api/community/drafts').json()['games']==[]


def test_mastra_request_contract(clients,monkeypatch):
    a,_=clients;calls=[]
    monkeypatch.setenv('MASTRA_URL','http://mastra.test:4111')
    monkeypatch.delenv('JACK_MASTRA_BUILDER_URL',raising=False)
    class Fake:
        def __init__(self,*args,**kw):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def post(self,url,**kw):
            calls.append((url,kw));raw=dict(spec(4),name='Wrong AI title',players=4)
            class Response:
                def raise_for_status(self):pass
                def json(self):return {'text':json.dumps({'reply':'Ready','spec':raw})}
            return Response()
    monkeypatch.setattr(community.httpx,'AsyncClient',Fake)
    r=a.post('/api/community/design',json={'title':'My Game','players':2,'description':'Win the most tricks'})
    assert r.status_code==200,r.text
    assert r.json()['game']['counts']==[2] and r.json()['game']['name']=='My Game'
    assert calls[0][0]=='http://mastra.test:4111/api/agents/gameBuilderAgent/generate'
    assert 'schema' in json.loads(calls[0][1]['json']['messages'][0]['content'])
