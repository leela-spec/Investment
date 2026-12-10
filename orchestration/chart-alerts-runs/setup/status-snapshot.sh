#!/usr/bin/env bash
# Read-only snapshot of the alert pipeline state as JSON (for the operator status page). Prints no secret.
set -euo pipefail
q() { docker exec ki-basis-shared-postgres psql -U postgres -d priv_ipos_alerts -Atc "$1"; }
echo '{'
echo '"rule_state":';      q "select coalesce(json_agg(r order by r.symbol, r.rule_id),'[]') from (select symbol, rule_id, state, last_session_date::text as session from rule_state) r;"; echo ','
echo '"lines":';           q "select coalesce(json_agg(l),'[]') from (select l.line_id, l.symbol, l.kind, s.state, s.level::float as level from lines l left join line_state s using(line_id) where l.removed_at is null order by l.symbol, l.line_id) l;"; echo ','
echo '"runs":';            q "select coalesce(json_agg(r),'[]') from (select job, scheduled_for::text as slot, terminal_state, step_results from runs order by started_at desc limit 12) r;"; echo ','
echo '"events":';          q "select coalesce(json_agg(e),'[]') from (select family, symbol, subject_id, state_to, text, observed_at::text as at, digest_id is not null as sent from events order by created_at desc limit 20) e;"; echo ','
echo '"bars":';            q "select coalesce(json_agg(b),'[]') from (select symbol, count(*) filter (where interval='1d') as d1, count(*) filter (where interval='1h') as h1, max(ts_utc)::text as newest from bars group by symbol order by symbol) b;"; echo ','
echo '"last_close":';      q "select coalesce(json_agg(c),'[]') from (select distinct on (symbol) symbol, close::float as close, session_date::text as session from bars where interval='1d' and complete order by symbol, ts_utc desc) c;"
echo '}'
