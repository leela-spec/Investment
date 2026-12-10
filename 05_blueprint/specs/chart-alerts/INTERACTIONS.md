---
type: Specification
id: IPOS-SPEC-ALERT-INTERACTIONS-001
title: "Chart alerts: data objects and interaction map"
description: "Owners of every data object and every edge between modules, stores and external services, with payload, transport, frequency and failure mode."
tags: [ipos, spec, chart-alerts, interactions]
status: draft
version: "0.1.0"
as_of: 2026-12-09
---

# Data objects and interaction map

**Bottom line:** Eight modules and stores exchange eight data objects over 21 edges. Each object has exactly one owner, and every edge names how it fails.

## 1. Data objects and owners [P0]

| Object | Owner (defines fields) | Stored in | Consumers |
|---|---|---|---|
| `UniverseEntry` | PRICE | `configs/alert_universe.yaml` (Git) | PRICE, LINES, RULES |
| `Bar` | PRICE | Postgres `priv_ipos_alerts`, table `bars` | LINEEVAL, RULES, OPS |
| `Line` | LINES | Read from TickView SQLite `drawings`; snapshot in Postgres `lines` | LINEEVAL |
| `LineState` | LINEEVAL | Postgres `line_state` | LINEEVAL |
| `RuleState` | RULES | Postgres `rule_state` | RULES |
| `Event` | EVENTS | Postgres `events` | DIGEST, OPS |
| `Digest` | DIGEST | Postgres `digests` | OPS |
| `RunRecord` | OPS | Postgres `runs` | OPS, DIGEST |

## 2. Map [P0]

```mermaid
flowchart LR
  OWN([Owner]) -->|E13 draw lines| TV[TickView UI]
  TV -->|E14 drawings| TVDB[(TickView SQLite)]
  CFG[(alert_universe.yaml)] -->|E15 universe| PRICE[PRICE]
  YF{{Yahoo Finance}} -->|E01 OHLCV| PRICE
  PRICE -->|E02 Bar| PG[(Postgres priv_ipos_alerts)]
  TVDB -->|E03 drawings read-only| LINES[LINES]
  LINES -->|E04 Line| LINEEVAL[LINEEVAL]
  PG -->|E05 Bar| LINEEVAL
  PG -->|E06 Bar daily| RULES[RULES]
  LINEEVAL -->|E07 Event CHART_LINE| EVENTS[EVENTS]
  RULES -->|E08 Event SYMBOL_RULE| EVENTS
  OPS[OPS] -->|E09 Event SYSTEM| EVENTS
  EVENTS -->|E10 unsent Event| DIGEST[DIGEST]
  DIGEST -->|E11 sendMessage| TG{{Telegram Bot API}}
  TG -->|E16 message| OWN
  OPS -->|E12 run trigger| PRICE
  OPS -->|E12 run trigger| LINES
  OPS -->|E12 run trigger| LINEEVAL
  OPS -->|E12 run trigger| RULES
  OPS -->|E12 run trigger| DIGEST
  PRICE -->|E17 step result| OPS
  LINES -->|E17 step result| OPS
  LINEEVAL -->|E17 step result| OPS
  RULES -->|E17 step result| OPS
  DIGEST -->|E17 step result| OPS
  DIGEST -->|E18 mark_sent digest_id| EVENTS
  EVENTS -->|E19 oldest unsent age| OPS
  PG -->|E20 bar and line freshness| OPS
  LINES -->|E21 HTTP probe| TV
```

## 3. Edges [P0]

| Edge | From | To | Payload | Transport | Frequency | Failure mode |
|---|---|---|---|---|---|---|
| E01 | Yahoo Finance | PRICE | OHLCV per symbol, intervals `1d` and `1h` | HTTPS via `yfinance` batched download | Hourly in session | 429, empty or partial frame: F-PRICE-01..03 |
| E02 | PRICE | Postgres | `Bar` rows | SQL upsert | Hourly | DB down: F-PRICE-04, run fails loud |
| E03 | TickView SQLite | LINES | `drawings` rows | Read-only file mount, SQLite read | Hourly | File locked, schema changed: F-LINES-01..02 |
| E04 | LINES | LINEEVAL | `Line` list | In-process call | Hourly | A line active last run is absent now (one line or all lines of a symbol): F-LINES-03 |
| E05 | Postgres | LINEEVAL | `Bar` 1h since last run plus `Bar` 1d, 300+ sessions (ATR14) | SQL read | Hourly | Bars older than max age: F-LINEEVAL-01 |
| E06 | Postgres | RULES | `Bar` daily, 300+ sessions | SQL read | Once per session close per exchange | Warm-up too short: F-RULES-01 |
| E07 | LINEEVAL | EVENTS | `Event` family `CHART_LINE` | SQL insert with dedupe key | Per run | Duplicate key: ignored and counted |
| E08 | RULES | EVENTS | `Event` family `SYMBOL_RULE` | SQL insert with dedupe key | Per session close | Duplicate key: ignored and counted |
| E09 | OPS | EVENTS | `Event` family `SYSTEM` | SQL insert | On fault | Insert fails: logged to container stdout; heartbeat absent |
| E10 | EVENTS | DIGEST | `Event` rows with `digest_id IS NULL` | SQL read | Hourly | None pending: no message sent |
| E11 | DIGEST | Telegram Bot API | `sendMessage` text | HTTPS POST | Hourly, max 1 message (split if over 3,900 characters) | Non-2xx or timeout: F-DIGEST-01, events stay unsent |
| E12 | OPS | PRICE, LINES, LINEEVAL, RULES, DIGEST | Run trigger with run id | In-process scheduler | Hourly; daily heartbeat | Missed run: F-OPS-02 |
| E13 | Owner | TickView UI | Drawn lines | Browser, `127.0.0.1:8095` | Weekly | UI down: F-LINES-04 |
| E14 | TickView UI | TickView SQLite | `drawings` rows | TickView internal | On save | Outside IPOS control |
| E15 | Git config | PRICE | `UniverseEntry` list | File read | Each run | Invalid YAML: F-PRICE-05, run fails loud |
| E16 | Telegram | Owner | Digest message | Telegram app | Hourly when events exist | Outside IPOS control |
| E17 | PRICE, LINES, LINEEVAL, RULES, DIGEST | OPS | Step result: step name, status (`OK`, `DEGRADED`, `FAILED`), counts, failure IDs | In-process return value | Per run step | Missing result or exception: OPS records the step `FAILED` (F-OPS-09) |
| E18 | DIGEST | EVENTS | `mark_sent`: SQL update of `digest_id` | SQL update | Per send, after 2xx | Update fails after 2xx: F-DIGEST-04, events stay unsent |
| E19 | EVENTS | OPS | Oldest unsent event age | SQL read | Hourly | Age over `unsent_alarm_age`: F-EVENTS-04; Postgres unreachable: F-EVENTS-01 |
| E20 | Postgres | OPS | Newest bar and line freshness | SQL read | Hourly | Postgres unreachable: F-OPS-06; bars older than max age: F-OPS-01 |
| E21 | LINES | `tickview` | HTTP probe of the UI port (host address `127.0.0.1:8095`; `tickview:8095` from inside `ipos-watch`) | HTTP GET | Hourly | No answer: F-LINES-04 |

## Failure guard

[P0] Every edge MUST have a named failure mode that ends in an owner-visible signal. An edge whose failure produces nothing is a defect in this map.
