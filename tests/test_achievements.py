from types import SimpleNamespace
from backend.achievements import eligible, build_achievement_router
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import asyncio


def game(kind='euchre', finished=True):
    return SimpleNamespace(kind=kind, finished=finished, winners=[0,2], tricks=[3,0,2,0], points=[0,10,0,16],metrics=[{'successful_challenges':1}]*4,events=[{'timestamp':1}])


def test_badges():
    assert eligible(game(finished=False),0)==[]
    assert eligible(game(),0)==['Round Complete','Royal Victory','Perfect Partnership']
    assert eligible(game('hearts'),0)[-1]=='Heart of Steel'
    assert eligible(game('cheat'),0)[-1]=='Bluff Buster'
    assert eligible(game(),1)==['Round Complete']
    g=game();g.winners=[0,1,2,3];assert 'Royal Victory' not in eligible(g,0)


def test_auth_and_duplicate(monkeypatch):
    import backend.achievements as a
    g=game(); room=SimpleNamespace(code='ABC',game=g,lock=asyncio.Lock())
    def seat_for(r,token):
        if token!='ok':raise HTTPException(403,'invalid')
        return 0
    count={'prepare':0,'send':0}
    async def prepare(*args):
        count['prepare']+=1
        return {'signature':'test','status':'pending','badges':eligible(g,0)},'wire',123
    async def rpc(c,method,params):
        if method=='sendTransaction':count['send']+=1;return 'test'
        if method=='getSignatureStatuses':return {'value':[{'err':None,'confirmationStatus':'confirmed'}]}
        raise AssertionError(method)
    monkeypatch.setattr(a,'prepare',prepare);monkeypatch.setattr(a,'rpc',rpc)
    monkeypatch.setenv('SOLANA_ISSUER_KEYPAIR','mock')
    app=FastAPI();app.include_router(build_achievement_router(lambda code:room,seat_for))
    with TestClient(app) as c:
        assert c.post('/api/achievements/claim',json={'code':'ABC','token':'no'}).status_code==403
        g.finished=False
        assert c.post('/api/achievements/claim',json={'code':'ABC','token':'ok'}).status_code==409
        g.finished=True
        for _ in range(2):
            r=c.post('/api/achievements/claim',json={'code':'ABC','token':'ok'});assert r.json()['status']=='confirmed'
        assert count=={'prepare':1,'send':1}


def test_expansion_receipts_and_retry(monkeypatch,tmp_path):
    import sqlite3
    from contextlib import contextmanager
    import backend.achievements as a
    from backend.expansion.api import db_schema
    @contextmanager
    def database():
        with sqlite3.connect(tmp_path/'receipts.sqlite3') as db:
            yield db,'?'
    monkeypatch.setattr(a.coach_history,'database',database)
    monkeypatch.setattr(a.accounts,'current',lambda req:{'id':'player-a'})
    monkeypatch.setattr(a.accounts,'rate',lambda *args:None)
    monkeypatch.setenv('SOLANA_ISSUER_KEYPAIR','mock')
    with database() as (db,p):
        db_schema(db)
        for owner,match,outcome in [('player-a','complete','win'),('player-a','unfinished','forfeit'),('player-b','foreign','win')]:
            db.execute('INSERT INTO jack_expansion_history VALUES (?,?,?,?,?,?,?)',(owner,match,'crazy-eights',outcome,1,1,'{}'))
    sent=[]; prepared=[]; confirmed=False
    async def prepare(client,kind,badges):
        prepared.append((kind,badges))
        return {'signature':'test-signature','status':'pending','badges':badges,'game':kind},'identical-signed-wire',100
    async def rpc(client,method,params):
        nonlocal confirmed
        if method=='sendTransaction':
            sent.append(params[0])
            if len(sent)==1:raise TimeoutError()
            confirmed=True
            return 'test-signature'
        if method=='getSignatureStatuses':
            return {'value':[{'err':None,'confirmationStatus':'confirmed'} if confirmed else None]}
        if method=='getBlockHeight':return 50
        raise AssertionError(method)
    monkeypatch.setattr(a,'prepare',prepare);monkeypatch.setattr(a,'rpc',rpc)
    app=FastAPI();app.include_router(a.build_achievement_router(lambda _:None,lambda *_:0))
    with TestClient(app) as c:
        assert c.get('/api/achievements/eligible').json()['matches']==[{'match_id':'complete','game':'crazy-eights','badges':['Round Complete','Royal Victory']}]
        for bad in ('foreign','unfinished','missing'):
            assert c.post('/api/achievements/expansion/claim',json={'match_id':bad}).status_code==404
        r=c.post('/api/achievements/expansion/claim',json={'match_id':'complete'})
        assert r.status_code==200 and r.json()['status']=='pending'
        assert '_wire' not in r.json()
        assert c.get('/api/achievements/eligible').json()['matches']==[]
        saved=c.get('/api/achievements/receipts').json()['receipts']
        assert len(saved)==1 and '_wire' not in saved[0]
        r=c.post('/api/achievements/receipts/status',params={'match_id':'expansion:complete'})
        assert r.status_code==200 and r.json()['status']=='confirmed'
        r=c.post('/api/achievements/expansion/claim',json={'match_id':'complete'})
        assert r.json()['signature']=='test-signature' and r.json()['status']=='confirmed'
        assert len(prepared)==1 and sent==['identical-signed-wire']*2

def test_issuer_health_and_validation(monkeypatch):
    import backend.achievements as a
    from solders.keypair import Keypair
    key=Keypair()
    monkeypatch.setattr(a.accounts,'rate',lambda *args:None)
    async def balance(client,issuer):
        assert issuer.pubkey()==key.pubkey()
        return 100000
    monkeypatch.setattr(a,'issuer_balance',balance)
    app=FastAPI();app.include_router(a.build_achievement_router(lambda _:None,lambda *_:0))
    with TestClient(app) as c:
        monkeypatch.delenv('SOLANA_ISSUER_KEYPAIR',raising=False)
        assert c.get('/api/achievements/health').json()['ready'] is False
        monkeypatch.setenv('SOLANA_ISSUER_KEYPAIR','invalid')
        assert c.get('/api/achievements/health').json()['ready'] is False
        for raw in (key.to_json(),str(key)):
            monkeypatch.setenv('SOLANA_ISSUER_KEYPAIR',raw)
            info=c.get('/api/achievements/health').json()
            assert info['ready'] is True and info['issuer']==str(key.pubkey())
            assert raw not in str(info)
