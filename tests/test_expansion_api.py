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
    accounts.limits.clear();api.ROOMS.clear();app=FastAPI();app.include_router(accounts.router);app.include_router(api.router)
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
