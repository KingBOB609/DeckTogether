# Tiger Data synchronization runbook (v1.6.7)

## What changed

The original event insert used five positional columns (room, seq, recorded_at, game, payload), incompatible with a schema that adds a required played_at column. Expansion games did not send events at all. The original replay error could short-circuit event ingestion.

Completed non-tutorial original matches and expansion matches now queue events in jack_event_outbox. Original logs retain their existing payload; expansion telemetry records one public action type/seat/time per accepted move plus deal and finish. The worker drains up to four 500-row batches every ten seconds, with backoff after failures. This is **completion-based ingestion**, not a live stream of unfinished moves. Event timestamps describe the actual time of play. No private expansion cards, chat, or account secrets are added.

The worker resolves the existing game_events schema, explicitly names columns, supplies UTC played_at and legacy recorded_at when present, and supports text/json/jsonb payloads. Unsupported mandatory columns produce a schema error and keep the batch pending. It never converts, drops, or replaces an existing hypertable. On a fresh PostgreSQL database only, it creates a compatible ordinary event table; hypertable conversion is a separate administrative decision. SQLite remains supported for local use.

The outbox is a regular PostgreSQL table. The event batch and sent marker commit together; sent markers are retained but their payloads cleared. The worker uses row locking and savepoints; retries do not repeat a committed batch. Existing unique constraints can suppress conflicting inserts (compare rows and requested in the log). A database outage before the outbox commit is not durable: finished seats remain attached for retry when possible, but an app restart during that outage can still lose in-memory data. In-progress games and historical missing events are not automatically backfilled.

## Deploy and diagnose

1. Deploy main from Jacob4741/DeckTogether. Check /api/health for version 1.6.7. In DigitalOcean Activity, check the deployed commit and repository.
2. Open Runtime Logs for the Python/FastAPI service, not the Mastra service. Search TIGER_EVENTS and TIGER_ANALYTICS.
3. In the Python service Console run:
   `python -m backend.tiger_diagnostics`
   This read-only script prints columns, constraints, indexes, raw event counts, outbox counts, view definitions and aggregate jobs. It does not print DATABASE_URL or private payloads.
4. Finish one new online original match and one new expansion match. Offline practice, tutorials and incomplete matches are not counted.
5. Look for TIGER_EVENTS queued and TIGER_EVENTS inserted; then rerun diagnostics. On failure, check stage=enqueue or stage=insert, error, sqlstate, table, column and constraint. 23502 is not-null; 42703 undefined column; 42804 datatype mismatch; 42501 insufficient privilege; 23505 unique violation. If unsupported mandatory columns are reported, send the printed schema, not credentials.
6. A pending outbox means that event delivery is not complete. Fix the schema or permissions and the worker retries automatically.

Useful SQL in Tiger SQL editor (adjust schema if not public):

```sql
SELECT count(*) AS event_count, max(played_at) AS newest_event FROM game_events;
SELECT game,count(*) AS events,max(played_at) AS newest
FROM game_events GROUP BY game ORDER BY newest DESC;
SELECT count(*) FILTER (WHERE sent_at IS NULL) AS pending_batches,
       count(*) FILTER (WHERE sent_at IS NOT NULL) AS sent_batches
FROM jack_event_outbox;
SELECT view_schema,view_name,hypertable_name,materialized_only,view_definition
FROM timescaledb_information.continuous_aggregates
WHERE view_name='analytics_hourly_events';
SELECT job_id, schedule_interval, config, scheduled
FROM timescaledb_information.jobs WHERE proc_name='policy_refresh_continuous_aggregate';
```

Keep the existing DEFAULT now() if appropriate. No trigger is required for this backend, because it supplies a non-null actual played_at. A trigger that substitutes now() for NULL can mask missing event times and does not repair positional inserts or missing ingestion paths.

## Continuous aggregate

Inspect the source hypertable, bucket width, retention and existing policies before changing anything. If analytics_hourly_events is a time-based continuous aggregate over game_events and the existing policy is appropriate, enabling real-time queries is optional:

```sql
ALTER MATERIALIZED VIEW public.analytics_hourly_events
SET (timescaledb.materialized_only = false);
```

If it has no refresh policy, and the bucket is one hour and raw data is retained for at least seven days, an example is:

```sql
SELECT add_continuous_aggregate_policy('public.analytics_hourly_events',
 start_offset => INTERVAL '7 days',
 end_offset => INTERVAL '1 hour',
 schedule_interval => INTERVAL '15 minutes',
 if_not_exists => true);
```

Do not blindly add a second overlapping policy or refresh more history than raw retention permits. Real-time aggregation includes newer raw data; historical late arrivals within already materialized buckets still require refresh. Inspect existing job status. See https://www.tigerdata.com/docs/build/continuous-aggregates/refresh-policies and https://www.tigerdata.com/docs/learn/continuous-aggregates/real-time-aggregates.

## Dashboard / Sheets

The existing /api/analytics endpoint returns win_rates, daily_activity, hourly_events and meta with generated_at, limits and truncation indicators. Win rates are all-time; daily/hourly are limited to 1–90 days, default 30. Each request returns up to 100 win-rate, 300 daily and 500 hourly rows, newest first for activity. These are bounded snapshots, not an exhaustive history; use a shorter window if truncated. Existing view definitions remain untouched: whether win rates/daily counts cover expansion games depends on their source SQL.

CSV endpoints:
- https://jackofallgames.club/api/analytics/win_rates.csv
- https://jackofallgames.club/api/analytics/daily_activity.csv?days=7
- https://jackofallgames.club/api/analytics/hourly_events.csv?days=1

Use one IMPORTDATA formula per sheet at A1, e.g. =IMPORTDATA("https://jackofallgames.club/api/analytics/hourly_events.csv?days=1"). Clear cells in the spill range first. Sheets refresh timing is controlled by Google, not the app. Do not append every raw game event to Sheets. All CSV exports share the 60-second JSON cache; HTTP cache 30 seconds. A CSV response includes X-Jack-Truncated. CSV columns are fixed and formula-like strings escaped.

Tiger Cloud Import from URL is a one-time file importer, not live syncing; do not import the website's HTML URL.

## Verification limits

Production database credentials/schema/permissions and actual aggregate jobs were not accessible from development. Run the diagnostic and the above two completed-game tests after deployment. The endpoint is read-only and no existing views are replaced. No new API keys needed; the DB role must be able to create the outbox table/index and write game_events.
