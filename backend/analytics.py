"""Public, aggregate-only Tiger Data analytics; no gameplay writes."""
import csv
import io
import logging
from datetime import datetime, timezone
import os
import time
from threading import Lock

from fastapi import APIRouter, HTTPException, Response

router = APIRouter()
log = logging.getLogger(__name__)
CACHE_SECONDS = 60
LIMITS = {'win_rates': 100, 'daily_activity': 300, 'hourly_events': 500}
CSV_FIELDS = {'daily_activity': ['play_date','game','rounds_played','wins'], 'hourly_events': ['hour_bucket','game','total_events']}
_cache = {}
_refresh = Lock()
_retry_after = 0.0

# The existing win-rate view may use different aggregate column names.
# Never forward arbitrary columns (such as player names, hashes or payloads).
WIN_FIELDS = frozenset({
    'rounds_played', 'total_rounds', 'rounds', 'matches_played', 'total_matches',
    'games_played', 'total_games', 'played', 'wins', 'total_wins', 'losses',
    'draws', 'win_rate', 'win_rate_pct', 'win_percentage', 'win_pct',
})


def _query(url, days):
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(url, row_factory=dict_row, connect_timeout=4) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        conn.execute("SET LOCAL statement_timeout = '3000ms'")
        conn.execute("SET LOCAL lock_timeout = '1000ms'")
        rows = conn.execute(
            'SELECT to_jsonb(v) AS aggregate FROM analytics_win_rates_by_game v '
            'ORDER BY game LIMIT 101'
        ).fetchall()
        win_rates = []
        seen = set()
        for row in rows:
            item = row['aggregate']
            game = item['game']
            if not isinstance(game, str) or game in seen:
                raise ValueError('Expected one win-rate aggregate per game')
            seen.add(game)
            win_rates.append({'game': game, **{
                k: v for k, v in item.items()
                if k in WIN_FIELDS and (v is None or type(v) in (int, float))
            }})
        daily = conn.execute('''
            SELECT play_date, game, rounds_played, wins
            FROM analytics_daily_activity
            WHERE play_date >= CURRENT_DATE - (%s * INTERVAL '1 day')
            ORDER BY play_date DESC, rounds_played DESC, game
            LIMIT 301
        ''', (days,)).fetchall()
        hourly = conn.execute('''
            SELECT hour_bucket, game, total_events
            FROM analytics_hourly_events
            WHERE hour_bucket >= NOW() - (%s * INTERVAL '1 day')
            ORDER BY hour_bucket DESC, game
            LIMIT 501
        ''', (days,)).fetchall()
    data=dict(win_rates=win_rates,daily_activity=daily,hourly_events=hourly)
    return dict(window_days=days, **{k:v[:LIMITS[k]] for k,v in data.items()},
                meta={'generated_at':datetime.now(timezone.utc).isoformat(),'limits':LIMITS,'truncated':{k:len(v)>LIMITS[k] for k,v in data.items()}})


def _unavailable():
    return HTTPException(503, 'Analytics temporarily unavailable',
                         headers={'Retry-After': '5'})


@router.get('/api/analytics')
def get_analytics(response: Response, days: int = 30):
    global _retry_after
    url = os.getenv('DATABASE_URL')
    if not url:
        raise HTTPException(503, 'DATABASE_URL not configured')
    days = max(1, min(days, 90))
    now = time.monotonic()
    cached = _cache.get(days)
    if cached and cached[0] > now:
        response.headers['Cache-Control'] = 'public, max-age=30'
        return cached[1]
    # Do not let concurrent requests occupy many DB connections or wait on a lock.
    if now < _retry_after or not _refresh.acquire(blocking=False):
        raise _unavailable()
    try:
        now = time.monotonic()
        cached = _cache.get(days)
        if cached and cached[0] > now:
            response.headers['Cache-Control'] = 'public, max-age=30'
            return cached[1]
        if now < _retry_after:
            raise _unavailable()
        try:
            result = _query(url, days)
        except Exception as exc:
            _retry_after = time.monotonic() + 5
            log.warning('TIGER_ANALYTICS query failed error=%s sqlstate=%s table=%s column=%s',type(exc).__name__,getattr(exc,'sqlstate',None),getattr(getattr(exc,'diag',None),'table_name',None),getattr(getattr(exc,'diag',None),'column_name',None))
            raise _unavailable() from None
        _cache[days] = (time.monotonic() + CACHE_SECONDS, result)
        # At most 90 keys, one per allowed integer window.
        response.headers['Cache-Control'] = 'public, max-age=30'
        return result
    finally:
        _refresh.release()


def csv_cell(value):
    # Prevent spreadsheet formula injection, including malformed game labels.
    if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@','\t','\r','\n')):
        return "'"+value
    if isinstance(value,(datetime,)):return value.isoformat()
    return value

@router.get('/api/analytics/{dataset}.csv')
def export_csv(dataset:str, days:int=30):
    if dataset not in LIMITS:raise HTTPException(404,'Unknown analytics dataset')
    response=Response()
    data=get_analytics(response,days)
    fields=CSV_FIELDS.get(dataset,['game']+sorted(WIN_FIELDS))
    output=io.StringIO(newline='')
    writer=csv.DictWriter(output,fieldnames=fields,extrasaction='ignore')
    writer.writeheader()
    for row in data[dataset]:
        writer.writerow({k:csv_cell(v) for k,v in row.items()})
    return Response(output.getvalue(),media_type='text/csv',
                    headers={'Cache-Control':response.headers['Cache-Control'],
                             'X-Jack-Truncated':str(data['meta']['truncated'][dataset]).lower()})
