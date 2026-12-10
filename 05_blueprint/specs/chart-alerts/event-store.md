---
type: Specification
id: IPOS-SPEC-ALERT-EVENTS-001
title: "EVENTS: event store"
description: "Receives Event records from LINEEVAL, RULES and OPS, writes each state change once to Postgres table events, and serves unsent events to DIGEST."
tags: [ipos, spec, chart-alerts, events]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-DIGEST-001, IPOS-SPEC-ALERT-OPS-001]
---

# EVENTS: event store

**Bottom line:** EVENTS stores every alert fact as one `Event` row, keyed by a hash of the dedupe key, so a repeated state change inserts nothing. A row stays unsent until DIGEST confirms delivery. EVENTS holds no portfolio, position, cash, broker or order data.

## 1. Requirements [P0]

- **R-EVENTS-01** [P0] When a producer submits an event (E07, E08, E09), EVENTS MUST compute `event_id` as the lower-case hex SHA-256 of the UTF-8 JSON array `[family, symbol or null, subject_id, state_to, session_date]` ([DB12] dedupe key), with compact separators.
- **R-EVENTS-02** [P0] EVENTS MUST insert with insert-or-ignore on the unique `event_id` and MUST NOT raise an error for a duplicate.
- **R-EVENTS-03** [P0] EVENTS MUST return `(inserted, ignored)` counts to the caller on every call. OPS records the counts in `RunRecord`.
- **R-EVENTS-04** [P0] If an event is invalid (section 4, F-EVENTS-02), then EVENTS MUST reject it with an exception and MUST NOT write or drop it silently.
- **R-EVENTS-05** [P0] EVENTS MUST write through a connection supplied by the caller, so LINEEVAL and RULES commit state and event in one transaction.
- **R-EVENTS-06** [P0] EVENTS MUST insert every event with `digest_id` NULL. Only `mark_sent` MAY set it.
- **R-EVENTS-07** [P0] `mark_sent(event_ids, digest_id)` MUST update only rows with `digest_id IS NULL`, and DIGEST MUST call it only after a 2xx Telegram reply ([DB13]). EVENTS MUST NOT send a message.
- **R-EVENTS-08** [P0] After insert, EVENTS MUST reject any change to a row except `digest_id` from NULL to a value (F-EVENTS-05).
- **R-EVENTS-09** [P0] EVENTS MUST NOT store holdings, position size, cash, broker or order data. `context` keys outside the allowed set MUST be rejected. The allowed `SYSTEM` `context` keys are `check`, `symbols`, `count`, `since`, `step`, `failure_ids` and `run_id`; no other key is accepted (RULINGS RL-10).
- **R-EVENTS-10** [P0] EVENTS MUST serve unsent events with the query contract in section 3 and MUST NOT delete an unsent event.
- **R-EVENTS-11** [P1] EVENTS MUST store all timestamps as `timestamptz` in UTC (INV-05).
- **R-EVENTS-12** [P1] If `retention_days` is set, then `purge_sent` MUST delete only rows with `digest_id` set and `created_at` older than the limit, and the limit MUST cover at least the current and previous `session_date`.
- **R-EVENTS-13** [P1] EVENTS MUST expose `oldest_unsent_age()` for OPS (F-EVENTS-04).
- **R-EVENTS-14** [P1] EVENTS MUST create `events` and its indexes idempotently at start-up.
- **R-EVENTS-15** [P0] EVENTS MUST store at most one event per `(family, symbol, subject_id, state_to, session_date)`. For a line this means at most one event per line, state and session. A repeated transition to the same state within one session is an ignored duplicate (F-EVENTS-03): the producer updates its own state silently and the `ignored` counter increments. This is intended: it stops repeat messages.

## 2. Input contract [P0]

Producers call `insert_events(conn, events)`. Producer-side meaning of each field: [line-evaluator.md](line-evaluator.md), [rule-evaluator.md](rule-evaluator.md), [operations.md](operations.md).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `family` | str | `CHART_LINE`, `SYMBOL_RULE`, `SYSTEM` | producer | `CHART_LINE` |
| `symbol` | str or null | Yahoo ticker; null for `SYSTEM` | producer | `SAP.DE` |
| `subject_id` | str | line id, rule id or system check id | producer | sample missing |
| `state_from`, `state_to` | str or null, str | state vocabulary of the producer | producer | `CLEAR_ABOVE`, `TOUCHED` |
| `observed_at` | timestamptz | UTC | producer | sample missing |
| `price`, `level` | numeric or null | linear price; `level` null if none | producer | sample missing |
| `context` | JSON object | allowed keys in section 8 | producer | sample missing |
| `text` | str | UTF-8, one line, no Markdown control characters unescaped | producer | sample missing |
| `source_ref` | str | pointer to the producing record, `lines:<line_id>`, `rules:<rule_id>`, `ops:<check_id>` | producer | `lines:` + id |
| `run_id` | uuid | `RunRecord.run_id` | OPS | sample missing |
| `session_date` | date | exchange-local session date; not stored; used only for `event_id`. `SYSTEM`: UTC date of `observed_at` | producer | `2026-12-09` |

## 3. Output contract [P0]

`Event` is owned here, exactly as [DB12]. Table `events` in Postgres `priv_ipos_alerts` ([DB6]). Key: unique `event_id`. Idempotent: yes. Max age: `retention_days` for sent rows; unsent rows are never purged.

| Column | Type | Null | Constraint |
|---|---|---|---|
| `event_id` | text | no | `UNIQUE`; `CHECK (event_id ~ '^[0-9a-f]{64}$')` |
| `family` | text | no | `CHECK (family IN ('CHART_LINE','SYMBOL_RULE','SYSTEM'))` |
| `symbol` | text | yes | `CHECK ((family = 'SYSTEM') = (symbol IS NULL))` |
| `subject_id` | text | no | non-empty |
| `state_from` | text | yes | - |
| `state_to` | text | no | non-empty |
| `observed_at` | timestamptz | no | UTC |
| `price` | numeric | yes | - |
| `level` | numeric | yes | null if the event has no level |
| `context` | jsonb | no | default `'{}'`; key set per family (section 8) |
| `text` | text | no | `CHECK (text !~ E'[\\r\\n]')` |
| `source_ref` | text | no | non-empty |
| `run_id` | uuid | no | no foreign key (OPS owns `runs`) |
| `digest_id` | text | yes | NULL until sent; no foreign key (DIGEST owns `digests`) |
| `created_at` | timestamptz | no | default `now()` |

Indexes: partial `(observed_at, event_id) WHERE digest_id IS NULL`; `(symbol, observed_at)`. A `BEFORE UPDATE` trigger rejects any change except `digest_id` NULL to value (R-EVENTS-08).

`digest_id` lifecycle:

| State | `digest_id` | Entered by | Left by |
|---|---|---|---|
| unsent | NULL | `insert_events` | `mark_sent` after DIGEST confirms 2xx |
| sent | value set by DIGEST | `mark_sent` | `purge_sent` only |

Query contract for DIGEST (E10): returns every row with `digest_id IS NULL`, columns `event_id, family, symbol, subject_id, state_from, state_to, observed_at, price, level, context, text, source_ref, run_id, created_at`, ordered by `observed_at, event_id`. Grouping by family then symbol is DIGEST's job ([DB13]). An empty result means no message.

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-EVENTS-01 | Postgres unreachable on insert, read or `mark_sent` | driver error | raise; caller rolls back; events stay unsent | run fails loud; for `SYSTEM` inserts: stdout log and missing heartbeat (E09) |
| F-EVENTS-02 | Invalid event: bad `family`, `symbol` rule, empty field, line break in `text`, unknown `context` key | validation before insert | raise; write nothing | run fails loud |
| F-EVENTS-03 | Duplicate `event_id` | insert-or-ignore affects 0 rows | ignore; count in `ignored` | counter in `RunRecord` (E07, E08) |
| F-EVENTS-04 | Unsent events older than `unsent_alarm_age`, checked only while `TELEGRAM_BOT_TOKEN` is set (RULINGS RL-14; RUN-04 #8) | `oldest_unsent_age()` | report to OPS | SYSTEM event from OPS |
| F-EVENTS-05 | Update of an immutable column or reset of `digest_id` | trigger | raise; row unchanged | run fails loud |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `validate` | event fields | accepted event | F-EVENTS-02 |
| 2 | `make_event_id` | dedupe key fields | `event_id` | none |
| 3 | `insert_events` | rows, caller connection | `(inserted, ignored)` | F-EVENTS-01, F-EVENTS-03 |
| 4 | `list_unsent` | none | unsent rows (E10) | F-EVENTS-01 |
| 5 | `mark_sent` | `event_ids`, `digest_id` | updated row count | F-EVENTS-01, F-EVENTS-05 |
| 6 | `purge_sent` | `retention_days` | deleted row count | F-EVENTS-01 |
| 7 | `oldest_unsent_age` | none | duration or none | F-EVENTS-04 |

## 6. Interfaces [P1]

Edges owned: E07, E08, E09 (write side), E10, E18 (`mark_sent`, called by DIGEST), E19 (`oldest_unsent_age()`, read by OPS). Definitions: [INTERACTIONS.md](INTERACTIONS.md). `mark_sent` is called by [digest-sender.md](digest-sender.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real event row exists yet: fixtures are `sample missing`.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-EVENTS-01 | R-EVENTS-01, 02, 03, 15 | sample missing (one `CHART_LINE` event) | insert the same dedupe key twice | 1 row; counts `(1,0)` then `(0,1)` | same key with another `session_date` inserts a second row |
| T-EVENTS-02 | R-EVENTS-01 | sample missing (two events differing only in `state_to`) | insert both | 2 rows, different `event_id` | identical fields give identical `event_id` |
| T-EVENTS-03 | R-EVENTS-04, 09 | sample missing (`SYSTEM` event with a symbol; event with context key `position_size`) | insert | both raise; 0 rows | valid `SYSTEM` event with null symbol inserts |
| T-EVENTS-04 | R-EVENTS-07 | sample missing (3 unsent rows) | `mark_sent` twice | first call updates 3 rows, second 0; `digest_id` unchanged | rows not in `event_ids` stay NULL |
| T-EVENTS-05 | R-EVENTS-08 | sample missing (1 sent row, 1 unsent row) | `UPDATE` `price`; `UPDATE` `digest_id` to NULL | both rejected | `UPDATE` `digest_id` from NULL to a value succeeds |
| T-EVENTS-06 | R-EVENTS-10 | sample missing (2 sent, 2 unsent) | list unsent | exactly the 2 unsent rows, ordered by `observed_at, event_id` | none |
| T-EVENTS-07 | R-EVENTS-12 | sample missing (old sent row, old unsent row) | `purge_sent` | sent row deleted; unsent row kept | `retention_days` unset deletes nothing |
| T-EVENTS-08 | R-EVENTS-05 | sample missing | insert, then roll back the caller transaction | 0 rows | commit keeps the row |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `retention_days` | unset (keep all) | days | EVENTS |
| `unsent_alarm_age` | 3 hours (RULINGS RL-14; RUN-04 #8) | duration | EVENTS |
| `context` keys, `CHART_LINE` and `SYMBOL_RULE` | `close`, `MA200`, `RSI14`, `ATR14` ([DB12]) | price, indicator values | EVENTS |
| `context` keys, `SYSTEM` | `check`, `symbols`, `count`, `since`, `step`, `failure_ids`, `run_id` (RULINGS RL-10) | - | [operations.md](operations.md) |

## 9. Platform notes [P2]

Postgres 16.15 on `postgres:5432`, network `shared-db-net`, role `priv_ipos_alerts_app`, created by hand with psql following the house pattern ([C3 §2]). The role connection limit follows the existing range of 20 to 40 ([C3 §2]); value for this role: to verify. The shared cluster has no scheduled backup ([C3 §2]); OPS adds `pg_dump` of `priv_ipos_alerts` ([DB14]).

## 10. Open items [P3]

- VERIFY: `INSERT ... ON CONFLICT (event_id) DO NOTHING` reports 0 affected rows for an ignored duplicate on PostgreSQL 16.15 with the chosen driver ([C3 §2] gives the version only).
- VERIFY: the `BEFORE UPDATE` trigger works for the app role, which owns the database under the house provisioning pattern ([C3 §2]).
- OPEN: schema migration tool for all seven tables (idempotent `CREATE TABLE IF NOT EXISTS` is the only mechanism specified). Owner: OPS.
- RULED (RULINGS RL-14; RUN-04 #11): `SYSTEM` `session_date` is the UTC date of `observed_at`; a second `STALE` after a `FRESH` in one UTC day is an ignored duplicate.
- OPEN: whether `digest_id` gets a foreign key to `digests` and when the `digests` row is written (same transaction as `mark_sent`). Owner: DIGEST.
- OPEN: partial delivery when a digest is split into several messages; which `event_ids` are marked. Owner: DIGEST.

## Traceability

[DB6], [DB12], [DB13], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). Dedupe key origin: [C1](../../research/2026-12-07-chart-level-alerting/findings/C1_spec_and_process_doc_practice.md) and [INTERACTIONS.md](INTERACTIONS.md).

## Failure guard

[P0] EVENTS MUST NOT lose or silently skip an event. A duplicate MUST be counted, an invalid event MUST raise, and an unsent event MUST stay queryable until DIGEST confirms delivery.
