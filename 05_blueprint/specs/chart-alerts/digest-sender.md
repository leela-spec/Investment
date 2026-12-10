---
type: Specification
id: IPOS-SPEC-ALERT-DIGEST-001
title: "DIGEST: grouped Telegram message"
description: "Reads unsent events from Postgres, renders one grouped plain-text message per run, sends it through send_telegram_message and marks events sent only after a 2xx reply."
tags: [ipos, spec, chart-alerts, digest]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-EVENTS-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-OPS-001]
---

# DIGEST: grouped Telegram message

**Bottom line:** DIGEST reads events with `digest_id IS NULL`, renders one message grouped by family and symbol, sends it to the owner's private chat and marks the events sent only after Telegram accepts it. It sends nothing when no event is pending, carries no holdings, size, cash or broker data, and places no order.

## 1. Requirements [P0]

- **R-DIGEST-01** [P0] When OPS triggers DIGEST (E12), DIGEST MUST read all events with `digest_id IS NULL` (E10). If none exist, then DIGEST MUST send nothing and return `SUPPRESSED`.
- **R-DIGEST-02** [P0] DIGEST MUST render the message with the template in section 3: SYSTEM first, then CHART_LINE, then SYMBOL_RULE; one heading per symbol; a section with zero events omitted; the footer `Information only. IPOS places no orders.` as the last line of every message.
- **R-DIGEST-03** [P0] If the rendered text exceeds `max_chars` (3,900), then DIGEST MUST split it into parts at symbol-group boundaries so that every part is at most `max_chars` including header and footer. DIGEST MUST NOT split a text of exactly `max_chars` or less.
- **R-DIGEST-04** [P0] DIGEST MUST send through `send_telegram_message(text, bot_token, chat_id, thread_id)` in `ipos/export/telegram.py` and MUST NOT use another transport. DIGEST MUST NOT use Hermes ([C3 §3.2]). Reuse by import keeps the sender's `ipos` imports; the image carries the packages they need (RULINGS RL-14; RUN-04 #14).
- **R-DIGEST-05** [P0] DIGEST MUST call `mark_sent(event_ids, digest_id)` for a part's events, and insert the `Digest` row, in one transaction only after `send_telegram_message` returns without exception (2xx and `ok` true, `telegram.py:251-262`). On any exception the events MUST keep `digest_id` NULL. Marking is per part.
- **R-DIGEST-06** [P0] DIGEST MUST send parts in order and MUST stop at the first failed part. Later parts keep `digest_id` NULL.
- **R-DIGEST-07** [P0] When an attempt fails with `TelegramDispatchError`, DIGEST MUST retry that part up to `send_attempts` times with `retry_wait_s` between attempts, then give up until the next trigger. DIGEST MUST NOT retry `TelegramConfigError`.
- **R-DIGEST-08** [P0] If a send fails, then DIGEST MUST report failure id and attempt count to OPS in process, and MUST NOT mark any event of the failed part.
- **R-DIGEST-09** [P0] DIGEST MUST NOT put holdings values, position sizes, cash, broker data, `in_holdings` or any order field into a message. DIGEST MUST render only the event fields named in section 2.
- **R-DIGEST-10** [P0] DIGEST MUST read `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and optional `TELEGRAM_THREAD_ID` from the environment, and MUST NOT write their values to a log, a `Digest` row, a `RunRecord` or an exception text. DIGEST MUST replace the token value with `***` in any text it stores or logs.
- **R-DIGEST-11** [P0] DIGEST MUST replace the characters `_`, `*`, `` ` `` and `[` with a space in every inserted `text` before rendering, because `send_telegram_message` always sends `parse_mode` `Markdown` (`telegram.py:237`). Stored event `text` stays unchanged.
- **R-DIGEST-12** [P1] DIGEST MUST support a dry run that renders the message to stdout, sends nothing and marks nothing. The first send in a new environment MUST be a dry run the owner inspects (same rule as [telegram-digest.md:27](../telegram-digest.md)). DEFAULT (owner review pending, ASSUMPTIONS DF14): while `TELEGRAM_BOT_TOKEN` is empty, DIGEST MUST run in dry-run mode: it MUST write the message to `data/exports/alert-digests/<UTC time>.md` marked `DRY_RUN` only when events arrived since the newest dry-run file, MUST keep the newest 48 files and delete older ones (RULINGS RL-12), MUST send nothing and MUST mark nothing, and an empty token raises no F-DIGEST-02; sending starts when the token exists.
- **R-DIGEST-13** [P1] DIGEST MUST send at most one digest per trigger (E11); the parts of a split digest belong to that digest.

## 2. Input contract [P0]

`Event` is owned by [event-store.md](event-store.md) (fields, types and units: sections 2 and 3). DIGEST reads only these `Event` fields: `event_id`, `family`, `symbol`, `text`, `observed_at`, `digest_id` (filter `IS NULL`).

The `text` field rule (UTF-8, one line, no Markdown control characters unescaped) is defined in [event-store.md](event-store.md) section 2. DIGEST expects `text` without the symbol, because DIGEST prints the symbol as the group heading.

Environment keys (names only): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional). Source: `telegram.py:224-226`.

## 3. Output contract [P0]

`Digest` is owned here. Table `digests`, Postgres `priv_ipos_alerts`. Key: `digest_id`. One row per message part actually accepted by Telegram. Idempotent: no; the send-then-mark order (R-DIGEST-05) prevents a repeat except F-DIGEST-04. Max age: n/a.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `digest_id` | text | uuid as text (matches `Event.digest_id`) | generated at send, stored after 2xx | sample missing |
| `run_id` | uuid | `RunRecord.run_id` | current run | sample missing |
| `part_no`, `part_count` | integer | - | split position | `1`, `1` |
| `event_count` | integer | events | events in this part | sample missing |
| `char_count` | integer | characters | length of the sent text | sample missing |
| `sent_at` | timestamptz | UTC | time of the 2xx reply | sample missing |

Message template (literal; `{...}` filled, `Berlin` = `Europe/Berlin` local time; the part line only when `part_count` > 1):

```
IPOS alerts {YYYY-MM-DD HH:MM} Berlin | {N} events
part {i}/{k}

SYSTEM ({n1})
- {text} ({HH:MM})

CHART LINES ({n2})
{SYMBOL}
- {text} ({HH:MM})

SYMBOL RULES ({n3})
{SYMBOL}
- {text} ({HH:MM})

Information only. IPOS places no orders.
```

| Layout rule | Value |
|---|---|
| `{N}` | total events in the digest across all parts |
| Order | families as above; symbols A to Z; lines by `observed_at` ascending |
| Line time | `{HH:MM}` Berlin; `{MM-DD HH:MM}` when `observed_at` is not today (delayed events) |
| Characters | UTF-8 ([event-store.md](event-store.md) section 2); no emoji; `_ * ` [` replaced per R-DIGEST-11 |

What the owner sees:

| Situation | Owner sees |
|---|---|
| No new event | No message. This is correct. |
| Telegram fails for one hour, then recovers | Next message holds the delayed events with their original times plus a SYSTEM line "digest delivery failed" (written by OPS from F-DIGEST-01). |
| Telegram fails across 18:00 | No heartbeat message at 18:00; after recovery the heartbeat and the SYSTEM lines arrive. |
| Token or chat id wrong or missing | Nothing arrives and no heartbeat. The container stdout shows `DIGEST_CONFIG` (F-DIGEST-02). |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-DIGEST-01 | Telegram non-2xx, timeout or network error | `TelegramDispatchError` after `send_attempts` | keep `digest_id` NULL; report to OPS; next trigger retries | SYSTEM event from OPS; next message; missing heartbeat if it persists |
| F-DIGEST-02 | Token or chat id missing | `TelegramConfigError` | no send, no retry; report to OPS | stdout `DIGEST_CONFIG`; no heartbeat |
| F-DIGEST-03 | Telegram rejects the text (HTTP 400, unparsable) | `TelegramDispatchError` text starts `Telegram API error HTTP 400` | treat as F-DIGEST-01; log the part length and the rejected family, never the token | no message and no heartbeat; stdout `DIGEST_REJECTED` |
| F-DIGEST-04 | Telegram accepted but the mark transaction failed | DB error after 2xx | log `DIGEST_MARK_FAILED`; events stay unsent; the next trigger resends (at-least-once) | possible duplicate message; SYSTEM event from OPS |
| F-DIGEST-05 | Part 1 sent, a later part failed | failure after a marked part | part 1 stays marked; later events stay NULL | next message carries the rest |
| F-DIGEST-06 | One line longer than a part can hold | length check | cut the line to fit and end it with `...`; log `DIGEST_TRUNCATED` with `event_id` | visible in the message |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `load_unsent` | `events` with `digest_id IS NULL` | event list | none; empty list returns `SUPPRESSED` |
| 2 | `group` | event list | families, symbols, lines | none |
| 3 | `sanitize` | `text` | text without `_ * ` [` | none |
| 4 | `render_parts` | groups, template, `max_chars` | text parts | F-DIGEST-06 |
| 5 | `send_part` | part, env keys | reply or exception | F-DIGEST-01, 02, 03 |
| 6 | `mark_part` | part events, `Digest` row | one transaction | F-DIGEST-04 |
| 7 | `report_to_ops` | counts, failure ids | in-process result | none |

## 6. Interfaces [P1]

Edges owned: E10, E11, E18 (`mark_sent` after 2xx). Definitions: [INTERACTIONS.md](INTERACTIONS.md). Trigger E12 from [operations.md](operations.md). Event fields: [event-store.md](event-store.md). `RunRecord` consumers read the outcome ([operations.md](operations.md)).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real event rows exist yet, so fixtures are `sample missing`. The fake Telegram server uses the `api_url` argument of `send_telegram_message` (`telegram.py:220`).

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-DIGEST-01 | R-DIGEST-01 | sample missing (zero unsent events) | trigger | no HTTP call; result `SUPPRESSED` | one unsent event triggers one call |
| T-DIGEST-02 | R-DIGEST-02 | sample missing (1 SYSTEM, 1 CHART_LINE, 1 SYMBOL_RULE event) | render | text equals the template: `3 events`, sections in order SYSTEM, CHART LINES, SYMBOL RULES, exact footer | no SYSTEM event: section absent, `2 events` |
| T-DIGEST-03 | R-DIGEST-03 | sample missing (events whose text totals 3,901 characters) | render | 2 parts, each at most 3,900 characters with header and footer, each event in exactly one part | text of exactly 3,900 characters yields 1 part |
| T-DIGEST-04 | R-DIGEST-05 | sample missing; fake server returns 500, then 200 | trigger twice, then a third time | after 500: 0 events marked, 0 `Digest` rows; after 200: all marked, 1 row; third trigger sends nothing | 200 on the first call marks at once |
| T-DIGEST-05 | R-DIGEST-06 | sample missing; 2 parts; fake server fails part 2 | trigger | part 1 events marked, part 2 events NULL, F-DIGEST-05 | both parts 200 mark all |
| T-DIGEST-06 | R-DIGEST-11 | sample missing (text containing `_`, `*`, `[`) | render | rendered text contains none of the four characters | text without them is unchanged |
| T-DIGEST-07 | R-DIGEST-09 | sample missing (events for a symbol with `in_holdings` true) | render | message contains no `in_holdings`, no amount and no word outside template and event `text` | n/a |
| T-DIGEST-08 | R-DIGEST-10 | fake server drops the connection; token placeholder in env | trigger | stdout and `RunRecord.error_summary` contain no token substring | n/a |
| T-DIGEST-09 | R-DIGEST-01, 05 | real send (critical path O3) | owner reads the message; trigger again | one message on the phone; second trigger sends nothing | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `max_chars` | 3900: house bound (`ipos/export/telegram.py` `extract_digest_from_report`, `max_chars=3900`; [telegram-digest.md:31](../telegram-digest.md)) | characters | DIGEST |
| Telegram `sendMessage` hard limit | 4096 characters after entities parsing (Bot API `sendMessage`, `text`); `max_chars` stays below it | characters | Telegram |
| `timeout_s` | 10 (default of `send_telegram_message`, `telegram.py:221`) | seconds | DIGEST |
| `send_attempts`, `retry_wait_s` | 3 attempts and 30 seconds (RULINGS RL-14; RUN-04 #9); total retry time MUST stay below the 60-minute slot | count, seconds | DIGEST |
| `display_timezone` | `Europe/Berlin` ([DB14] heartbeat zone) | IANA name | DIGEST |
| Footer | `Information only. IPOS places no orders.` ([DB13]) | text | DIGEST |

## 9. Platform notes [P2]

Runs inside `ipos-watch`; the same code runs on WSL2 and Kubuntu. The container needs outbound HTTPS to `api.telegram.org` (`telegram.py:30`) and the time zone database for `Europe/Berlin`. `ipos/export/telegram.py` imports `ipos.config.load` and `ipos.export.snapshot` (`telegram.py:25-26`), so the image carries the `ipos` package. Telegram keeps sent content and a sent message cannot be recalled ([telegram-digest.md:54](../telegram-digest.md)); the privacy rule is therefore enforced before sending.

## 10. Open items [P3]

- VERIFIED: the Telegram `sendMessage` limit is 4,096 characters after entities parsing (Bot API `sendMessage`, parameter `text`: "1-4096 characters after entities parsing"; empty text is rejected). The page documents the unit only as "characters"; UTF-16 counting is undocumented. The 3,900 split stays.
- VERIFY: legacy `Markdown` parse mode rejects unmatched `_`, `*`, `` ` ``, `[` with HTTP 400 (basis: [telegram-digest.md:55](../telegram-digest.md)).
- VERIFY: Telegram HTTP 429 reply, `retry_after` field, and per-chat message rate.
- VERIFY: a `requests` exception text can contain the request URL with the bot token (reason for R-DIGEST-10).
- VERIFY: the container image carries the time zone database for `Europe/Berlin`.
- OPEN: SYSTEM section is placed first so a failure is never in a later part; [DB13] lists CHART_LINE, SYMBOL_RULE, SYSTEM. Confirm order. Owner: owner.
- OPEN: DIGEST prints the symbol as heading, so every producer's `text` MUST omit the symbol; LINEEVAL text unchecked. Owner: LINEEVAL.
- OPEN: `send_telegram_message` hard-codes `parse_mode` `Markdown` (`telegram.py:237`); R-DIGEST-11 works around it. Alternative: add a `parse_mode` parameter (code change). Owner: owner.
- OPEN: flood guard: maximum parts per trigger when many events are pending. Owner: owner.
- OPEN: a persistently rejected part (F-DIGEST-03) blocks every later digest; quarantine rule not defined. Owner: DIGEST.
- OPEN: use a new bot for IPOS; the community bot is a different tenant ([C3 §3.2]). Token and chat id come from the owner setup in [operations.md](operations.md).

## Traceability

[DB13], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). Sender: [telegram.py](../../../ipos/export/telegram.py). House style and privacy rule: [telegram-digest.md](../telegram-digest.md), [COMPONENT_LEDGER.md](../COMPONENT_LEDGER.md) row TELEGRAM.

## Failure guard

[P0] DIGEST MUST NOT mark an event sent before Telegram accepts the message, and MUST NOT send holdings, sizes, cash or broker data. A lost message is worse than a repeated one.
