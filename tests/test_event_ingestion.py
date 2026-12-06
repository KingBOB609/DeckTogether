import json
from contextlib import contextmanager
from types import SimpleNamespace as NS
from unittest.mock import MagicMock as Mock
from backend import event_ingestion as e

def test_expansion_actions_are_timestamped_and_private():
    r=NS(game=NS(round=1,winners=[0],points=[2,0]),telemetry=[],completed_at=100.0)
    e.action_event(r,0,{'type':'play','card':'AS','private':'secret'})
    e.action_event(r,1,{'type':'draw'})
    rows=e.expansion_rows(r)
    assert [x['seq'] for x in rows]==[1,2,3]
    assert rows[0]['timestamp']>0 and rows[-1]['timestamp']==100
    assert rows[0]['kind']=='play' and rows[-1]['kind']=='finish'
    assert 'AS' not in json.dumps(rows) and 'secret' not in json.dumps(rows)

def test_enqueue_batches_and_idempotence(monkeypatch):
    db=Mock()
    cursor=db.cursor.return_value.__enter__.return_value
    @contextmanager
    def database():yield db,'%s'
    monkeypatch.setattr(e.coach_history,'database',database)
    r=NS(code='ABC123',kind='war')
    rows=[dict(seq=i+1,timestamp=100+i,kind='play') for i in range(1001)]
    assert e.enqueue(r,'test-match',rows)
    batches=cursor.executemany.call_args.args[1]
    assert [len(json.loads(x[3])) for x in batches]==[500,500,1]
    assert [x[0] for x in batches]==['test-match:0','test-match:1','test-match:2']
    assert e.enqueue(r,'test-match',rows)
    assert cursor.executemany.call_count==1

def test_commit_failure_does_not_mark_saved(monkeypatch):
    @contextmanager
    def database():
        yield Mock(),'%s'
        raise RuntimeError('database connection interrupted')
    monkeypatch.setattr(e.coach_history,'database',database)
    r=NS(code='ABC123',kind='war')
    assert not e.enqueue(r,'test-match',[dict(seq=1,timestamp=100)])
    assert not getattr(r,'_events_saved',False)

def test_explicit_played_at_insert_and_jsonb():
    import pytest
    pytest.importorskip('psycopg')
    from psycopg.types.json import Jsonb
    from datetime import datetime, timezone
    db=Mock()
    db.execute.return_value.fetchone.return_value=('game_events',)
    db.execute.return_value.fetchall.return_value=[
        ('played_at','timestamp with time zone',True,True,'',''),
        ('game','text',True,False,'',''),
        ('room','text',True,False,'',''),
        ('seq','integer',True,False,'',''),
        ('recorded_at','double precision',True,False,'',''),
        ('payload','jsonb',True,False,'',''),
    ]
    cur=db.cursor.return_value.__enter__.return_value
    cur.rowcount=1
    assert e.insert_batch(db,'ABC123','war',[dict(seq=1,timestamp=100.0,kind='play')])==1
    stmt,rows=cur.executemany.call_args.args
    assert '"played_at"' in stmt.as_string(None)
    assert rows[0][3]==datetime.fromtimestamp(100,timezone.utc)
    assert isinstance(rows[0][-1],Jsonb)

def test_unsupported_required_column_is_reported():
    import pytest
    db=Mock()
    db.execute.return_value.fetchone.return_value=('game_events',)
    db.execute.return_value.fetchall.return_value=[
        (name,typ,True,False,'','') for name,typ in [
        ('room','text'),('seq','integer'),('played_at','timestamp with time zone'),('game','text'),('payload','text'),('unknown_required','text')]]
    with pytest.raises(e.EventSchemaError,match='unknown_required'):
        e.insert_batch(db,'ABC123','war',[dict(seq=1,timestamp=100)])
    assert not db.cursor.called

def test_worker_retries_failed_batch(monkeypatch):
    monkeypatch.setenv('DATABASE_URL','fake')
    db=Mock()
    row=('mid:0','ABC123','war','[{"seq":1,"timestamp":100}]',0)
    db.execute.return_value.fetchone.side_effect=[('jack_event_outbox',),row]
    @contextmanager
    def database():yield db,'%s'
    monkeypatch.setattr(e.coach_history,'database',database)
    monkeypatch.setattr(e,'insert_batch',Mock(side_effect=RuntimeError('bad schema')))
    e.drain(limit=1)
    assert any('attempts=attempts+1' in call.args[0] for call in db.execute.call_args_list)
    assert not any('SET sent_at=' in call.args[0] for call in db.execute.call_args_list)
