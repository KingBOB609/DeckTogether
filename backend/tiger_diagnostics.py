"""Run inside the DigitalOcean Python service: python -m backend.tiger_diagnostics.

Read-only; no credentials or private event payloads printed. Each diagnostic is
independent so a missing relation cannot abort the remaining checks.
"""
import os
from .event_ingestion import COLUMNS, report

def main():
    url=os.getenv('DATABASE_URL')
    if not url:raise SystemExit('DATABASE_URL not configured')
    import psycopg
    checks=[
      ('database/search path',"SELECT current_database(),current_schema(),current_setting('search_path')"),
      ('game_events columns',COLUMNS),
      ('game_events constraints',"SELECT conname,pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid=to_regclass('game_events')"),
      ('game_events indexes',"SELECT indexname,indexdef FROM pg_indexes WHERE schemaname=(SELECT n.nspname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE c.oid=to_regclass('game_events')) AND tablename='game_events'"),
      ('event totals',"SELECT count(*),max(played_at),count(*) FILTER (WHERE played_at>=now()-interval '1 hour') FROM game_events"),
      ('event totals per game',"SELECT game,count(*),max(played_at) FROM game_events GROUP BY game ORDER BY max(played_at) DESC LIMIT 100"),
      ('pending batches',"SELECT count(*),coalesce(sum(attempts),0),to_timestamp(min(created_at)) FROM jack_event_outbox WHERE sent_at IS NULL"),
      ('sent batches',"SELECT count(*),to_timestamp(max(sent_at)) FROM jack_event_outbox WHERE sent_at IS NOT NULL"),
      ('analytics columns',"SELECT table_name,column_name,data_type FROM information_schema.columns WHERE table_name IN ('analytics_win_rates_by_game','analytics_daily_activity','analytics_hourly_events') ORDER BY table_name,ordinal_position"),
      ('win rate view',"SELECT pg_get_viewdef(to_regclass('analytics_win_rates_by_game'),true)"),
      ('daily activity view',"SELECT pg_get_viewdef(to_regclass('analytics_daily_activity'),true)"),
      ('hourly aggregate',"SELECT view_schema,view_name,hypertable_schema,hypertable_name,materialized_only,view_definition FROM timescaledb_information.continuous_aggregates WHERE view_name='analytics_hourly_events'"),
      ('refresh jobs',"SELECT job_id,proc_name,schedule_interval,scheduled,config FROM timescaledb_information.jobs WHERE proc_name='policy_refresh_continuous_aggregate'"),
      ('refresh job status',"SELECT j.job_id,s.last_run_status,s.last_successful_finish,s.next_start FROM timescaledb_information.jobs j JOIN timescaledb_information.job_stats s USING(job_id) WHERE j.proc_name='policy_refresh_continuous_aggregate'"),
    ]
    try:
        with psycopg.connect(url,connect_timeout=4,autocommit=True,options='-c statement_timeout=5000 -c default_transaction_read_only=on') as db:
            for title,sql in checks:
                print('\n--- '+title+' ---',flush=True)
                try:
                    for row in db.execute(sql):print(row,flush=True)
                except Exception as exc:report('diagnostic',exc)
    except Exception as exc:
        report('connect',exc)
        raise SystemExit(1) from None

if __name__=='__main__':main()
