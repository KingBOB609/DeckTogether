import json, random, time
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from backend import accounts, coach_history, learning, main, match_records
from backend.games import Game

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(coach_history,'ROOT',tmp_path);monkeypatch.setattr(main,'ROOT',tmp_path)
    monkeypatch.delenv('DATABASE_URL',raising=False);monkeypatch.setenv('JACK_REQUIRE_ACCOUNT','1');monkeypatch.setenv('JACK_SECURE_COOKIE','0')
    accounts.limits.clear();main.ROOMS.clear();yield;main.ROOMS.clear();accounts.limits.clear()

def user(c,name):
    r=c.post('/api/jack/register',json={'name':name,'email':name+'@test.example','password':'test-password-1234'});assert r.status_code==200
    return accounts.digest('account:'+r.json()['account']['id'])

def test_empty_and_isolation(isolated):
    with TestClient(main.app) as a, TestClient(main.app) as b:
        assert a.get('/api/jack/learning').status_code==401
        user(a,'Alice');user(b,'Bob')
        x=a.get('/api/jack/learning').json();assert x['matches']==0 and x['trend']==[] and x['active'] is None
        x=a.post('/api/jack/learning/goal',json={'key':'bid_accuracy'}).json();assert x['active']['baseline'] is None and x['active']['observations']==0
        assert b.get('/api/jack/learning').json()['active'] is None
        assert a.post('/api/jack/learning/goal',json={'key':'fake'}).status_code==400
        assert a.get('/api/jack/learning?game=other').status_code==400

def test_weighted_progress_and_milestone(isolated):
    with TestClient(main.app) as c:
        owner=user(c,'Alice');c.post('/api/jack/learning/goal',json={'key':'bid_accuracy'})
        start=time.time()+1
        with coach_history.database() as (db,p):
            learning.prepare(db)
            for i,pair in enumerate(([1,1],[2,3],[1,2],[0,1],[0,1],[0,1])):
                payload={'won':True,'points':5,'hands_completed':pair[1],'format':'full','learning_samples':{'bid_accuracy':pair}}
                db.execute('INSERT INTO jack_coach_rounds VALUES (?,?,?,?,?,?)',(owner,str(i),'spades',start+i,1,json.dumps(payload)))
        d=c.get('/api/jack/learning').json();assert d['active']['status']=='completed';assert d['active']['achieved_at']==start+2
        assert d['active']['value']==0 and any(m['title']=='First personalized goal' and m['value']==1 for m in d['milestones'])
        assert len(d['trend'])==6 and len(d['win_trend'])==6
        c.post('/api/jack/learning/goal',json={'key':'underbid'});assert c.get('/api/jack/learning').json()['active']['key']=='underbid'

@pytest.mark.parametrize('game',['spades','euchre','hearts','cheat'])
def test_metrics_are_real(game):
    g=Game(game,random.Random(22),match_format='quick')
    for _ in range(4000):
        if g.finished:break
        g.act(g.turn,g.bot_action(g.turn,'medium'))
    assert g.finished
    for seat in range(4):
        evidence=learning.samples(g,seat)
        assert all(den>0 and num>=0 for num,den in evidence.values())
        assert all(num<=den for key,(num,den) in evidence.items() if learning.GOALS[key][2]=='%')
        assert match_records.summary(g,seat)['learning_samples']==evidence
        if game=='spades':assert sum(evidence[k][0] for k in ('bid_accuracy','underbid','overbid'))==1
        if game=='hearts':assert evidence['hearts_penalty']==[g.points[seat],1]

def test_goal_completes_on_match_save(isolated):
    with TestClient(main.app) as c:
        owner=user(c,'Alice');c.post('/api/jack/learning/goal',json={'key':'bid_accuracy'})
        for i in range(3):
            g=Game('spades',match_format='quick');g.bids=[3,3,3,3];g.tricks=[3,3,3,4];g.finish()
            r=SimpleNamespace(code='TEST'+str(i),game=g,players=[SimpleNamespace(bot=False,coach_profile_hash=owner),None,None,None])
            coach_history.save_round(r)
        with coach_history.database() as (db,p):
            assert db.execute("SELECT status FROM jack_journey_goals WHERE profile_hash=?",(owner,)).fetchone()[0]=='completed'
        assert c.get('/api/jack/learning').json()['active']['value']==100


def test_measured_improvement_is_persistent_and_not_invented(isolated):
    with TestClient(main.app) as c:
        owner=user(c,'Alice')
        with coach_history.database() as (db,p):
            learning.prepare(db)
            payload={'won':False,'points':0,'hands_completed':5,'format':'full','learning_samples':{'bid_accuracy':[1,5]}}
            db.execute('INSERT INTO jack_coach_rounds VALUES (?,?,?,?,?,?)',(owner,'before','spades',time.time()-100,0,json.dumps(payload)))
        d=c.post('/api/jack/learning/goal',json={'key':'bid_accuracy'}).json();assert d['active']['baseline']==20
        for i in range(3):
            g=Game('spades',match_format='quick');g.bids=[3,3,3,3];g.tricks=[3,3,3,4];g.finish()
            r=SimpleNamespace(code='IMPROVE'+str(i),game=g,players=[SimpleNamespace(bot=False,coach_profile_hash=owner),None,None,None]);coach_history.save_round(r)
        d=c.get('/api/jack/learning').json();assert any('80 percentage points better than baseline' in m['title'] for m in d['milestones'])
        c.post('/api/jack/learning/goal',json={'key':'underbid'})
        assert any('80 percentage points better than baseline' in m['title'] for m in c.get('/api/jack/learning').json()['milestones'])
