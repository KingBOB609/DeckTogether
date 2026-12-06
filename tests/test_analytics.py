import sys
from datetime import date, datetime, timezone
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from backend import analytics as a


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://test:secret@fake/db')
    monkeypatch.setattr(a, '_cache', {})
    monkeypatch.setattr(a, '_retry_after', 0.0)
    app = FastAPI()
    app.include_router(a.router)
    return TestClient(app)


def fake_db(monkeypatch, fail=False):
    calls = []
    class DB:
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, params=()):
            calls.append((sql, params))
            if fail: raise RuntimeError('postgresql://test:secret@fake/db')
            if 'win_rates' in sql:
                rows = [{'aggregate': {'game': 'spades', 'wins': 5,
                         'win_rate': .5, 'profile_hash': 'private'}}]
            elif 'daily_activity' in sql:
                rows = [{'play_date': date(2026, 12, 5), 'game': 'spades',
                         'rounds_played': 10, 'wins': 5}]
            elif 'hourly_events' in sql:
                rows = [{'hour_bucket': datetime(2026, 12, 5, tzinfo=timezone.utc),
                         'game': 'spades', 'total_events': 20}]
            else: rows = []
            return SimpleNamespace(fetchall=lambda: rows)
    def connect(url, **kw):
        calls.append(('connect', kw))
        return DB()
    monkeypatch.setitem(sys.modules, 'psycopg', SimpleNamespace(connect=connect))
    monkeypatch.setitem(sys.modules, 'psycopg.rows', SimpleNamespace(dict_row=object()))
    return calls


def test_public_aggregates_and_cache(client, monkeypatch):
    calls = fake_db(monkeypatch)
    r = client.get('/api/analytics')
    assert r.status_code == 200
    body=r.json();meta=body.pop('meta');assert meta['truncated']=={'win_rates':False,'daily_activity':False,'hourly_events':False}
    assert body == {'window_days': 30,
        'win_rates': [{'game': 'spades', 'wins': 5, 'win_rate': .5}],
        'daily_activity': [{'play_date': '2026-12-05', 'game': 'spades', 'rounds_played': 10, 'wins': 5}],
        'hourly_events': [{'hour_bucket': '2026-12-05T00:00:00+00:00', 'game': 'spades', 'total_events': 20}]}
    assert r.headers['Cache-Control'] == 'public, max-age=30'
    assert 'READ ONLY' in calls[1][0]
    assert [p for s,p in calls if 'INTERVAL' in s] == [(30,), (30,)]
    assert calls[0][1]['connect_timeout'] == 4
    count = len(calls)
    assert client.get('/api/analytics?days=30').json() == r.json()
    assert len(calls) == count


def test_windows_and_validation(client, monkeypatch):
    calls = fake_db(monkeypatch)
    assert client.get('/api/analytics?days=0').json()['window_days'] == 1
    assert client.get('/api/analytics?days=999').json()['window_days'] == 90
    assert client.get('/api/analytics?days=bad').status_code == 422
    assert [p for s,p in calls if 'INTERVAL' in s] == [(1,), (1,), (90,), (90,)]


def test_missing_configuration(client, monkeypatch):
    monkeypatch.delenv('DATABASE_URL')
    assert client.get('/api/analytics').status_code == 503


def test_error_redaction_and_cooldown(client, monkeypatch):
    calls = fake_db(monkeypatch, fail=True)
    r = client.get('/api/analytics')
    assert r.status_code == 503 and 'secret' not in r.text
    assert r.headers['Retry-After'] == '5'
    count = len(calls)
    assert client.get('/api/analytics?days=7').status_code == 503
    assert len(calls) == count


def test_concurrent_cache_miss_is_bounded(client, monkeypatch):
    calls = fake_db(monkeypatch)
    with a._refresh:
        assert client.get('/api/analytics').status_code == 503
    assert not calls


def test_csv_uses_same_cache_and_fixed_columns(client,monkeypatch):
    calls=fake_db(monkeypatch)
    assert client.get('/api/analytics').status_code==200
    n=len(calls)
    r=client.get('/api/analytics/daily_activity.csv')
    assert r.status_code==200
    assert r.text.splitlines()==['play_date,game,rounds_played,wins','2026-12-05,spades,10,5']
    assert r.headers['x-jack-truncated']=='false'
    assert len(calls)==n
    assert client.get('/api/analytics/private.csv').status_code==404
    assert a.csv_cell('=IMPORTXML("url","x")').startswith("'=")
