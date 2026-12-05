"""Regression tests for the supplied teammate workflow and compatibility endpoint."""
import base64,json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import main,accounts,coach_history,coach_bridge
from backend.games import Game

@pytest.fixture
def team(tmp_path,monkeypatch):
    monkeypatch.setattr(main,'ROOT',tmp_path);monkeypatch.setattr(coach_history,'ROOT',tmp_path)
    for key in ('DATABASE_URL','JACK_MASTRA_GENERATE_URL','JACK_MASTRA_TOKEN','GEMINI_API_KEY','GEMINI_MODEL','ELEVENLABS_API_KEY','ELEVENLABS_VOICE_ID'):
        monkeypatch.delenv(key,raising=False)
    monkeypatch.setenv('MASTRA_URL','http://mastra.test:4111')
    monkeypatch.setenv('JACK_REQUIRE_ACCOUNT','1');monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    main.ROOMS.clear();accounts.limits.clear()
    yield
    main.ROOMS.clear();accounts.limits.clear()

def user(client,name):
    res=client.post('/api/jack/register',json={'name':name,'email':name+'@example.com','password':'demo-password-long'})
    assert res.status_code==200,res.text
    return res.json()['account']

def finish(client):
    auth=client.post('/api/create',json={'game':'spades'}).json();r=main.ROOMS[auth['code']]
    r.game=Game('spades');r.game.finished=True;r.game.winners=[0];r.game.metrics[0]['plays']=13;r.game.note('Finished','finish');main.save_events(r)
    return auth,r

def fake(monkeypatch,handler):
    calls=[]
    class Fake:
        def __init__(self,*a,**k):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*a):pass
        async def post(self,url,**kw):
            calls.append((url,kw));body=handler(url,kw)
            return SimpleNamespace(raise_for_status=lambda:None,json=lambda:body)
    monkeypatch.setattr(coach_bridge.httpx,'AsyncClient',Fake)
    return calls

def test_reply_narration_requires_owner_and_reuses_audio(team,monkeypatch):
    fake(monkeypatch,lambda url,params:{'text':'Follow suit.'})
    spoken=[]
    async def synthesize(text):
        spoken.append(text)
        return b'mock mp3'
    monkeypatch.setattr(main,'synthesize',synthesize)
    with TestClient(main.app) as alice, TestClient(main.app) as bob:
        user(alice,'Alice');user(bob,'Bob')
        reply=alice.post('/api/ask-jack',json={'message':'How do I play?'}).json()
        payload={'reply_id':reply['voiceId']}
        assert bob.post('/api/ask-jack/voice',json=payload).status_code==403
        for _ in range(2):
            audio=alice.post('/api/ask-jack/voice',json=payload)
            assert audio.headers['content-type']=='audio/mpeg' and audio.content==b'mock mp3'
        assert spoken==['Follow suit.']

def test_workflow_contract_and_prior_rounds(team,monkeypatch):
    calls=fake(monkeypatch,lambda u,k:{'result':{'text':'Your teamwork improved.','keyDecisions':['lead'],'pbmPrinciples':['Knowledge'],'learningGoal':'Practice bids','historyComparison':{'count':1},'verified':True,'usedGemini':True}})
    with TestClient(main.app) as c:
        account=user(c,'Analyst');finish(c);auth,_=finish(c)
        report=c.post('/api/report',json=auth).json()
        assert report['history_rounds']==1 and report['learningGoal']=='Practice bids' and report['verified']
        assert report['keyDecisions']==['lead'] and report['source'].startswith('Mastra (4 Agents)')
        url,kw=calls[-1];assert url.endswith('/api/workflows/postGameWorkflow/start-async')
        data=kw['json']['inputData'];assert data['playerName']=='Analyst' and 'SERVER-VERIFIED PLAYER HISTORY' in data['baseline']
        assert '"same_game_rounds":1' in data['baseline'] and account['id'] not in json.dumps(data)

def test_existing_agent_and_legacy_route_isolated(team,monkeypatch):
    calls=fake(monkeypatch,lambda u,k:{'text':'Your recorded results.','toolCalls':[{'toolName':'gameRules'}]})
    with TestClient(main.app) as a, TestClient(main.app) as b:
        user(a,'Alice');user(b,'Bob');auth,_=finish(a)
        answer=a.post('/api/jack/ask',json={'question':'My results?','game':'spades'}).json()
        assert answer['source']=='Mastra' and answer['toolsUsed']==['gameRules']
        url,kw=calls[-1];assert url.endswith('/api/agents/jackAssistantAgent/generate') and kw['json']['maxSteps']==5
        assert '"played": 1' in kw['json']['messages'][0]['content']
        assert b.post('/api/ask-jack',json={'message':'stats','playerName':'Alice','code':auth['code'],'token':auth['token']}).status_code==403
        result=b.post('/api/ask-jack',json={'message':'stats','playerName':'Alice','gameKind':'spades'}).json()
        assert result['reply']=='Your recorded results.'
        prompt=calls[-1][1]['json']['messages'][0]['content'];assert '"games": []' in prompt and 'Alice' not in prompt

def test_workflow_audio_cache_matches_v2_offset(team,monkeypatch):
    calls=fake(monkeypatch,lambda u,k:{'result':{'text':'Practice bids.','audioGenerated':True,'audioBase64':base64.b64encode(b'mocked-audio').decode()}})
    monkeypatch.setenv('ELEVENLABS_API_KEY','mock');monkeypatch.setenv('ELEVENLABS_VOICE_ID','mock')
    with TestClient(main.app) as c:
        user(c,'Reader');auth,r=finish(c);report=c.post('/api/report',json=auth).json()
        assert report['source'].endswith('ElevenLabs') and r.audio[('report',0,0)]==b'mocked-audio'
        voice=c.post('/api/voice',json=auth);assert voice.content==b'mocked-audio' and voice.headers['X-Jack-Next-Offset']=='-1'
        assert len(calls)==1

def test_workflow_failure_retains_history_in_gemini(team,monkeypatch):
    def handler(url,kw):
        if 'mastra.test' in url:raise RuntimeError('unreachable')
        return {'candidates':[{'content':{'parts':[{'text':'Practice bids.'}]}}]}
    calls=fake(monkeypatch,handler);monkeypatch.setenv('GEMINI_API_KEY','mock');monkeypatch.setenv('GEMINI_MODEL','mock')
    with TestClient(main.app) as c:
        user(c,'Fallback');finish(c);auth,_=finish(c)
        report=c.post('/api/report',json=auth).json();assert report['source']=='Gemini (direct fallback)' and report['history_rounds']==1
        assert len(calls)==3 and '"same_game_rounds":1' in calls[-1][1]['json']['contents'][0]['parts'][0]['text']
