# RUN-15-W1 report (build wave W1, Yahoo indicators)

Result: 6/6 done-when met; pytest 685 passed / 685 (153 earlier test functions + 22 new in test_track_w1.py; 685 counts parametrised cases).

## Done-when evidence
1. MET. `daily` track step run against LIVE Yahoo in a throwaway schema (`/tmp/proof_w1.py`, schema dropped after; live tables untouched). Bars 1d per symbol: CL=F 756, EURUSD=X 782, GC=F 756, ^GSPC 755, HG=F 756, ^NDX 755, ^RUT 755, ^TNX 755, ^VIX 756 (all >= 300); bars 1h: 0. Run 1: `status=DEGRADED fetched=6826 rows=96 seeded=96 transitions=0 events_inserted=0` (DEGRADED = F-PRICE-03 for 2-3 off-XNYS timestamps on GC=F, HG=F, CL=F, ^VIX; bars dropped).
2. MET. Same run: rule_state 96 rows = {CL=F 11, EURUSD=X 10, GC=F 11, ^GSPC 11, HG=F 11, ^NDX 11, ^RUT 11, ^TNX 10, ^VIX 10}; events: none. Test `test_done_when_2_3_*` in tests/alerts/test_track_w1.py asserts 96 rows / 0 events (66 + 30).
3. MET. Run 2 live: `status=OK fetched=77 rows=0 seeded=0 events_inserted=0`; rule_state still 96, events none. Also unit test (same test).
4. MET. `pytest tests/alerts/test_track_w1.py -s -k done_when_4` output (forced ^GSPC RULE-MA200 flip, rerun, dry-run digest):
```
IPOS alerts 2026-12-11 07:00 Berlin | 1 events

INDICATORS (1)
SPX
- MA200 filter negative: close 7258.07 below MA200 7372.76 (07:00)

Information only. IPOS places no orders.
```
5. MET. T-TRACK-01 (22 entries, DAX covered, 134+22=156 rows, F-TRACK-01 negative), T-TRACK-02, T-TRACK-03 (one 1d batch, no 1h), T-TRACK-05 (EURUSD=X RULE-SYM-OVERLAP MID->LOW single event; rerun 0; 199-session negative) all pass in tests/alerts/test_track_w1.py (22 passed). Also T-TRACK-11, T-TRACK-14.
6. MET. Full `pytest tests/alerts -rA`: `685 passed in 109.35s`. (The single `ERROR` text in the output is a captured yfinance log line of an existing test, not a failure.)

## Deploy
`docker compose build ipos-watch` OK (tag 20261210-1144); `init-db: schema at version 4; applied 0004`; `up -d ipos-watch` -> healthy; SCHEDULE line shows `next_daily=2026-12-11T06:05:00+00:00 track=on`.

## Changes (file:line)
- ipos/alerts/track.py (new): STEP :37, INDICATOR_RULE_SET :63, RULE_IDS_ALL :64, load_indicators :167, applicable_rules :209, run_track :228
- configs/indicator_universe.yaml (new): 22 rows
- ipos/alerts/rules/run.py: evaluate_symbol :84 (family, rule_ids, series_id), run_rules :252 (family, rule_ids, series_ids, step)
- ipos/alerts/rules/store.py: INDICATOR_RULE_IDS :12, validate_rule_id :43
- ipos/alerts/price.py: WeekdaysCalendar :49, run_price `intervals` :297
- ipos/alerts/events.py: FAMILIES :21, NULL_SYMBOL_FAMILIES :22, CONTEXT_KEYS INDICATOR_RULE :37 / MACRO_RULE :38
- ipos/alerts/migrations/0004_track_families_daily_job.sql (new): events_family_check, events_check, runs_job_check
- ipos/alerts/digest.py: SECTIONS :39, MAX_LINES :41, HEADING_BY_CONTEXT :42 (series_id headers, cap + "+N more changes")
- ipos/alerts/ops.py: DAILY_AT :42, daily_at :180, next_daily :185, next_job :192, _daily_body :574, run_daily :768, record_dropped_slot :809 (daily branch)
- ipos/alerts/cli.py: cmd_daily_once :128
- deploy/chart-alerts/compose.yaml :54 (env + two read-only config mounts); ipos-watch/Dockerfile and Dockerfile.dockerignore (registry.yaml, indicator_universe.yaml)
- tests/alerts/test_track_w1.py (new, 22 tests); tests/fixtures/alerts/ind_*_1d.csv (9 real Yahoo files)
- tests/alerts/test_migrations.py and test_lines.py:398: migration-count expectations 3 -> 4 (consequence of 0004; no assertion loosened)

## Spec ambiguities and resolutions (no spec edits)
- a) Rule set: spec says waves 2/3 rules apply automatically via tags, but done-when fixes 96 rows (66+30) = the 13 built+wave1 rules, while code has 37 rules. Resolved: INDICATOR_RULE_SET = BUILT+WAVE1 (13); NEEDS covers all 37; later waves extend the tuple.
- b) Section 10 spec amendments (event-store, digest-sender, INTERACTIONS, operations, price-feed, rule-catalogue-full, index) NOT made: conflicts with "no spec edits"; left for the batched spec run (RULINGS).
- c) Calendar check: ^GSPC/^NDX/^RUT/^TNX match XNYS. GC=F/HG=F/CL=F have 2 off-XNYS bars, ^VIX 3 (kept XNYS, bars dropped with F-PRICE-03 PARTIAL finding, hence DEGRADED on first run). EURUSD=X mismatched (27 of 782 bars off XNYS) -> new WEEKDAYS calendar for it.
- d) Real Yahoo CSV fixtures added for the 9 symbols (fetched 2026-12-10).
- e) MACRO_RULE family and null-symbol CHECK widened in the same migration 0004 (spec describes them jointly); unused until W4. IND-SCORE-BAND accepted as rule id, emitted from W4.
- f) Daily job at 07:05 Europe/Berlin every day; no startup catch-up for a missed daily run (waits for the next 07:05).
- g) Live proof of done-when 1-3 ran in a scratch schema of the live Postgres; the live `public` tables are first populated by the 07:05 daily job (not run manually).
