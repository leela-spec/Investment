---
okf_version: "0.2"
type: Specification
id: MA-OPS-RESEARCH-TRACKING
title: "Research tracking over time: field, mapping, life-cycle and read-side specification"
description: "Specifies the smallest optional additions that let the operator follow each research item over time: module and series link, outcome category, dated life cycle, claim record, intake health history, and the matching read-side columns and dashboard lane P6."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, operator, specification, research, watch-register, life-cycle, ears]
---

# Research tracking over time: specification

## Bottom line

- **Ten optional fields on `WatchItem` plus three append-only files close inventory gaps 3, 4, 5, 6, 8 and 14.** The fields give a module and series link, an outcome category and a dated life cycle. The files are `data/research_status_log.jsonl`, `data/claims.jsonl` and `data/exports/email_fetch_status.jsonl`. Every field is optional; an old register file loads unchanged.
- **Code proposes, the owner confirms, and code never closes an item.** Owner questions Q3 and Q4 stay open. The defaults are: code proposes module, series and outcome; the owner confirms; the owner closes by hand with a date; code may flag an item as a candidate for EXPIRED after N weeks (N unset).
- **The register today overwrites an item whole on every re-ingest.** `upsert_item` replaces an existing item (`ipos/evidence/register.py:88-99`) and the adapters rebuild items with `status="OPEN"` (`ipos/evidence/ingest.py:292-305`; `ipos/evidence/email_adapter.py:247-290`). Without a guard, every new field and every close date would be lost on the next intake. Slice 1 adds that guard first.
- **The spec needs no edit in `ipos/evidence/email_adapter.py` or `scripts/fetch_research_emails.py` until Slice 4.** Classification runs at the register boundary. Slice 4 adds two one-line calls to those files after the other session commits them.
- **The read side extends `ipos/history/research.py` and dashboard lane P6.** It adds columns and three small frames. It replaces nothing.

Facts come from [01-time-tracking-inventory.md](01-time-tracking-inventory.md) ("inventory") and [02-user-stories.md](02-user-stories.md) ("stories", US-14 to US-24, Slice 2 table, owner questions Q3 and Q4). Overlap with Machine C uses its packet names in [docs/machine-c/](../../machine-c/spec.md) (read only; its owner questions are cited as MC-Q2 to MC-Q8 from `data/private/machine-c/docs/machine-c/spec.md` section 6).

## Scope and non-goals

| In scope | Out of scope |
|---|---|
| Optional fields, three append-only files, mapping config, life-cycle rules, read-side columns, P6 changes | Any code or data change in this run |
| Proposal of module, series and outcome at the register boundary | Automatic trading, order routing or tickets (owner rule 2026-12-09) |
| Owner commands to confirm a classification and to close an item | Comparing `target_threshold` with market data (no auto TRIGGERED) |
| Intake health history | Chart-alert export (US-28, US-29), forecast outcomes (US-32), `dim_series` validity (US-12) |

## 1. Field spec

Who sets: **code proposes** = code writes a value marked `PROPOSED`; **owner confirms** = only the owner makes it final; **code only** = written by code, never edited by hand. "Old items" = the 7 items already in `data/action_watch_register.json` and any register file written before Slice 1. Every default for old items is `null` (or an empty list) so old files load.

### 1a. New optional fields on `WatchItem` (`ipos/evidence/schemas.py:59-72`)

| # | Field | Type | Allowed values | Who sets | Default for old items | Story |
|---|---|---|---|---|---|---|
| F1 | `module_id` | string or null | One `module_id` from [configs/modules.yaml](../../../configs/modules.yaml) (8 values today) | code proposes / owner confirms | `null` | US-16, US-20, US-22 |
| F2 | `series_ids` | list of string | 0 to 5 `series_id` values from [configs/registry.yaml](../../../configs/registry.yaml); each series MUST belong to `module_id` | code proposes / owner confirms | `[]` | US-16, US-22 |
| F3 | `outcome` | string or null | `NO_IMPACT`, `WATCH`, `REVIEW`, `HIGH_PRIORITY_REVIEW` | code proposes (never the two extremes) / owner confirms | `null` | US-17 |
| F4 | `outcome_at` | ISO datetime or null | UTC with offset | code only (set when `outcome` is written or changed) | `null` | US-17 |
| F5 | `classification_state` | string or null | `PROPOSED`, `CONFIRMED`, `NONE` (no rule matched) | code sets `PROPOSED` or `NONE`; owner sets `CONFIRMED` | `null` | US-16, US-17 |
| F6 | `updated_at` | ISO datetime or null | UTC with offset | code only (every status or classification change) | `null` | US-21 |
| F7 | `resolved_at` | ISO datetime or null | Effective close date; `RESOLVED` or `EXPIRED` only | owner supplies the date; code writes it | `null` | US-21, US-22 |
| F8 | `resolution_note_code` | string or null | `CONFIRMED_BY_EVENTS`, `INVALIDATED`, `SUPERSEDED`, `NO_LONGER_RELEVANT`, `STALE` (list is an open item O6) | owner (code writes `STALE` only when the owner accepts a proposed expiry) | `null` | US-21 |
| F9 | `triggered_at` | ISO datetime or null | UTC with offset | owner supplies; code writes (no automatic trigger) | `null` | US-21 |
| F10 | `last_log_at` | ISO datetime or null | `recorded_at` of the latest status-log row for the item | code only | `null` | US-21 (consistency check, section 4) |

`outcome` on a `WatchItem` is the single owner of the value when the item exists. `NO_IMPACT` research often has no `WatchItem` (the fixture rule "no drop is passed to `ActionWatchRegister`" in `ipos/fixture_acceptance.py` records `NO_IMPACT` as a receipt only); that case is stored on the claim row (1c).

Validation: the pydantic model MUST check shape only (allowed outcome values, allowed state values, 0 to 5 series ids, non-empty strings). A separate function in `ipos/evidence/classify.py` checks ids against `configs/modules.yaml` and `configs/registry.yaml`. A value that fails that check becomes `null`, the item still registers, and the intake result records one error line. The intake rejects the value, never the research item.

Compatibility: `schemas.py` sets no `model_config` (`grep -n "model_config\|ConfigDict" ipos/evidence/schemas.py` returns 0 lines), so pydantic ignores unknown keys. An old reader therefore loads a new file and silently drops the new fields on its next save. Only the new code version MAY write the register after Slice 1. `RegisterDocument.schema_version` becomes `"1.1"` when any item carries a new field; the loader accepts `"1.0"` and `"1.1"`.

### 1b. Status log: `data/research_status_log.jsonl` (append-only, one JSON object per line)

| # | Field | Type | Allowed values | Who sets | Default for old items | Story |
|---|---|---|---|---|---|---|
| L1 | `item_id` | string | An `item_id` in the register | code only | no rows for old items | US-21 |
| L2 | `at` | ISO datetime | Effective time of the change; MUST NOT lie in the future | code (creation) / owner supplies (close, trigger) | no rows | US-21, US-23 |
| L3 | `from_status` | string or null | `null` (creation row) or a state of section 3 | code only | no rows | US-21 |
| L4 | `to_status` | string | `OPEN`, `TRIGGERED`, `RESOLVED`, `EXPIRED`, `QUARANTINED` | code only | no rows | US-21 |
| L5 | `by` | string | `owner`, `code` | code only | no rows | US-21 |
| L6 | `recorded_at` | ISO datetime | Time the row was written | code only | no rows | US-23, US-24 |

`recorded_at` is the sixth field because the owner may back-date a close. The replay (US-23, US-24) MUST use `recorded_at` to answer "what did I know then" and `at` to answer "when did it happen". Rows are ordered by file position. Legacy items get no seed rows; the read side treats them as OPEN since `created_week` only while the register says OPEN (this is today's behaviour of `research_weekly`, `ipos/history/research.py:233-255`). Classification changes write no log row; F4 and F6 carry their date.

### 1c. Claim store: `data/claims.jsonl` (append-only, unique `claim_id`)

Decision: keep **no quote text and no free text** in the store. `ExtractedClaim.quote_exact`, `assertion`, `invalidation_condition`, `theme`, `speaker` and `instrument_or_topic` (`schemas.py:40-56`) can name a holding, a person or a position. They stay where they already live: the drop card under `data/inbox/research/` (git-ignored). The store holds ids, dates and codes, so a replay shows which claim came from which source on which date without copying text.

| # | Field | Type | Allowed values | Who sets | Default for old items | Story |
|---|---|---|---|---|---|---|
| C1 | `claim_id` | string | Unique in the file | code only | no rows | US-18 |
| C2 | `source_id` | string | Document `source_id` or e-mail `event_id` | code only | no rows | US-18 |
| C3 | `source_kind` | string | `document`, `email` | code only | no rows | US-18 |
| C4 | `source_received_at` | ISO datetime or null | Sender's date (e-mail `received_at`) or card `created_at` | code only | no rows | US-14, US-18 |
| C5 | `registered_at` | ISO datetime | Time the claim row was written | code only | no rows | US-18 |
| C6 | `item_id` | string or null | Register item id; `null` when no item was created | code only | no rows | US-15, US-18 |
| C7 | `status` | string | `ACTIVE`, `QUARANTINED` (existing values of `ExtractedClaim.status`; `is_malicious` maps to `QUARANTINED`) | code only | no rows | US-18 |
| C8 | `module_id` | string or null | As F1 | as F1 | no rows | US-16 |
| C9 | `series_ids` | list of string | As F2 | as F2 | no rows | US-16 |
| C10 | `outcome` | string or null | As F3 | as F3 | no rows | US-17 |
| C11 | `outcome_at` | ISO datetime or null | As F4 | code only | no rows | US-17 |
| C12 | `classification_state` | string or null | As F5 | as F5 | no rows | US-16 |

Rule: C8 to C12 are written only when `item_id` is `null`. When an item exists, the `WatchItem` owns them. The read side takes `coalesce(item value, claim value)`.

### 1d. Intake health history: `data/exports/email_fetch_status.jsonl` (append-only)

One row per fetch run, same keys as the latest-only `data/exports/email_fetch_status.json` minus the log path. The latest-only file stays as it is.

| # | Field | Type | Allowed values | Who sets | Default for old runs | Story |
|---|---|---|---|---|---|---|
| H1 | `timestamp` | ISO datetime | UTC with offset | code only | no rows | US-27 |
| H2 | `success` | boolean | | code only | no rows | US-27 |
| H3 | `exit_code` | integer | | code only | no rows | US-27 |
| H4 | `duration_seconds` | number | | code only | no rows | US-27 |
| H5 | `new_ingested` | integer | 0 or more | code only | no rows | US-27 |

Field count: F1 to F10 = 10, L1 to L6 = 6, C1 to C12 = 12, H1 to H5 = 5; total 33. The assignment's seven named `WatchItem` fields are F1 to F4, F6 to F8. The spec adds `classification_state` (Q3 proposal state), `triggered_at` (life-cycle trigger date), `last_log_at` (log consistency check), `recorded_at` (replay honesty) and the claim-row classification copies (`NO_IMPACT` research without an item).

Privacy rule for ids: ACTION item ids from the e-mail adapter end in a slug of the instrument name (`ipos/evidence/email_adapter.py:241`). Every artefact that leaves `data/` (a committed file, a pasted report, a handover) MUST show `item_ref` = `R-` plus the first 10 hex characters of `sha256(item_id)`. The log and register keep the full `item_id` inside git-ignored `data/` (`git check-ignore -v data/claims.jsonl` prints `.gitignore:2:/data/`).

## 2. Mapping rule: how module and series are proposed and confirmed

**Owner question Q3 stays open.** Default: code proposes, the owner confirms. Until the owner answers, every classification written by code carries `classification_state = PROPOSED` and the read side shows it as unconfirmed.

### 2a. Where the proposal runs

The register boundary runs the proposal, not the adapters. `ActionWatchRegister.upsert_item` (`register.py:88`) MUST call `propose_classification(item, theme=None)` once, when the `item_id` is new and `classification_state` is `null`. `ipos/evidence/ingest.py` passes the claim `theme` as an optional keyword. The e-mail adapter needs no change, because it already supplies `item_class` and `instrument_or_topic`. The function reads text in memory and stores only codes.

### 2b. Proposal order (first match wins; stop at the first)

| Step | Input | Rule | Result |
|---|---|---|---|
| 1 | Existing `classification_state = CONFIRMED` | Skip all steps | No change |
| 2 | `instrument_or_topic` | Normalise with `normalize_sector_cluster` (`ipos/evidence/ingest.py:67-77`); when the result is a key of `sector_to_module`, use that entry | `module_id`, `series_ids` from the entry |
| 3 | `instrument_or_topic` | When the topic is an exact key of `topic_to_module` (non-sector labels such as the macro outlook label from the adapter), use that entry | as step 2 |
| 4 | claim `theme` (documents only) | Match each `theme_keywords` entry in file order on whole words, case-insensitive; the first entry with a hit wins | as step 2 |
| 5 | none matched | | `module_id = null`, `series_ids = []`, `classification_state = NONE` |

Series are never inferred from free text. `series_ids` come only from the matched entry and default to `[]`. The proposal MUST drop any series whose registry `module_id` differs from the proposed module.

Outcome proposal: `item_class = ACTION` proposes `REVIEW`; `item_class = WATCH` proposes `WATCH`. Code MUST NOT propose `NO_IMPACT` (an unmapped item is not a no-impact item) or `HIGH_PRIORITY_REVIEW` (open item O7). Only the owner sets those two.

Known weakness to show the owner: the substring mapper in `normalize_sector_cluster` can mislabel a company name as a sector (MC-Q5, `data/private/machine-c/docs/machine-c/spec.md`: the Airbus and Daimler Truck case). A proposal is therefore only a proposal.

### 2c. Config to add: `configs/research_mapping.yaml`

| Key | Shape | Content | Validated against |
|---|---|---|---|
| `schema_version` | string | `"1"` | n/a |
| `sector_to_module` | map: sector key to `{module_id, series_ids}` | One entry per key of `sector_definitions` in `configs/portfolio_mapping.yaml` (6 keys today). Each sector has `primary_stance_driver` (`equity`, `commodities`, `growth`), which names a stance dimension, not a module. The owner fills this map. | `module_id` in `configs/modules.yaml`; each series in `configs/registry.yaml` |
| `topic_to_module` | map: topic label to `{module_id, series_ids}` | Labels the adapters emit that are not sector keys (for example the macro outlook label, `email_adapter.py:264`) | as above |
| `theme_keywords` | list of `{keywords: [..], module_id, series_ids}` | Ordered; keywords are plain words, no regular expressions | as above |
| `expiry_proposal_weeks` | integer or null | `null` (open item O3) | integer at least 1 |
| `resolution_note_codes` | list | The five codes of F8 (open item O6) | non-empty |

The file MUST NOT hold ISINs, WKNs, instrument names or holding labels. `configs/portfolio_mapping.yaml` already maps instruments to modules in `mappings:`; that block holds holdings and MUST NOT be reused or copied here.

### 2d. Owner confirmation

The owner confirms with `python -I -m ipos.evidence.register_cli confirm --item-id <id> [--module <module_id>] [--series <id> ...] [--outcome <value>]`. The command validates the values like 2b, sets `classification_state = CONFIRMED`, writes `outcome_at` and `updated_at`, and saves through the register. A listing command `register_cli list --unconfirmed` shows items in state `PROPOSED` or `NONE` by `item_ref`.

## 3. Life-cycle rule

**Owner question Q4 stays open.** Default: the owner closes an item by hand with a date. Code MAY flag a candidate for EXPIRED after N weeks, with N unset (open item O3). Code never writes RESOLVED.

### 3a. States and transitions

| From | To | Who triggers | What it needs | Source of the rule |
|---|---|---|---|---|
| (new) | `OPEN` | code, at registration | seed log row | `register.py:27-33` |
| `OPEN` | `TRIGGERED` | owner, by hand | date `at`; sets F9 | exists in `ALLOWED_TRANSITIONS` |
| `TRIGGERED` | `RESOLVED` | owner, by hand | date `at` and a resolution code | exists |
| `OPEN` | `RESOLVED` | owner, by hand | as above | **new**, open item O4 (default: add) |
| `OPEN` or `TRIGGERED` | `EXPIRED` | owner, by hand (after a code candidate flag, if N is set) | date `at`; code `STALE` unless the owner names another | exists |
| `OPEN` | `QUARANTINED` | code (injection filter) | none | `register.py:75-86`; terminal |
| `RESOLVED`, `EXPIRED`, `QUARANTINED` | none | n/a | terminal | exists |

`QUARANTINED` is a fifth state that `WatchItem.status` comments do not list (`schemas.py:68`) but the code writes (`register.py:86`). The read side counts it separately and draws no life-cycle bar for it.

No code path sets `TRIGGERED` in this scope. Nothing compares `target_threshold` with market data (Machine C packet C3, finding 7), and adding that comparison is a new feature. The decision gate counts only `OPEN` ACTION items (`ipos/portfolio/decision.py:147-161`), so a `TRIGGERED` ACTION leaves the gate. The spec does not change the gate (open item O5).

### 3b. What a dated close needs

| Requirement | Rule |
|---|---|
| Command | `register_cli close --item-id <id> --to RESOLVED\|EXPIRED --on YYYY-MM-DD --code <resolution_note_code>` (and `trigger --item-id <id> --on YYYY-MM-DD`) |
| Date | The date MUST NOT lie after today and MUST NOT precede the item's `created_at` date. Without `--on`, the command uses today's date. |
| Code | One value of `resolution_note_codes`. EXPIRED without `--code` takes `STALE`. |
| Writes | `status`, `updated_at`, `resolved_at` (for RESOLVED and EXPIRED), `resolution_note_code`, one status-log row (`by = owner`, `at` = the date, `recorded_at` = now) |
| Failure | A refused command changes no byte of the register or the log |

### 3c. Expiry candidate (code proposes)

When `expiry_proposal_weeks` is an integer N, the read side sets `expiry_proposed = true` for each `OPEN` item with `age_weeks >= N`. The flag changes no status. When N is `null`, the flag is `false` for every item and the lane still shows `age_weeks`. This keeps the spec independent of MC-Q2 (alert life length) and MC-Q4 (where closing runs); both stay with the owner.

### 3d. Re-ingest guard

`upsert_item` MUST preserve, for an existing `item_id`: a terminal status (`RESOLVED`, `EXPIRED`, `QUARANTINED`), `TRIGGERED` status, F4 to F10 and any `CONFIRMED` classification. It MUST still replace text fields and MUST still accept a new `QUARANTINED` status (safety wins). This changes today's wholesale replacement and closes the reopen hazard in Machine C packet C3.

## 4. Read-side changes

All changes extend `ipos/history/research.py` (MA-07) and `ipos/history/dashboard.py`. No existing column is removed or renamed. `ALLOWED_COLUMNS` grows; `assert_no_text` stays and still rejects cells with `@`, `://`, `/` or `\`. New inputs: the status log, the claim store, `email_fetch_status.jsonl`, and the existing `series_history.csv` and `module_history.csv` from `ipos/history/build.py` (columns `as_of_date`, `series_id`, `score`, `module_id`, `module_score`).

### 4a. `watch_items.csv` new columns

| Column | Meaning |
|---|---|
| `item_ref` | `R-` plus 10 hex of `sha256(item_id)` (section 1 privacy rule) |
| `module_id` | Item value (F1); else the existing sector map; else blank |
| `series_ids` | F2 joined with `;` |
| `outcome`, `classification_state` | F3, F5 |
| `outcome_week` | Friday week of F4 |
| `triggered_week`, `resolved_week` | Friday week of the first `TRIGGERED` row and of F7 (from the log; fallback to F9, F7) |
| `age_weeks` | Weeks from `created_week` to the as-of week (last data week, or the replay week) |
| `weeks_open` | Weeks from `created_week` to `resolved_week` or to the as-of week |
| `expiry_proposed` | Section 3c |
| `resolution_note_code` | F8 |
| `status_log_ok` | `true` when the last log row's `to_status` equals the register status; `false` on mismatch; blank when the item has no log rows |
| `index_kind`, `index_id` | `series` and `series_ids[0]` when F2 is set; else `module` and `module_id`; blank when neither exists |
| `score_at_created` | Score of the index in `created_week` (blank when that week is not in the history; one earlier week within 2 weeks is allowed and no further) |
| `score_now` | Score in the as-of week |
| `score_change_since` | `score_now - score_at_created` (the "what the index did since" figure) |
| `score_change_at_close` | Score in `resolved_week` minus `score_at_created`, for closed items |

Note: for an e-mail item `created_at` is the sender's date (`email_adapter.py:256` and `:283`: `created_at=received_at`); for a document item it is the ingest time (field default factory, `schemas.py:69`). `created_week` therefore marks "when the source spoke" for e-mail and "when IPOS registered it" for documents. The lane MUST say so in its note.

### 4b. `research_items.csv` new columns

`module_id`, `series_ids`, `outcome` (highest outcome among linked items, order `NO_IMPACT` < `WATCH` < `REVIEW` < `HIGH_PRIORITY_REVIEW`; claim-row value when no item is linked), `n_claims_stored` (rows in the claim store for the source).

### 4c. `research_weekly.csv` new columns and a corrected count

| Column | Meaning |
|---|---|
| `n_items_triggered`, `n_items_resolved`, `n_items_expired` | Items whose first such log row falls in the week (by `at`) |
| `n_open_review_or_higher` | Items open at week end with outcome `REVIEW` or `HIGH_PRIORITY_REVIEW` |
| `n_items_open_at_week_end` | Now derived from the log when an item has log rows (open from `created_week` until its first `RESOLVED` or `EXPIRED` week); legacy items keep today's rule |
| `n_legacy_items` | Items counted by the legacy rule (no log rows) |

### 4d. Three new frames

| Frame (CSV) | Columns | Use |
|---|---|---|
| `module_research_weekly` | `week_end`, `module_id` (8 modules plus `none`), `n_arrived`, `n_items_opened`, `n_items_open_at_week_end` | P6 module rows (US-16, US-20) |
| `watch_index_path` | `item_ref`, `week_end`, `index_kind`, `index_id`, `score` | P6 sparkline from `created_week` to the as-of week (US-22) |
| `intake_health_weekly` | `week_end`, `n_runs`, `n_failed_runs`, `n_new_ingested`, `weeks_since_last_success` | P7 history (US-27) |

### 4e. Dashboard lane P6 (`ipos/history/dashboard.py:547-602`, `:799-842`)

| Element | Change |
|---|---|
| Rows | Keep the four type lanes as view "By type" (today's default). Add view "By module": one row per module that holds an item, plus a row "no module"; switch with `updatemenus`. |
| Marker shape | By view "By module", the shape encodes the outcome (4 shapes). No red-amber-green. An item without an outcome draws a small dot. |
| Life-cycle bar | One horizontal bar per watch or action item from `created_week` to `resolved_week`, or to the last data week while open. A tick marks `triggered_week`. The end marker is filled for RESOLVED and hollow for EXPIRED. The bar is dashed when `classification_state` is not `CONFIRMED`. |
| Index since | The hover text shows `index_id`, `score_at_created`, `score_now` and `score_change_since`. A detail row below the lane draws the `watch_index_path` sparkline for OPEN items and for items closed in the last 26 weeks, at most 12. It draws nothing for an item without `index_id`. |
| Status wording | "Current status" for legacy items; "status as recorded" for items with log rows. |
| Replay | Marker and bar state follow the replay week using `recorded_at`. Legacy items keep the label "registered by then". |
| P7 | Adds one history row from `intake_health_weekly` (runs, failures, new items). |

The score is a 0 to 100 supportive-scale value. The lane MUST NOT label a rise or fall as "right" or "wrong" for the watch item.

## 5. Acceptance criteria and tests

Format: EARS. Test names are pytest function names; each file runs on synthetic temp repos only (no real data), as `tests/test_machine_a_research_history.py` does.

### 5a. Criteria

| ID | Criterion | Story |
|---|---|---|
| RT-01 | WHEN the register loads a file written before Slice 1, the register MUST return every item with F1 to F10 empty and `status` unchanged. | US-16, US-21 |
| RT-02 | IF `outcome` is outside the four allowed values, THEN `WatchItem` MUST raise a validation error. | US-17 |
| RT-03 | WHEN a new item is registered, the register MUST append exactly one status-log row with `from_status = null`, `to_status` equal to the item status, `by = code`. | US-21 |
| RT-04 | WHEN `transition_status` succeeds, the register MUST append exactly one log row, MUST set `updated_at`, and MUST set `resolved_at` for `RESOLVED` and `EXPIRED`. | US-21 |
| RT-05 | IF a transition is not allowed, THEN the register MUST raise `ValueError`, MUST NOT append a log row and MUST NOT change the item. | US-21 |
| RT-06 | The status log writer MUST open the file in append mode only and MUST NOT rewrite or delete a row. | US-21 |
| RT-07 | WHEN `upsert_item` receives an existing `item_id`, the register MUST keep a terminal or `TRIGGERED` status, F4 to F10 and any `CONFIRMED` classification, and MUST NOT append a second creation row. | US-21 |
| RT-08 | WHEN `upsert_item` receives an existing `item_id` with status `QUARANTINED`, the register MUST store `QUARANTINED`. | US-21 |
| RT-09 | WHEN a new item has no classification, the register MUST set `module_id`, `series_ids` and `outcome` from the mapping config and `classification_state = PROPOSED`, or `NONE` when no rule matches. | US-16, US-17 |
| RT-10 | The classifier MUST propose only `module_id` values listed in `configs/modules.yaml` and only series whose registry module equals the proposed module. | US-16 |
| RT-11 | The classifier MUST NOT propose `NO_IMPACT` or `HIGH_PRIORITY_REVIEW`. | US-17 |
| RT-12 | WHILE `classification_state` is `CONFIRMED`, the classifier MUST NOT change `module_id`, `series_ids` or `outcome`. | US-16 |
| RT-13 | WHEN the owner runs `register_cli confirm`, the register MUST set `CONFIRMED`, `outcome_at` and `updated_at`; IF a value is invalid, THEN the command MUST change nothing. | US-16, US-17 |
| RT-14 | WHEN the owner runs `register_cli close`, the command MUST require a date not after today and not before the item's creation date, and a code from `resolution_note_codes`; IF either fails, THEN the register and the log MUST stay byte-identical. | US-21 |
| RT-15 | The code MUST NOT call `transition_status` with `RESOLVED` or `TRIGGERED` outside `register_cli`. | US-21 |
| RT-16 | WHILE `expiry_proposal_weeks` is `null`, `expiry_proposed` MUST be `false` for every item; WHEN it is an integer N, `expiry_proposed` MUST be `true` exactly for `OPEN` items with `age_weeks >= N`, and the status MUST stay unchanged. | US-21 |
| RT-17 | WHEN a document claim is ingested, the claim store MUST append one row with fields C1 to C12, MUST NOT contain any of `quote_exact`, `assertion`, `invalidation_condition`, `theme`, `speaker`, `instrument_or_topic`, and MUST NOT append a second row on re-ingest. | US-18 |
| RT-18 | WHEN a claim has no register item, the claim row MUST carry the classification fields C8 to C12; WHEN it has one, those fields MUST be `null` on the claim row. | US-17, US-18 |
| RT-19 | WHEN the fetch script ends a run, success or failure, it MUST append one row with H1 to H5 and MUST still write `email_fetch_status.json`. | US-27 |
| RT-20 | The research outputs MUST contain the columns of section 4 and MUST pass `assert_no_text`. | US-14 to US-22 |
| RT-21 | WHEN an item has `series_ids`, `score_change_since` MUST equal the series score in the as-of week minus the score in `created_week`; WHEN it has only `module_id`, the module score; WHEN neither, the index columns MUST be blank. | US-22 |
| RT-22 | IF `created_week` is missing from the score history by more than 2 weeks, THEN `score_at_created` and `score_change_since` MUST be blank. | US-22 |
| RT-23 | WHEN a replay week W is given, the weekly counts MUST use only log rows with `recorded_at` on or before the end of W. | US-23, US-24 |
| RT-24 | IF the last log row's `to_status` differs from the register status, THEN `status_log_ok` MUST be `false`; IF a log `item_id` is absent from the register, THEN the read side MUST list it as an orphan count and MUST NOT raise. | US-21 |
| RT-25 | IF the status log, the claim store or the fetch log is absent, THEN the read side MUST still produce all frames with the dependent columns blank. | US-14 to US-27 |
| RT-26 | Every committed or exported-outside-`data/` artefact MUST show `item_ref` and MUST NOT show an `item_id`, e-mail subject, sender, body, URL, quote or holding name. | all |
| RT-27 | The P6 HTML MUST draw a life-cycle bar for each watch and action item, MUST use outcome shapes in view "By module", MUST contain a "no module" row, and MUST NOT contain red-amber-green colour values for outcome. | US-17, US-19, US-21, US-22 |
| RT-28 | The existing tests `tests/test_evidence_claims.py`, `tests/test_evidence_ingest.py`, `tests/test_email_adapter.py` and `tests/test_machine_a_research_history.py` MUST pass unchanged. | all |

### 5b. Test list

| File (new unless marked) | Test | Asserts | Criteria |
|---|---|---|---|
| `tests/test_research_tracking_schema.py` | `test_old_register_loads` | A register JSON without new keys loads; new fields are empty; save and reload keep it | RT-01 |
| | `test_outcome_validation` | Four values pass, `"MAYBE"` raises | RT-02 |
| | `test_series_cap_and_shape` | 6 series ids raise; empty string raises | RT-02 |
| `tests/test_research_status_log.py` | `test_creation_row` | New item yields one row, `from_status` null | RT-03 |
| | `test_transition_row_and_fields` | Row count, `updated_at`, `resolved_at` | RT-04 |
| | `test_invalid_transition_no_write` | Log size and item unchanged after `ValueError` | RT-05 |
| | `test_append_only` | File prefix bytes identical after more writes; module source has no write mode `"w"` | RT-06 |
| | `test_upsert_guard` | Re-upsert of a closed, confirmed item keeps status and fields; no second creation row | RT-07 |
| | `test_upsert_quarantine_wins` | Malicious re-ingest sets `QUARANTINED` | RT-08 |
| | `test_log_consistency_flag` | Edited register status gives `status_log_ok` false | RT-24 |
| `tests/test_research_classify.py` | `test_sector_rule` | Sector key maps to configured module, `PROPOSED` | RT-09 |
| | `test_topic_and_keyword_rules` | Topic label and theme keyword each match; order decides | RT-09 |
| | `test_no_match_none_state` | Unmatched item gets `NONE`, null module | RT-09 |
| | `test_only_known_ids` | Unknown module and a foreign-module series are dropped | RT-10 |
| | `test_outcome_proposal_limits` | ACTION gives `REVIEW`, WATCH gives `WATCH`; never the extremes | RT-11 |
| | `test_confirmed_untouched` | `CONFIRMED` item survives a re-run of the classifier | RT-12 |
| | `test_config_has_no_holdings` | `configs/research_mapping.yaml` has no ISIN-shaped token | RT-26 |
| `tests/test_research_lifecycle.py` | `test_confirm_cli` | Valid and invalid values | RT-13 |
| | `test_close_cli_rules` | Future date, pre-creation date, missing code each refuse and leave bytes equal | RT-14 |
| | `test_open_to_resolved_if_allowed` | Passes once O4 default is applied | RT-14 |
| | `test_no_code_resolve` | Source scan: `transition_status(` with `RESOLVED` or `TRIGGERED` only in `register_cli.py` | RT-15 |
| | `test_expiry_flag` | `null` gives all false; N=4 flags only OPEN items aged 4 weeks or more; status unchanged | RT-16 |
| `tests/test_research_claim_store.py` | `test_row_fields_no_text` | Row keys equal C1 to C12; forbidden keys absent | RT-17 |
| | `test_reingest_no_duplicate` | Second ingest adds no row | RT-17 |
| | `test_classification_owner_rule` | Item-less claim carries C8 to C12; item-linked claim leaves them null | RT-18 |
| `tests/test_fetch_status_log.py` | `test_row_per_run` | Success and failure runs each append one row; latest file still written | RT-19 |
| `tests/test_machine_a_research_history.py` (extend) | `test_new_columns_and_no_text` | Section 4 columns exist; sentinel subject, sender and body strings never appear | RT-20, RT-26 |
| | `test_index_since` | Synthetic score history gives the expected change for series and module items | RT-21 |
| | `test_index_since_gap` | Missing creation week gives blank | RT-22 |
| | `test_replay_uses_recorded_at` | A back-dated close is invisible before its `recorded_at` week | RT-23 |
| | `test_orphans_and_absent_files` | Orphan counted; absent log, claims and fetch files do not raise | RT-24, RT-25 |
| `tests/test_machine_a_dashboard_p6.py` | `test_p6_lifecycle_bars` | HTML holds one bar per item, "no module" row, outcome shapes, no outcome colour in RAG | RT-27 |
| Regression run | `pytest tests/test_evidence_claims.py tests/test_evidence_ingest.py tests/test_email_adapter.py tests/test_machine_a_research_history.py` | All pass unchanged | RT-28 |

## 6. Implementation slices

Each slice fits one reviewed run. Order: 1, 2, 3, 4. Slice 3 may run before Slice 2 because it shows blank module columns when no classification exists.

| Slice | Scope | Files touched | Depends on other session's work | Done when |
|---|---|---|---|---|
| 1. Storage and life cycle | F4 to F10 and F1 to F3, F5 on `WatchItem`; status-log writer; `transition_status` with `at`, `by`, `note_code`; creation row; upsert guard (3d); `register_cli close` and `trigger`; `OPEN -> RESOLVED` (if O4 default holds) | `ipos/evidence/schemas.py`, `ipos/evidence/register.py`, new `ipos/evidence/status_log.py`, new `ipos/evidence/register_cli.py`, tests of `test_research_tracking_schema.py`, `test_research_status_log.py`, `test_research_lifecycle.py` (close part) | None. `email_adapter.py` is not touched; its item construction (`:247`, `:274`) stays valid because every field is optional. | RT-01 to RT-08, RT-14, RT-15; RT-28 passes |
| 2. Mapping and claim store | `configs/research_mapping.yaml`; `classify.py`; register hook for new items; `register_cli confirm` and `list --unconfirmed`; claim store for the document path | new `configs/research_mapping.yaml`, new `ipos/evidence/classify.py`, new `ipos/evidence/claim_store.py`, `ipos/evidence/register.py` (hook), `ipos/evidence/register_cli.py`, `ipos/evidence/ingest.py` (one call near `:269` and the `theme` keyword at `:305`), `tests/test_research_classify.py`, `tests/test_research_claim_store.py`, confirm part of `tests/test_research_lifecycle.py` | None for code. The owner fills `sector_to_module`; Machine C owner question MC-Q5 (sector tag at write time) overlaps and MUST be answered once. | RT-09 to RT-13, RT-16 (flag input), RT-17, RT-18, RT-26 (config) |
| 3. Read side and P6 | Section 4 columns and frames; `item_ref`; index-since join with `series_history.csv` and `module_history.csv`; P6 views; P7 row | `ipos/history/research.py`, `ipos/history/dashboard.py`, `tests/test_machine_a_research_history.py`, new `tests/test_machine_a_dashboard_p6.py` | None. `ipos/history/` is untracked work of the MA-07 run; commit it before this slice starts. | RT-16, RT-20 to RT-27 |
| 4. Adapter and fetch hooks | One call to `record_claim` after the e-mail upsert; one call to `append_fetch_status` at the end of each fetch run; optional one-off seed rows for legacy items (owner-approved only) | `ipos/evidence/email_adapter.py`, `scripts/fetch_research_emails.py`, new `ipos/evidence/fetch_status.py`, `tests/test_email_adapter.py` (extend), new `tests/test_fetch_status_log.py` | **Yes.** Both files hold the other session's uncommitted edits (`git status --short` lists them as modified on 2026-12-10). Start only after that session commits. | RT-17 (e-mail path), RT-19 |

### 6a. Integration dependencies on the other session

| Item | Dependency | Action |
|---|---|---|
| `ipos/evidence/email_adapter.py` | Builds the e-mail `WatchItem` and the `CLM-<id>` claim id; adds no claim object | Read only here. Slice 4 adds one call. Slices 1 to 3 need no edit. |
| `scripts/fetch_research_emails.py` | Writes `email_fetch_status.json` (`:580-586`) | Read only here. Slice 4 adds one call. |
| `docs/machine-c/` | Packets C2 (sector matching), C3/C4 (life cycle, silent failure), C5 (e-mail lane) and owner questions MC-Q2 to MC-Q6, MC-Q8, MC-Q9 to MC-Q11 | Read only. Overlaps in the table below. |

| This spec | Machine C item | Overlap and handling |
|---|---|---|
| Section 3 expiry candidate flag | C3 hooks A to C, MC-Q2 (alert life), MC-Q3 (look of expired alerts), MC-Q4 (where closing runs) | This spec ships a read-side flag and a manual close only. The owner answers each question once. A later expiry writer reuses `transition_status` with `at`, `by = code`. |
| Section 2 mapping | C2, MC-Q5 (sector at write time), MC-Q6 (FX alert) | This spec stores `module_id`; MC-Q5 would store a sector. Both can coexist; an FX topic has no sector and maps by `topic_to_module` or `theme_keywords` to the `FX` module. |
| Section 3d upsert guard | C3 overwrite hazard | Closes the hazard for status and the new fields. |
| `status log` survives a wiped register | C4, MC-Q8 (unreadable register is replaced by an empty one, `register.py:43-63`) | The log makes the loss visible as orphans (RT-24). It does not fix the loader. |
| Section 1d intake health | C5, MC-Q9 (feed alive), MC-Q11 (lookback) | The history shows when runs stopped. A "skipped: too old" counter is not part of H1 to H5. |

## Open owner items

Each item stays open until the owner answers. None is decided here.

| # | Question | Default used in this spec | Blocks |
|---|---|---|---|
| O1 (Q3) | Who picks module and outcome: you by hand, or code proposes and you confirm? | Code proposes (`PROPOSED`), owner confirms (`CONFIRMED`) | US-16, US-17, US-22; Slice 2 |
| O2 (Q4) | Do you close an item by hand with a date, and what counts as RESOLVED? | Owner closes by hand with a date and a code; RESOLVED means the owner recorded an end, not that the thesis proved right | US-21, US-22; Slice 1 |
| O3 | After how many weeks N may code flag an OPEN item as an EXPIRED candidate? | `null` (flag off); `age_weeks` is shown anyway | RT-16 |
| O4 | May an OPEN item go straight to RESOLVED without TRIGGERED? | Yes, owner only (adds one transition to `ALLOWED_TRANSITIONS`) | RT-14 |
| O5 | Should a TRIGGERED ACTION still count at the decision gate (today only OPEN counts, `decision.py:147-161`)? | No change | Same as MC question on gate policy (C3 owner question 6) |
| O6 | Which resolution codes? | Five: `CONFIRMED_BY_EVENTS`, `INVALIDATED`, `SUPERSEDED`, `NO_LONGER_RELEVANT`, `STALE` | F8 |
| O7 | May code ever propose `HIGH_PRIORITY_REVIEW`? | Never; only the owner sets it | RT-11 |
| O8 | Do the Machine C answers (MC-Q2 life length, MC-Q4 closing place, MC-Q5 sector tag) replace any default above? | No replacement until answered | Slice 4 and any expiry writer |

## Failure guards

- Do not read a missing module link as "no impact". An item with `classification_state = NONE` is unclassified.
- Do not show a `PROPOSED` classification as fact. The lane marks it with a dashed bar and the word "proposed".
- Do not let code write `RESOLVED` or `TRIGGERED`. Only `register_cli`, run by the owner, writes them; `grep -rn "transition_status(" ipos scripts` MUST list no other writer of those two states.
- Do not re-ingest through an unguarded `upsert_item`. A wholesale replace reopens closed items and erases the owner's confirmation (Section 3d).
- Do not put quote text, subjects, senders, URLs, instrument names or full `item_id` values into any committed file, report or handover. Use `item_ref`.
- Do not read `score_change_since` as a verdict on the watch item. A score is a supportive-scale value, not a forecast outcome.
- Do not claim a past week's status for a legacy item. Without log rows the lane says "registered by then", never "open then".
- Do not edit `ipos/evidence/email_adapter.py`, `scripts/fetch_research_emails.py` or `docs/machine-c/` before the other session commits them.
- Do not treat a passing test list as done. Slice 1 is done when an old register file loads, a re-ingest leaves a closed item closed, and the log shows the close with its date.
