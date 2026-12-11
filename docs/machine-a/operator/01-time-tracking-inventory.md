---
okf_version: "0.2"
type: Reference
id: MA-OPS-INVENTORY
title: "Time-tracking inventory: what IPOS stores with a date"
description: "Lists every object IPOS stores over time, how far back and how many weeks it reaches, and which stored keys link research, watch items, alerts, series and modules."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, operator, inventory, time-series, research, alerts]
---

# Time-tracking inventory

Extends [04-current-state-and-gaps.md](../dashboard/04-current-state-and-gaps.md); it does not repeat it. Measured 2026-12-10, read-only. The report holds schemas, column names, counts, date ranges and link keys only.

## Bottom line

- **Series, module, regime and budget are stored with a weekly date. The stored module, regime and budget history is only 11 weeks; the history layer recomputes 240 weeks (MA-03).** Series scores reach back 240 to 2,971 weeks. `agg_module`, `agg_regime`, `log_contradiction`, `log_forecast` and `fact_portfolio_weight` hold 11 weeks each, while `fact_score` holds 21 weeks in the same span (2026-07-17 to 2026-12-04).
- **Research is dated but sits in files, not in the warehouse, and carries no series or module key.** A research e-mail, its watch item and its claim id link to each other. Nothing links them to a series or module. The outcome category (NO_IMPACT / WATCH / REVIEW / HIGH_PRIORITY_REVIEW) is stored nowhere.
- **Chart-alert events live in Postgres, outside both DuckDB files, and the report draws none.** They link to a series through `symbol` (`ind:<series_id>` or a Yahoo ticker) and `context.series_id`. Live row counts were not read (see Failure guards). `data/ipos.duckdb` has no tables.

## Tracked objects

Weeks = distinct calendar weeks (Monday start). "none" in the key column means no series or module key exists.

| # | Object | Where stored | Date column | First date | Last date | Distinct weeks | Rows | Key to series or module |
|---|---|---|---|---|---|---|---|---|
| 1 | Series observation | `warehouse.fact_observation` | `obs_date` | 1970-01-02 | 2026-12-04 | 2,971 (15,347 dates) | 1,232,604 | `series_id` |
| 2 | Series OHLC (SPX only) | `warehouse.fact_ohlc` | `obs_date` | 1970-01-02 | 2026-12-04 | 2,971 (14,354 dates) | 128,998 | `series_id` |
| 3 | Series weekly canonical value | `warehouse.fact_weekly` | `as_of_date` (also `obs_date`) | 1970-01-02 | 2026-12-04 | 2,971 | 27,354 | `series_id` |
| 4 | Series feature (6 `feature_id`: pctile_156w, delta_1w/4w/12w, trend, z_104w) | `warehouse.fact_feature` | `as_of_date` | 1970-01-02 | 2026-12-04 | 2,971 | 163,750 | `series_id` |
| 5 | Series score and confidence | `warehouse.fact_score` | `as_of_date` | 1970-01-02 | 2026-12-04 | 2,971 (SPX, US10Y_STOOQ) down to 240 (9 series from 2022-05-06) | 27,354 | `series_id`; module via `dim_series.module_id` |
| 6 | Module score, confidence, stance value (8 modules) | `warehouse.agg_module` | `as_of_date` | 2026-07-17 | 2026-12-04 | 11 | 88 | `module_id` (and `stance_dim`) |
| 7 | Regime label (UNCERTAIN, then CHOPPY) | `warehouse.agg_regime.regime_label` | `as_of_date` | 2026-07-17 | 2026-12-04 | 11 | 11 | none (whole portfolio); same-week join to `agg_module.as_of_date` |
| 8 | Risk budget | `warehouse.agg_regime.risk_budget_0_100` (+ `risk_scaler`) | `as_of_date` | 2026-07-17 | 2026-12-04 | 11 | 11 | none (whole portfolio) |
| 9 | Confidence | `warehouse.agg_regime.confidence_0_100`, `regime_confidence`; `agg_module.module_confidence`; `fact_score.confidence_0_100` | `as_of_date` | 2026-07-17 (regime, module) / 1970-01-02 (series) | 2026-12-04 | 11 (regime, module); 2,971 max (series) | 11 / 88 / 27,354 | `module_id`, `series_id` at the lower levels |
| 10 | Contradiction | `warehouse.log_contradiction` (4 distinct `contradiction_id`, `severity`) | `as_of_date` (also `created_at`) | 2026-07-17 | 2026-12-04 | 11 | 28 | `details_json` key `_modules` (JSON only, no column) |
| 11 | Forecast per stance dimension | `warehouse.log_forecast` | `as_of_date`; `resolve_on` 2026-08-14 to 2027-06-04 | 2026-07-17 | 2026-12-04 | 11 (31 resolve dates) | 99 | `stance_dim` (duration, equity, commodities, usd only), `benchmark_series` |
| 12 | Portfolio weight per module | `warehouse.fact_portfolio_weight` (`weight_pct`, `value_eur`; values not shown here) | `as_of_date` | 2026-07-17 | 2026-12-04 | 11 | 88 | `module_id` |
| 13 | Series master data | `warehouse.dim_series` | `created_at` only (one load, 2026-12-05) | 2026-12-05 | 2026-12-05 | 1 | 22 | `series_id`, `module_id` (22 series in 8 modules) |
| 14 | Pipeline run | `warehouse.run_log` (13 `stage` values incl. `evidence_ingest`) | `as_of_date`, `started_at`, `finished_at` | 2026-07-17 | 2026-12-04 | 11 | 140 | none |
| 15 | Research e-mail (normalized note) | `data/inbox/research/*.md`, frontmatter `received_at`, `ingested_at` | `received_at` | 2025-11-27 | 2025-12-07 | 2 Monday-start weeks (3 notes, 3 Friday weeks in research_items.csv; all `ingested_at` 2026-11-05) | 3 | none (frontmatter keys: `attachment_refs`, `classification_hint`, `event_id`, `ingested_at`, `raw_eml`, `received_at`, `sender`, `source`, `source_message_id`, `subject`, `urls`) |
| 16 | Raw e-mail copy | `data/inbox/research/raw/*.eml` | none (file mtime 2026-12-09 only) | n/a | n/a | n/a | 3 | none |
| 17 | E-mail de-duplication index | `data/inbox/research/*.json` (keys: message ids) | none | n/a | n/a | n/a | 1 file, 6 keys | none |
| 18 | Research document drop (JSON card) | `data/inbox/research/*.json` (keys: `assets`, `claims`, `content`, `created_at`, `custody_url`, `karakeep_bookmark_id`, `note`, `retrieved_at`, `schema_version`, `source_id`, `source_urn`, `tags`, `title`, `url`) | `created_at`, `retrieved_at` | not read (values withheld) | not read | not computed | 1 | none |
| 19 | Ingest receipt, document | `data/inbox/research/.ingested/*.receipt.json` (keys: `claims_processed`, `drop_file`, `file_sha256`, `ingested_at`, `source_id`, `transcript_sha256`) | `ingested_at` | 2026-09-29 | 2026-09-29 | 1 | 4 | `source_id`, `claims_processed` |
| 20 | Ingest receipt, e-mail | `data/inbox/research/.ingested/*.register.receipt.json` (keys: `file`, `file_sha256`, `item_class`, `item_id`, `registered_at`) | `registered_at` | 2026-11-06 | 2026-11-06 | 1 | 3 | `item_id` |
| 21 | Claim | not stored as a record: built in memory by `build_claim` (`ipos/evidence/ingest.py:269`); only the id survives in receipts (`claims_processed`) and in `linked_claim_ids` | none | n/a | n/a | n/a | not countable | `claim_id` only |
| 22 | Evidence reference | `data/action_watch_register.json` `items[].evidence_refs` | `created_at` of the item | 2025-11-27 | 2026-09-29 | 4 (item level) | 4 of 7 items non-empty | none |
| 23 | Watch / action item | `data/action_watch_register.json` `items[]` (7 items: 5 WATCH, 2 ACTION; all `status` OPEN) | `created_at` | 2025-11-27 | 2026-09-29 | 4 (5 dates) | 7 | `instrument_or_topic` (free text; sector for ACTION), `linked_claim_ids` |
| 24 | Chart-alert event | Postgres `events` table, not DuckDB (`ipos/alerts/migrations/0001_init.sql:87-102`; families CHART_LINE, SYMBOL_RULE, INDICATOR_RULE, MACRO_RULE, SYSTEM) | `observed_at`, `created_at` | not read | not read | not read | not read | `symbol` (`ind:<series_id>` or Yahoo ticker), `context.series_id` |
| 25 | Weekly snapshot | `data/exports/snapshots/<date>/snapshot.json` (+ `report.html`, `report.md`, `snapshot.min.json`, `prompt_bundle.md`) | folder name = `as_of` | 2026-07-17 | 2026-12-04 | 12 | 12 folders | `indicators[].id`, `indicators[].module`, `modules` |
| 26 | Automation run status | `data/exports/automation_status.json` (keys: `last_run_timestamp`, `execution_status`, `exit_code`, `duration_seconds`, `log_file`, `snapshot_json`, `report_html`, `report_md`) | `last_run_timestamp` | latest only | latest only | 1 | 1 | none |
| 27 | E-mail fetch status | `data/exports/email_fetch_status.json` (keys: `timestamp`, `success`, `exit_code`, `duration_seconds`, `log_file`, `new_ingested`) | `timestamp` | latest only | latest only | 1 | 1 | none |

Notes on the table:

- Rows 1 to 4 and 5: the 9 series with 240 weeks (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL) start 2022-05-06. `fact_observation.vintage_id` marks 9,350 rows as `synthetic@...` (see RM-06) (22 series, `obs_date` 2022-05-06 to 2026-07-17). The latest snapshot reports `flags.synthetic_data = False`.
- Row 9: confidence exists at three levels (series, module, regime); only the regime level is drawn as a history.
- Row 15: `received_at` is the only per-e-mail date that is the sender's date. `ingested_at` is the local intake date.
- Row 25: snapshot 2026-07-24 exists, but `agg_module` and `agg_regime` have no row for 2026-07-24.
- Week gaps in rows 6 to 14: 10 of the 21 weeks since 2026-07-17 are missing (2026-07-24 to 2026-09-18, and 2026-10-16).

### Not relevant (no time dimension for the operator view)

| Table or file | Reason |
|---|---|
| `warehouse.meta` (6 rows) | Schema-migration bookkeeping (`key`, `value`, `updated_at`). |
| `data/ipos.duckdb` | Contains no tables or views (`information_schema.tables` returns 0 rows). |
| `warehouse` views | None exist (`table_type != 'BASE TABLE'` returns 0 rows). |
| `data/inbox/*.pdf`, `data/inbox/*.csv`, `data/inbox/archive/*.csv` | Portfolio and broker input. Content, names and amounts withheld by rule. |
| `data/exports/verify_b/` | Machine B local operator pages; outside Machine A scope. |
| `data/archive/{fred,stooq,ustreasury,yahoo}` | Raw connector downloads behind row 1; not read. |

## Links over time

| Pair | Stored key today? | Evidence |
|---|---|---|
| Research item -> series or module | **No** | E-mail frontmatter has no series or module key (row 15 key list). `WatchItem` has no `module_id` or `series_id` (`ipos/evidence/schemas.py:59-70`). Claim topic is free text (`instrument_or_topic`, `schemas.py:40-56`). |
| Research item -> watch item | **Yes** | E-mail: `linked_claim_ids=[CLM-<event_id_short>]` and `item_id` contain the e-mail `event_id` (`ipos/evidence/email_adapter.py:253,280`); e-mail receipt keys `file`, `item_id`. Document: `linked_claim_ids=[cid]` (`ipos/evidence/ingest.py:298`), receipt keys `source_id`, `claims_processed` (`ingest.py:315-320`). |
| Watch item -> module | **No** | No module column in `action_watch_register.json` items. ACTION items carry a sector (`ingest.py:295`); the action matrix lists item ids per sector in `active_register_items` (`ipos/portfolio/action_matrix.py:198,256`). That list is empty for 32 of 32 rows in `snapshots/2026-12-04/snapshot.json`. WATCH items have no sector. |
| Alert -> series | **Yes** (code and schema; live rows not read) | `events.symbol` plus `events.context` (`0001_init.sql:90,97`); `state_key` is the Yahoo symbol or `ind:<series_id>` (`ipos/alerts/track.py:89-91`); `CONTEXT_KEYS["INDICATOR_RULE"]` adds `series_id` (`ipos/alerts/events.py:37`). CHART_LINE and SYMBOL_RULE events carry a Yahoo ticker; `dim_series.source_locator` holds stooq or FRED locators, not Yahoo tickers. |
| Series -> module | **Yes** | `warehouse.dim_series.module_id` (22 series in 8 modules). One load date, so membership has no history. |
| Module -> regime and budget, same week | **Yes** | Join on `as_of_date` between `agg_module` and `agg_regime`. Module weights per series sit in `agg_module.params_json` (key `weights`). |
| Watch item -> claim | **Yes** | `items[].linked_claim_ids` (7 of 7 items non-empty). |
| Claim -> source document or e-mail | **Yes** | Document: `claims_processed` and `source_id` in the receipt. E-mail: `CLM-<event_id_short>` derived from `event_id`. The claim text and quote are not stored. |
| Contradiction -> module | **Yes** (JSON only) | `log_contradiction.details_json` keys `_modules`, `module(<id>)`. No column. |
| Alert -> module | **No** | `events` has no module column; reachable only through series. |
| Watch item -> series | **No** | `instrument_or_topic` is free text. |

Yes count: 7 of 11 pairs.

## What the operator cannot see over time today

1. Module, regime and budget show 11 weeks while 21 weeks of series scores exist since 2026-07-17 and up to 2,971 weeks overall (`agg_*` vs `fact_score`, 04-current-state-and-gaps.md; row 6-8 above).
2. Research arrival has no weekly view: nothing counts e-mails or documents per week, and `html.py` selects no research data (`grep -n "register\|research" ipos/report/html.py` finds no history query; histories at `html.py:63-171` read only `fact_score`, `agg_module`, `agg_regime`).
3. A research item cannot be placed against a series or module, because no key exists (Links table, row 1).
4. The research outcome category (NO_IMPACT, WATCH, REVIEW, HIGH_PRIORITY_REVIEW) is not stored; it appears only in `ipos/fixture_acceptance.py` and `configs/fixture_acceptance.yaml`. The register holds `item_class` (WATCH or ACTION) only.
5. A watch item shows no life cycle: one `created_at`, a single `status` (all 7 OPEN), no `updated_at`, `triggered_at` or `resolved_at` (`schemas.py:59-70`).
6. Claims and quotes are not kept as records; only ids survive (`ingest.py:269`, `ingest.py:320`).
7. Chart-alert events are in Postgres, outside the warehouse, and the report draws none (row 24; the `html.py` greps for "alert" find only the macro-event table).
8. The watch-item-to-module link is empty in practice: `active_register_items` is `[]` for all 32 action rows in the latest snapshot.
9. Module membership and weights have no history: `dim_series` has one load date (2026-12-05) and the weights are one JSON value per module-week.
10. Stored but not drawn: `log_contradiction` weekly rows, `log_forecast` (99 rows), `fact_portfolio_weight` (88 rows) and `fact_feature` (163,750 rows) have no history chart in `html.py`.
11. A forecast has no recorded outcome: `log_forecast` has `resolve_on` and `criterion` but no result or hit column (31 resolve dates, 2026-08-14 to 2027-06-04).
12. Placeholder data has no on-screen mark: 9,350 `synthetic@` observation rows (see RM-06) are marked only in `vintage_id` (see also gap "placeholder mark", V7 in 04-current-state-and-gaps.md).
13. The 12 snapshots and the 11 aggregate weeks do not match (2026-07-24 is a snapshot, not an aggregate week), so the two sources disagree on which weeks exist.
14. Intake and automation health have no history: `automation_status.json` and `email_fetch_status.json` each hold the latest run only; `run_log` has no e-mail fetch stage.

## Smallest data additions that would close each gap

| Gap # | Addition (table or file, column) | Class |
|---|---|---|
| 1, 13 | Rebuild `agg_module`, `agg_regime`, `log_contradiction`, `fact_portfolio_weight` for every week in `fact_score` with `ipos-replay`; the recomputed CSV already holds 240 weeks (`docs/machine-a/research-pack/data/module_scores_weekly_260w_recomputed.csv`) | derivable from stored data |
| 2 | Weekly count per source and `received_at` week, read from `data/inbox/research/*.md` frontmatter `received_at`, `ingested_at` and the receipts' `ingested_at` / `registered_at` | derivable from stored data |
| 3 | `action_watch_register.json` `items[].module_id` and `items[].series_id`; same two keys on the claim record | needs new capture |
| 3 (ACTION items only) | Map `items[].instrument_or_topic` (sector) to a module through `action_matrix` `sector` and `module` columns | derivable from stored data |
| 4 | `items[].outcome` (one of the four categories) plus `outcome_at` | needs new capture |
| 5 | `items[].updated_at`, `items[].resolved_at`, or an append-only status log keyed by `item_id` | needs new capture |
| 6 | A claim store (`claims.jsonl` or warehouse table `fact_claim`) with `claim_id`, `source_id`, `source_received_at`, `item_id`, `status` (no quote text in the public repository) | needs new capture |
| 7 | Export of Postgres `events` (`observed_at`, `family`, `symbol`, `state_to`, `context.series_id`) to `warehouse.log_alert_event`, with a Yahoo-ticker to `series_id` map built from `configs/registry.yaml` and `configs/indicator_universe.yaml` | derivable from stored data (live rows unverified) |
| 8 | Fill `active_register_items` from item `module_id` (gap 3) | needs new capture |
| 9 | Effective-dated `dim_series.module_id` (`valid_from`, `valid_to`); weekly weights already in `agg_module.params_json` | needs new capture (weights derivable) |
| 10 | Chart code only; data is stored | derivable from stored data |
| 11 | `log_forecast.resolved_value`, `log_forecast.hit` filled at `resolve_on` | needs new capture |
| 12 | Boolean `is_placeholder` derived from the 9-series placeholder list (history/series_history.csv data_state); weekly values carry no synthetic vintage (RM-06) | derivable from stored data |
| 14 | `warehouse.run_log` rows for e-mail fetch, or an append-only `data/exports/email_fetch_status.jsonl` | needs new capture |

14 gaps in 14 rows. Derivable from stored data: 6 rows (gaps 1/13, 2, 3 for ACTION items only, 7, 10, 12). Needs new capture: 8 rows (gaps 3, 4, 5, 6, 8, 9, 11, 14).

## Commands used

All run from `/mnt/c/GitDev/Investment`. DuckDB opened with `read_only=True`.

- `./.venv/Scripts/python.exe -I <script>`: per table in `warehouse.duckdb` and `ipos.duckdb`, `information_schema.tables` and `information_schema.columns`, `count(*)`, `min`, `max`, `count(distinct <date col>)`, `count(distinct date_trunc('week', <date col>))`.
- `select module_id, count(*), string_agg(series_id) from dim_series group by 1`
- `select series_id, min(as_of_date), max(as_of_date), count(*) from fact_score group by 1`
- `select count(*), count(distinct series_id), min(obs_date), max(obs_date) from fact_observation where vintage_id like 'synthetic@%'`
- `select distinct stage, status from run_log`; `select stage, count(*) from run_log group by 1`
- `select distinct module_id, stance_dim from agg_module`; `select json_extract(params_json,'$.weights') from agg_module limit 1`
- `select as_of_date, regime_label from agg_regime order by 1`
- `select distinct contradiction_id, severity from log_contradiction`; `select distinct json_keys(details_json::json) from log_contradiction`
- Python `json` on `data/action_watch_register.json`: item count, `item_class` and `status` counters, `created_at` range, key set.
- Python `os.listdir` on `data/exports/snapshots`; keys of `snapshots/2026-12-04/snapshot.json`; `active_register_items` count in `action_matrix.items`.
- Python keys-only read of `data/exports/automation_status.json` and `data/exports/email_fetch_status.json`.
- Python `os.walk("data/inbox")`: file counts by folder and extension, file mtimes, JSON key sets, e-mail frontmatter key names and date values only.
- `grep -nE "^class |^def |\.jsonl|\.json\b|data/" ipos/evidence/*.py`; `sed -n 28,78p ipos/evidence/schemas.py`; `sed -n 197,326p ipos/evidence/ingest.py`
- `grep -n "linked_claim_ids=\|evidence_refs=" ipos/evidence/ingest.py ipos/evidence/email_adapter.py`
- `grep -rnE "NO_IMPACT|HIGH_PRIORITY_REVIEW" --include=*.py --include=*.json --include=*.yaml ipos scripts configs`
- `grep -nE "agg_module|agg_regime|fact_score|history" ipos/report/html.py`; `grep -nE "^[A-Z_]+_WEEKS\s*=" ipos/report/html.py` (HEATMAP_WEEKS 52, AGG_WEEKS 26)
- `grep -nE "events|alert" ipos/report/html.py`
- `grep -nE "CREATE TABLE|^\s+[a-z_]+ +(text|bigint|...)" ipos/alerts/migrations/0001_init.sql`; `sed -n 74,96p ipos/alerts/track.py`
- `sed -n 1,40p orchestration/state.yaml`; `grep -nE "^#|NO_IMPACT|HIGH_PRIORITY" HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md`
- `cat docs/machine-a/dashboard/04-current-state-and-gaps.md`

## Failure guards

- Do not read "11 weeks" as the available history; it is the `agg_*` depth. Name the table with every week count.
- Do not claim alert coverage from this report: the Postgres `events` table was not queried (no credentials read, no connection opened). Rows 24 first/last dates and counts are unverified.
- Do not treat claims as stored: only claim ids exist (row 21).
- Do not infer a research-to-series link from `instrument_or_topic`; it is free text with no key.
- Row 18 dates are withheld; the one JSON card's `created_at` was not read.
- Do not copy e-mail subjects, senders, document titles, file names under `data/inbox`, holdings or amounts into this file. `docs/machine-c/`, `ipos/evidence/email_adapter.py` and `scripts/fetch_research_emails.py` hold another session's uncommitted work and were only read.
- Rerun the counts before building a view; `warehouse.duckdb` was last written 2026-12-05.
