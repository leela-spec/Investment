---
okf_version: "0.2"
type: Specification
id: MA-OPS-STORIES
title: "Machine A operator user stories over time"
description: "Ten operator journeys and 32 user stories that say how the owner tracks research, indices and watched items over time, ordered into three build slices."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, operator, user-stories, dashboard, time-series, research, alerts]
---

# Machine A operator user stories over time

## Bottom line

- **21 of 32 stories need no new data and no owner decision (Slice 1).** Eight panels (P1 to P8) serve them; the built prototype adds P9 as a standalone prototype built on stored series, module, regime, run, register and receipt data. Slice 1 reads the 240-week recomputed module CSV, so it does not wait for the 11-week limit of `agg_*` (inventory gap 1).
- **8 stories need new capture (Slice 2); 3 need an owner decision (Slice 3).** The research-to-module link, the outcome category, the watch-item life cycle, the claim record, forecast outcomes and e-mail intake health do not exist as stored fields today. Rules (D2, D6, D1) and the sound/neutral/bad labels (D3) wait for the owner.
- **Research is thin today, so the research lane shows little.** The inventory holds 3 e-mail notes over 2 Monday-start weeks (3 Friday weeks in research_items.csv), 7 watch items over 4 weeks (all OPEN) and 1 document card. The lane must show that honestly and must not look empty by mistake.

Facts come from [01-time-tracking-inventory.md](01-time-tracking-inventory.md) ("inventory"). Row numbers (`row N`) are its tracked-objects table; `gap N` is its list of 14 gaps. Dashboard terms V1-V9, D1-D6 and Q1-Q5 come from [03-views-and-axes.md](../dashboard/03-views-and-axes.md), [05-decisions.md](../dashboard/05-decisions.md) and [01-purpose.md](../dashboard/01-purpose.md).

## 1. Journeys

The owner reads weekly (the latest week is Friday 2026-12-04), decides by hand and never trades through IPOS. Every journey ends in a reading, never in an order.

| ID | Journey | Data moving through Machine A | Stories |
|---|---|---|---|
| J1 | Friday read in 30 seconds | New week's series, modules, regime and budget land; research and alerts that arrived since last Friday are counted. The operator sees what changed and why. | US-01 to US-04 |
| J2 | Budget and regime over time | Weekly budget, regime label and confidence form a history; module disagreement forms a second history beneath it. | US-05, US-06 |
| J3 | One index over 1 and 5 years | One series' weekly score and value reach back 240 to 2,971 weeks. Nine series have been frozen since 2026-07-17 and carry a placeholder mark. | US-07 to US-09 |
| J4 | One module: direction and drivers | A module score is the weighted sum of its input scores. The operator sees direction, then the inputs behind it. | US-10 to US-13 |
| J5 | A research item arrives | E-mail or document is ingested, becomes a claim, becomes a watch item, gets a module link and an outcome, and sits on the timeline at its date. | US-14 to US-18 |
| J6 | The watch list over time | A watch item is opened, stays open or resolves; the linked series or module keeps moving meanwhile. | US-19 to US-22 |
| J7 | What did I know then (replay) | The operator picks a past week; every panel redraws as of that week, including research registered by then. | US-23, US-24 |
| J8 | Can I trust the data over time | Freshness, placeholder state, run status and intake health are kept per week. | US-25 to US-27 |
| J9 | Chart alerts over time | An alert event fires on a series (or a ticker that maps to one) and appears on the timeline at its date. | US-28, US-29 |
| J10 | Rules and forecasts over time | Playbook rules fire per week after the E5 shadow run; forecasts per stance dimension resolve at `resolve_on`. | US-30 to US-32 |

Splits and merges from the starter list: the budget history is split out of J1 (J2); rules and forecasts merge into J10 because both answer "was the system right, and how often".

## 2. User stories

State vocabulary: **derivable** = stored data suffices, only a transform or view is missing; **needs new capture** = a field or file must be written first; **needs owner decision** = a D-item blocks it. Panels P1 to P8 are defined in section 4; P9 (rules over time) in dashboard/07-rules-view.md.

### J1 Friday read in 30 seconds

**US-01** As the operator I want the budget, regime and confidence of this week next to last week and four weeks ago so that I know in 30 seconds whether anything turned.
- The header strip MUST show `risk_budget_0_100`, `regime_label` and `confidence_0_100` for the selected week with the 1-week and 4-week change.
- When the regime label differs from the prior stored week, the header strip MUST show both labels.
- The header strip MUST show the badge "Live 13/22 · Placeholder 9/22".
- Data path: `warehouse.agg_regime` -> delta against `as_of_date` minus 1 and 4 weeks -> P1.
- State: derivable. Evidence: rows 7, 8, 9; gap 1.

**US-02** As the operator I want to see which module moved the budget since last week so that I can name the cause of the change.
- The budget timeline MUST split the budget change into one contribution per module.
- The panel MUST rank the three largest contributions of the selected week.
- Data path: `agg_module.module_score` times the weight in `agg_module.params_json` -> weekly contribution -> P2 (stacked) and P4 (module minus budget).
- State: derivable. Evidence: rows 6, 8; Links table row "Module -> regime and budget, same week".

**US-03** As the operator I want the active contradictions named in plain text so that I see which areas disagree.
- The divergence strip MUST list each active contradiction of the selected week with the modules involved.
- The list MUST read the modules from `details_json` key `_modules`.
- Data path: `warehouse.log_contradiction.details_json` -> module names -> P4 text list.
- State: derivable. Evidence: row 10; gap 10.

**US-04** As the operator I want a count of research items and alerts that arrived since last Friday so that I know whether to open the research lane.
- The header strip MUST show the number of research items with `received_at` or `registered_at` after the prior week's `as_of_date`.
- The header strip MUST show the number of alert events with `observed_at` after the prior week's date, or "alerts not loaded" when the alert export is absent.
- Each count MUST link to its row in P6.
- Data path: `data/inbox/research/*.md` frontmatter and receipts; alert export (G1) -> weekly count -> P1.
- State: derivable. Evidence: gap 2; gap 7.

### J2 Budget and regime over time

**US-05** As the operator I want the budget history with regime shading and confidence so that I see how long a regime lasted and how sure the system was.
- The budget timeline MUST draw `risk_budget_0_100` over time with `regime_label` as background shading.
- The timeline MUST lower the opacity of the budget line in weeks with low confidence (memo: 100% at or above 70, 55% below 50).
- The timeline MUST state the number of weeks stored on screen.
- Data path: `agg_regime` (11 weeks) and the 240-week recomputed CSV -> P2.
- State: derivable (the 11 stored weeks are drawn today; the longer history needs the recomputed CSV). Evidence: rows 7, 8, 9; gap 1.

**US-06** As the operator I want module disagreement drawn over time so that I see when areas drift apart.
- The divergence strip MUST draw cross-module dispersion per week.
- The strip MUST draw each module's score minus the budget for the selected week and for four weeks earlier.
- Data path: `agg_module.module_score`, `agg_regime.risk_budget_0_100` -> M minus B and standard deviation -> P4.
- State: derivable. Evidence: rows 6, 8; gap 10.

### J3 One index over 1 and 5 years

**US-07** As the operator I want one series' score over 52 and 260 weeks so that I judge a level against its own history.
- The heat strip MUST show 52 weeks by default and 260 weeks on zoom.
- Each series row MUST show its score on the shared 0 to 100 scale.
- A series with fewer than 260 weeks (the 9 series from 2022-05-06 have 240) MUST show the real start of its history, not a blank that looks like a low score.
- Data path: `warehouse.fact_score` (`series_id`, `as_of_date`, score) -> P5.
- State: derivable (a 22 by 52 weeks heatmap is drawn today; 260-week zoom is new). Evidence: row 5.

**US-08** As the operator I want every placeholder series marked wherever it appears so that a frozen input never looks like live motion.
- The heat strip MUST hatch placeholder rows at 45 degrees and append "[PLACEHOLDER]" to the row label.
- A module small multiple that contains a placeholder input MUST draw its line dashed.
- The mark MUST come from a stored flag (`vintage_id LIKE 'synthetic@%'` or `data_state` in `series-trace.csv`), never from a typed list.
- Data path: `fact_observation.vintage_id` -> `is_placeholder` -> P5, P3, P7.
- State: derivable. Evidence: row 1 note; gap 12; DD-05.

**US-09** As the operator I want to open one series and see its raw value next to its score so that I know what the score is made of.
- When the operator selects a heat-strip row, the panel MUST show the weekly canonical value and the score on two aligned lines.
- The drill-down MUST show the source, the last real observation date and the placeholder flag.
- Data path: `fact_weekly` (value) and `fact_score` -> selected-row drill-down -> P5.
- State: derivable. Evidence: rows 3, 5.

### J4 One module: direction and drivers

**US-10** As the operator I want each module's score and direction on one shared scale so that I see which module improves or worsens.
- The grid MUST draw 8 panels with the same 0 to 100 vertical scale.
- Each panel MUST show an arrow from the 4-week and the 12-week change.
- Each panel MUST show the stance value as a marker.
- Data path: `agg_module` (`module_score`, stance value) -> change over 4 and 12 weeks -> P3.
- State: derivable (the 52-week history needs the recompute). Evidence: row 6; gap 1; DD-06.

**US-11** As the operator I want to see which inputs drive a module so that I can name the cause of its direction.
- When the operator selects a module panel, the panel MUST list its input series with weight and 4-week change in score.
- The panel MUST rank the inputs by weight times 4-week change.
- Data path: `dim_series.module_id`, `agg_module.params_json` key `weights`, `fact_score` -> weight times change -> P3 with P5 rows grouped by module.
- State: derivable. Evidence: rows 5, 13; Links table rows "Series -> module", "Module -> regime and budget".

**US-12** As the operator I want past weeks to show the inputs a module had then so that a membership change never rewrites history.
- The store MUST hold `valid_from` and `valid_to` per series-module pair.
- The replay MUST use the membership valid in the selected week.
- Data path: `dim_series` -> new columns `valid_from`, `valid_to` (weights already in `params_json`) -> P3 and P8.
- State: needs new capture. Evidence: gap 9; row 13.

**US-13** As the operator I want each module labelled sound, neutral or bad so that I read the verdict without comparing numbers.
- The module panels MUST draw the sound, neutral and bad bands only after the owner decides D3.
- Until then the panels MUST label any band "D3 default, not decided".
- Data path: bands from the D3 decision -> P3 shading and P2 shading.
- State: needs owner decision (D3). Evidence: 05-decisions.md D3.

### J5 A research item arrives

**US-14** As the operator I want each research item shown on the timeline at its date so that I see when research arrived and how much.
- The research lane MUST place each e-mail at `received_at` (the sender's date) and each document at its `created_at` or receipt `ingested_at`.
- The lane MUST show a count per week using the same horizontal axis as the budget timeline.
- The lane MUST NOT show subjects, senders or document titles in any exported or committed file.
- Data path: `data/inbox/research/*.md` frontmatter `received_at`; `*.json` `created_at`; `.ingested/*.receipt.json` `ingested_at` -> weekly count -> P6.
- State: derivable. Evidence: rows 15, 18, 19, 20; gap 2.

**US-15** As the operator I want to follow a research item to its watch item and claim so that I see what it caused.
- When the operator selects a research item, the lane MUST show its watch item, its `linked_claim_ids` and its receipt date.
- The lane MUST show "no module link" for every item until a module key exists.
- Data path: e-mail `event_id` / document `source_id` -> receipt `item_id` / `claims_processed` -> `action_watch_register.json` `linked_claim_ids` -> P6.
- State: derivable. Evidence: rows 19, 20, 22, 23; Links table rows "Research item -> watch item", "Watch item -> claim".

**US-16** As the operator I want each research item tied to a module and a series at intake so that it appears against the index it concerns.
- The register MUST hold `items[].module_id` and `items[].series_id` (both nullable) on every new item.
- The claim record MUST carry the same two keys.
- The intake MUST reject a `module_id` outside the 8 modules.
- Data path: intake (e-mail adapter, document ingest) -> `data/action_watch_register.json` `items[].module_id`, `items[].series_id` -> P6 on a module row.
- State: needs new capture. Evidence: gap 3; Links table row "Research item -> series or module".

**US-17** As the operator I want each research item to carry its outcome category so that I see how much attention it needed.
- The register MUST hold `items[].outcome` (NO_IMPACT, WATCH, REVIEW or HIGH_PRIORITY_REVIEW) and `items[].outcome_at`.
- The lane MUST show the category as a marker shape, not as red-amber-green.
- Data path: intake -> `items[].outcome`, `items[].outcome_at` -> P6.
- State: needs new capture. Evidence: gap 4.

**US-18** As the operator I want each claim kept as a record so that I can say which source gave which claim and when.
- The claim store MUST hold `claim_id`, `source_id`, `source_received_at`, `item_id` and `status`.
- The claim store MUST NOT hold quote text in the public repository.
- Data path: `build_claim` (`ipos/evidence/ingest.py:269`) -> `claims.jsonl` or `warehouse.fact_claim` -> P6 detail.
- State: needs new capture. Evidence: gap 6; row 21.

### J6 The watch list over time

**US-19** As the operator I want all watch and action items on a timeline with their age so that I see what has been open for a long time.
- The lane MUST draw each item at `created_at` and show its age in weeks.
- The lane MUST separate WATCH from ACTION items.
- The lane MUST label a status as "current status", because only the latest status is stored.
- Data path: `action_watch_register.json` `items[]` (`created_at`, `item_class`, `status`) -> P6.
- State: derivable. Evidence: row 23; gap 5 (limits the status wording).

**US-20** As the operator I want each action item placed on its module so that I see which area it touches.
- The lane MUST map `instrument_or_topic` (a sector, for ACTION items only) to a module through the action matrix `sector` and `module` columns.
- A WATCH item MUST appear in a row named "no module" until US-16 exists.
- Data path: `items[].instrument_or_topic` -> `action_matrix` sector-to-module map -> P6.
- State: derivable (ACTION items only). Evidence: gap 3 (ACTION-item row); gap 8.

**US-21** As the operator I want a watch item's life cycle recorded so that I see when it opened, triggered and resolved.
- The register MUST hold `items[].updated_at` and `items[].resolved_at`, or an append-only status log keyed by `item_id`.
- A status change MUST append a dated row; it MUST NOT overwrite the old one.
- Data path: owner action or code -> status log -> P6 bar from opened to resolved.
- State: needs new capture. Evidence: gap 5; row 23.

**US-22** As the operator I want to see what the linked index did since an item opened so that I judge whether the watch was right.
- The lane MUST draw the linked series or module score from the item's `created_at` to the selected week.
- The lane MUST NOT draw the line for an item with no `series_id` or `module_id`.
- Data path: `items[].series_id` or `items[].module_id` plus `created_at` -> slice of `fact_score` or `agg_module` -> P6 sparkline.
- State: needs new capture (depends on US-16). Evidence: gap 3; gap 8.

### J7 What did I know then

**US-23** As the operator I want to pick any past week and see the dashboard as of that week so that I recall what I knew when I decided.
- The week selector MUST list every week present in `fact_score` and MUST mark each week that has no aggregate row.
- When the operator selects a week, P1 to P7 MUST redraw with data up to and including that `as_of_date` only.
- The selector MUST name the weeks 2026-07-24 to 2026-09-18 and 2026-10-16 as "no aggregate stored; recomputed" when the prototype shows recomputed values.
- Data path: `fact_score.as_of_date`, `agg_*.as_of_date`, `data/exports/snapshots/<date>` folder names -> week list -> P8 drives P1 to P7.
- State: derivable (the recompute closes gaps 1 and 13). Evidence: gaps 1, 13; rows 6 to 8, 25.

**US-24** As the operator I want the research and alerts registered by the selected week shown with it so that I see what research stood then.
- The replay MUST show items with `created_at`, `received_at` or `observed_at` at or before the selected week.
- The replay MUST label them "registered by then", not "open then", until US-21 stores resolution.
- Data path: P8 week -> filter of P6 rows by date -> P6 and P1 counts.
- State: derivable. Evidence: rows 15, 23, 24; gap 5.

### J8 Can I trust the data over time

**US-25** As the operator I want the age of each input's last real observation shown per week so that I see which inputs went stale and when.
- The data-trust strip MUST show, per series, the weeks since its last non-placeholder `obs_date` as of the selected week.
- The strip MUST outline a series that is stale and hatch a series that is a placeholder.
- Data path: `fact_observation.obs_date`, `vintage_id` -> age as of week -> P7.
- State: derivable. Evidence: row 1; gap 12; V7.

**US-26** As the operator I want the run status of each week so that I know whether the pipeline finished cleanly.
- The data-trust strip MUST show one cell per week with the `run_log` status (OK or DEGRADED per `ipos/advisor/rule_engine.py:612`).
- A week without a run row MUST show an empty cell labelled "no run".
- The strip MUST NOT use red-amber-green.
- Data path: `warehouse.run_log` (`as_of_date`, `stage`, `status`) -> worst status per week -> P7.
- State: derivable (the distinct status values were not listed in the inventory; confirm at build). Evidence: row 14; gap 13.

**US-27** As the operator I want e-mail intake and automation health kept per run so that I see when the intake stopped.
- Every e-mail fetch MUST append one row with `timestamp`, `success`, `exit_code`, `new_ingested`.
- The store MUST keep the rows; it MUST NOT overwrite the latest-only status file.
- Data path: fetch script -> `data/exports/email_fetch_status.jsonl` (or `run_log` rows) -> P7 history.
- State: needs new capture. Evidence: gap 14; rows 26, 27.

### J9 Chart alerts over time

**US-28** As the operator I want each alert shown at its date on the timeline so that I see when a line or rule fired.
- The lane MUST place each event at `observed_at` with its `family` (CHART_LINE, SYMBOL_RULE, INDICATOR_RULE, MACRO_RULE, SYSTEM) as marker shape.
- The heat strip MUST draw a tick in the week of an alert on the mapped series row.
- When no alert rows are loaded, the lane MUST say "alerts not loaded" and MUST NOT show an empty lane that reads as "no alerts".
- Data path: Postgres `events` -> read-only export to `warehouse.log_alert_event` (`observed_at`, `family`, `symbol`, `state_to`, `context.series_id`) -> P6 and P5.
- State: derivable (live rows unverified; gate G1 in section 3). Evidence: row 24; gap 7.

**US-29** As the operator I want each alert tied to its series and module so that I see which area it concerns.
- The export MUST map a Yahoo ticker to a `series_id` through `configs/registry.yaml` and `configs/indicator_universe.yaml`.
- An alert with no mapped series MUST appear in a row named "unmapped".
- The lane MUST reach a module only through its series.
- Data path: `events.symbol`, `events.context.series_id` -> ticker map -> `dim_series.module_id` -> P6 module rows.
- State: derivable (live rows unverified; gate G1). Evidence: row 24; Links table rows "Alert -> series", "Alert -> module".

### J10 Rules and forecasts over time

**US-30** As the operator I want the playbook rules that fired each week shown over time so that I see which rules carry the verdict.
- The rules view MUST show one row per rule that fired and one column per week, from the E5 shadow run onward.
- The view MUST show the stance as three readings only if the owner confirms D6.
- The view MUST present rules as an annotation of the module tilts only if the owner confirms D2.
- Data path: `ipos/advisor/rule_engine.py` weekly hits (to build) -> rule-hit table -> V9 (see [07-rules-view.md](../dashboard/07-rules-view.md)).
- State: needs owner decision (D2, D6). Evidence: [05-decisions.md](../dashboard/05-decisions.md) D2, D6; [rule-map.md](../rule-map.md).

**US-31** As the operator I want to see which rules cannot run so that a silent rule is not read as a calm market.
- The rules view MUST state "37 of 126 rules evaluable on the 22 inputs; 29 cite a seminar rule (14 clean, 13 direction unverified, 2 contradicting)" from `rule-map.csv`.
- The view MUST list the rules that need new inputs, grouped by the missing input.
- Data path: `docs/machine-a/rule-map.csv` -> coverage counts -> V9.
- State: needs owner decision (D1: which inputs to add; D2). Evidence: [rule-map.md](../rule-map.md) lines 1-40.

**US-32** As the operator I want each past forecast checked at its `resolve_on` date so that I see how often the system was right.
- The forecast table MUST hold `resolved_value` and `hit` for every forecast whose `resolve_on` is past.
- The view MUST show hit counts per stance dimension (duration, equity, commodities, usd).
- Data path: `warehouse.log_forecast` (99 rows) -> new `resolved_value`, `hit` filled at `resolve_on` -> forecast history view.
- State: needs new capture. Evidence: gap 11; row 11.

## 3. Build order

Counts: Slice 1 = 21, Slice 2 = 8, Slice 3 = 3; total 32.

**Slice 1 prerequisites.** The prototype reads the recomputed 240-week CSV and the stored warehouse read-only; it writes nothing to the warehouse. It runs under the D5 default (time horizontal, score vertical) and shows bands only as "D3 default, not decided". **Gate G1:** the alert stories (US-28, US-29) enter Slice 1 only if a read-only export of Postgres `events` returns rows; otherwise they move to Slice 2 under gap 7.

### Slice 1: derivable from stored data, no owner decision

| Story | Journey | Panel | Evidence |
|---|---|---|---|
| US-01 | J1 | P1 header strip | rows 7-9; gap 1 |
| US-02 | J1 | P2 budget and contribution timeline (with P4) | rows 6, 8 |
| US-03 | J1 | P4 divergence and dispersion strip | row 10; gap 10 |
| US-04 | J1 | P1 header strip (links to P6) | gaps 2, 7 |
| US-05 | J2 | P2 budget and contribution timeline | rows 7-9; gap 1 |
| US-06 | J2 | P4 divergence and dispersion strip | rows 6, 8; gap 10 |
| US-07 | J3 | P5 22-series heat strip | row 5 |
| US-08 | J3 | P5 heat strip (marks also on P3, P7) | gap 12; row 1 note |
| US-09 | J3 | P5 heat strip drill-down | rows 3, 5 |
| US-10 | J4 | P3 module small multiples | row 6; gap 1 |
| US-11 | J4 | P3 module small multiples (with P5) | rows 5, 13 |
| US-14 | J5 | P6 research and watch lane | rows 15, 18-20; gap 2 |
| US-15 | J5 | P6 research and watch lane | rows 19, 20, 22, 23 |
| US-19 | J6 | P6 research and watch lane | row 23; gap 5 |
| US-20 | J6 | P6 research and watch lane | gaps 3, 8 |
| US-23 | J7 | P8 week replay selector (drives P1 to P7) | gaps 1, 13 |
| US-24 | J7 | P8 week replay selector (drives P6) | rows 15, 23, 24 |
| US-25 | J8 | P7 data-trust strip | row 1; gap 12 |
| US-26 | J8 | P7 data-trust strip | row 14; gap 13 |
| US-28 | J9 | P6 lane (alert row) and P5 ticks; gate G1 | row 24; gap 7 |
| US-29 | J9 | P6 lane (module rows); gate G1 | row 24; gap 7 |

That list holds 21 stories (US-01 to US-11 is 11, plus US-14, 15, 19, 20, 23, 24, 25, 26, 28, 29 is 10).

### Slice 2: needs new capture

| Story | New file or field | Evidence |
|---|---|---|
| US-12 | `dim_series.valid_from`, `dim_series.valid_to` | gap 9 |
| US-16 | `action_watch_register.json` `items[].module_id`, `items[].series_id`; same keys on the claim record | gap 3 |
| US-17 | `items[].outcome`, `items[].outcome_at` | gap 4 |
| US-18 | `claims.jsonl` or `warehouse.fact_claim`: `claim_id`, `source_id`, `source_received_at`, `item_id`, `status` | gap 6 |
| US-21 | `items[].updated_at`, `items[].resolved_at`, or an append-only status log keyed by `item_id` | gap 5 |
| US-22 | uses `items[].series_id` or `module_id` (US-16) | gaps 3, 8 |
| US-27 | `data/exports/email_fetch_status.jsonl` or `run_log` rows | gap 14 |
| US-32 | `log_forecast.resolved_value`, `log_forecast.hit` | gap 11 |

Slice 2 holds 8 stories. US-16, US-17, US-18 and US-21 change the research intake; US-12, US-27 and US-32 change the warehouse or run files.

### Slice 3: needs an owner decision

| Story | Decision | Blocks |
|---|---|---|
| US-13 | D3 (bands) | sound/neutral/bad labels and band shading |
| US-30 | D2 (annotate or replace), D6 (three readings) | rules over time (after E5 shadow run) |
| US-31 | D1 (inputs to add), D2 | rule coverage view |

Slice 3 holds 3 stories.

## 4. Panel spec for Slice 1

Every panel uses the time axis of P2 where it has one. Color is continuous; no red-amber-green. Bands at 40 and 60 appear only as "D3 default, not decided". The 9 frozen series (NFCI, DTWEXBGS, HY_OAS, IG_OAS, WALCL, UMCSENT, DFF, WRESBAL, ICSA; `series-trace.csv` `data_state`) carry the placeholder mark in every panel that shows them.

| Panel | Horizontal axis | Vertical axis | Color meaning | Source column(s) | Stories |
|---|---|---|---|---|---|
| P1 Header strip | none (cells: this week, 1 week ago, 4 weeks ago) | none (numbers) | budget on a continuous diverging scale centered at 50; regime as text; placeholder badge "Placeholder 9/22" | `agg_regime.risk_budget_0_100`, `regime_label`, `confidence_0_100`; `dim_series`; `fact_observation.vintage_id`; research and alert counts | US-01, US-04 |
| P2 Budget and contribution timeline | time, 52 weeks default, 260 on zoom | budget 0 to 100; stacked module contributions centered at 50 | one hue per module; regime as background shading; confidence as line opacity; neutral band 40 to 60 drawn only as "D3 default, not decided" | `agg_regime.risk_budget_0_100`, `regime_label`, `confidence_0_100`; `agg_module.module_score`, `params_json` key `weights` | US-02, US-05 |
| P3 Module small multiples (8) | time, 52 weeks, same range per panel | module score 0 to 100, one shared scale | line in the module's P2 hue; dashed line when the module holds a placeholder input; arrow from 4-week and 12-week change; stance marker; 40 to 60 ribbon "D3 default, not decided" | `agg_module.module_score`, stance value, `module_confidence`; `dim_series.module_id`; `fact_score` | US-10, US-11, US-08 |
| P4 Divergence and dispersion strip | left: the 8 modules; right: time | left: module score minus budget (now and 4 weeks ago); right: cross-module dispersion and confidence | module hue (as P2); text list of contradictions without severity colors | `agg_module.module_score`, `agg_regime.risk_budget_0_100`, `confidence_0_100`; `log_contradiction.details_json` | US-03, US-06, US-02 |
| P5 22-series heat strip | time, 52 weeks default, 260 on zoom | 22 series grouped by module | score 0 to 100 on a continuous diverging scale centered at 50; 45-degree hatch plus "[PLACEHOLDER]" on frozen rows; tick marks for alerts; row drill-down shows value and score | `fact_score` (score, `confidence_0_100`); `fact_weekly` value; `fact_observation.vintage_id` | US-07, US-08, US-09, US-28 |
| P6 Research and watch lane | time, same axis as P2 | lanes: e-mail, document, watch item, action item, alert; module rows when a module link exists, else "no module" or "unmapped" | marker shape per item type (not score colors); filled = current status OPEN; age as bar length | frontmatter `received_at`; `*.json` `created_at`; `.ingested/*.receipt.json` `ingested_at`; `.register.receipt.json` `registered_at`; register `items[]` (`created_at`, `item_class`, `status`, `linked_claim_ids`, `instrument_or_topic`); `events.observed_at`, `family`, `symbol` | US-14, US-15, US-19, US-20, US-24, US-28, US-29 |
| P7 Data-trust strip | left: the 22 series; right: time (one cell per week) | left: weeks since last real observation; right: one run-status row | placeholder = 45-degree hatch; stale = outline; run status OK = solid, DEGRADED = hatched, no run = empty | `fact_observation.obs_date`, `vintage_id`; `run_log.as_of_date`, `stage`, `status` | US-25, US-26, US-08 |
| P8 Week replay selector | time, one tick per week in `fact_score` | none (selector) | selected week highlighted; week without an aggregate row drawn hollow and labelled "recomputed" | `fact_score.as_of_date`; `agg_regime.as_of_date`; snapshot folder names | US-23, US-24 |

## 5. Owner questions

Each question takes one line.

| # | Question | Unblocks |
|---|---|---|
| Q1 | Do you accept 40 and 60 as the sound/neutral/bad cut points for modules and inputs (D3)? | US-13; band shading on P2 and P3 |
| Q2 | Do you confirm time horizontal and score vertical (D5)? | Promotion of the Slice 1 prototype into the weekly report |
| Q3 | When a research item arrives, do you pick its module and outcome category by hand, or may code propose both for you to confirm? | US-16, US-17, US-22 |
| Q4 | Do you close a watch item by hand with a date, and what counts as "resolved" for you? | US-21, US-22 |
| Q5 | Do the playbook rules annotate the module tilts without changing them (D2 default)? | US-30, US-31 |

## Failure guards

- Do not present Slice 1 as a finished report. [05-decisions.md](../dashboard/05-decisions.md) says "Do not build a view before D5 and D3 are answered"; the prototype runs under the D5 default, labels bands "D3 default, not decided" and stays a prototype until Q1 and Q2 are answered.
- Do not read "11 weeks" as the history. `agg_*` hold 11 weeks; `fact_score` holds up to 2,971 (inventory Bottom line).
- Do not claim alert coverage. The Postgres `events` table was not queried (inventory Failure guards); G1 decides whether US-28 and US-29 stay in Slice 1.
- Do not label a past week's item "open then". Only the latest status is stored until US-21 exists.
- Do not infer a research-to-series link from `instrument_or_topic`. It is free text, except the sector of ACTION items.
- Do not copy e-mail subjects, senders, document titles, holdings or amounts into any story, panel or export. The repository is public.
- Do not add a button, ticket or signal that sends an order. IPOS only informs; the owner trades by hand.
- Do not draw red-amber-green or give a module its own vertical scale (DD-02; [03-views-and-axes.md](../dashboard/03-views-and-axes.md) Failure guards).
- The contribution formula and the exact `fact_score` score column name come from the build, not from this file; confirm them against `ipos/` before drawing.
