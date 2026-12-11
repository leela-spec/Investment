# Machine C build inventory, 2026-12-11 (read-only; for build planning)

Bottom line: The owner page marks 11 slots BUILD (49 of 90 landings) plus 14 missing feeds, and it is a mock-up built once from 18 demo records (8 expired, 10 undated, 0 active). The weekly run reads none of it. The shortest path to operator-visible value is: loader for a git-ignored record folder (S1) -> `P_HIGHLIGHT` display block (R1) -> weekly extraction (I2) fed by working intake (I1). Typed register fields, feeds and scorecard come after. Verification marks: `[V]` = line opened or command run 2026-12-11; `[none]` = no code exists (`grep -rn "highlight_type\|P_HIGHLIGHT\|highlights\.json" ipos scripts tests configs` = 0 hits).

Sources: page `data/private/machine-c/orchestration/machine-c-runs/runs-out/AGG/research_flow.html` and `aggregate.json` (both git-ignored), `orchestration/machine-c-runs/CONTRACT.md`, `docs/machine-c/reality-audit-2026-12-11.md`, `HANDOVER_MACHINE_C_CONTINUATION_2026-12-11.md` sections 4-9.

## A. How the page classifies things

Words used: `EXISTS` (slot exists in code; NOT "the record is loaded": audit C1), `UNUSED` (container exists, no reader), `BUILD` (needs building), `FEED MISSING` (number the code cannot resolve), `EXPIRED` / `NO EXPIRY DATE` (record vs ingest date 2026-12-10), `CONFLICT` (sources disagree on direction), `(proposed)` (mock-up view), "block not built" (in 12 landing tooltips, all `P_HIGHLIGHT`).

| Class | Count | Command (python `-I` over `aggregate.json`, or grep) |
|---|---|---|
| Landings EXISTS / UNUSED / BUILD | 38 / 3 / 49 (total 90) | `counts.landings_by_status` |
| Slot registry (23 slots) | 10 EXISTS, 7 BUILD, 1 UNUSED, 5 compound (A7 mechanism+helper, B3 text only, B6 BUILD+policy, B7 label only, B8 BUILD not recommended) | `collections.Counter(s['status_today'] for s in d['slots'].values())` |
| Slots needing a build (landings carry BUILD) | 11 (A3, P_HIGHLIGHT, A10, A7, A2, A4, A6, A9, B5, B8, P_CONTRA) | `len(d['missing']['build_slots'])` |
| Missing feeds / data | 14 concepts (`FEED MISSING` occurs 20 times in page) | `len(d['missing']['feeds'])`; `grep -o "FEED MISSING" research_flow.html \| wc -l` |
| Resolved numbers | 26 resolved, 14 FEED MISSING (of 40) | `d['resolved_numbers']` status counter |
| Records | 18 (R1 5, R2 7, R3 6); quotes verified 18/18; expiry 8 expired / 10 no date / 0 active | `counts` |
| Owner decisions | 20 distinct on 28 landings | `counts.owner_decisions_distinct` |
| Matrix cells on page | BUILD 79, EXISTS 68, UNUSED 6 (css `st-*`, includes cells shown twice) | `grep -o "st-BUILD" ... \| wc -l` |
| "proposed" views | 2 headed "(proposed)": dashboard (9 blocks in 3 groups), Machine B today vs proposed (9 rows) | headings of the html |

## B. NOT-BUILT items

Size: S = under a day, one file; M = 1-3 days, 2-4 files plus tests; L = needs a feed or owner choice plus new module. "Dec" = owner decision id from handover section 8 (D1/E8R = Machine A owner-sheet ids in `docs/machine-a/operator/04-owner-decisions.md`).

### B1. Intake (arrival)

| Id | Operator sees when it works | Reuse (verified) | Missing | Blocked by | Feed | Size |
|---|---|---|---|---|---|---|
| I1 intake delivers new mail | New files in `data/inbox/research/` each week; register/Watch count rises | `scripts/fetch_research_emails.py:325` SUBJECT-only IMAP search [V]; `:562` 7-day default [V]; weekly-issue PDF text `:208-246` (uncommitted) [V]; 30-min task logs 548 matches, 0 new | Owner mailbox check (newsletter still sent? subject?); widen search; enforce `configs/research_sources.yaml` (`approved_senders`/`approved_topics` unused); optional one-time `--all` backfill (network; owner launches) | Q9, Q10, Q11 (spec); owner action | none | S-M |
| I2 recurring extraction (LLM -> typed records, code checks) | New records appear on the page/report without a hand edit | quote check: `ipos/evidence/claims.py:71 verify_quote_grounding` [V] (segments), `ipos/evidence/document_adapter.py:49 verify_pdf_quote` [V], `orchestration/machine-c-runs/runs-out/RUN-04/verify_quotes.py` [V] and `AGG/aggregate.py:250 verify` [V] (markdown line locator); prompts `orchestration/machine-c-runs/R1.prompt.md`..`R3.prompt.md`; launcher `Start-Wave.ps1` | A prompt per source kind (mail, article, transcript), a runner the owner starts (Goose does not start from the desktop session), a verifier gate that rejects records with unverified quotes, git-ignored output folder; numbers resolved by code only | Q10 source list; owner launches runs; S1 | none | M-L |
| I3 sources never read by code | Articles/transcripts in `Sources/` (13 of 23 never read) show up as records | `ipos/evidence/ingest.py:124 _load_transcript_segments` [V]; `ipos/etl/karakeep.py:220` retired on paper | Owner list of which sources count; file-type routing (md, transcript JSON, PDF) | Q10 | none | M (inside I2) |

### B2. Record store and loader

| Id | Operator sees | Reuse | Missing | Blocked by | Feed | Size |
|---|---|---|---|---|---|---|
| S1 loader for `highlights.json` folder | Page/report refresh each week from latest records and latest snapshot | `AGG/aggregate.py` [V] hard-codes snapshot `2026-12-04` (`:16`) and TODAY `2026-12-10` (`:19`), reads R3 from the old path (fails until R3 is copied back); `AGG/build_page.py` [V] (500 lines, reads only `aggregate.json`) | Arguments for records folder, snapshot date, today; move out of `orchestration/` into `ipos/` or `scripts/` with a test; fail loudly on missing folder | none ("no date stated" needs no decision) | snapshot | S-M |
| S2 A3 typed claim fields on the register item | Item shows direction, horizon, magnitude, expiry in the report table | `ipos/evidence/schemas.py:59-71 WatchItem` [V] (no such fields); writers `ipos/evidence/register.py:109-110` [V], `ingest.py:265-266` [V]; Machine A spec `docs/machine-a/operator/03-research-tracking-spec.md` F1-F10 (module, series, outcome, life cycle; does NOT list direction/horizon/magnitude) | Optional fields, upsert guard (silent reset on damaged file `register.py:43-56` [V]), writers updated, tests. Alternative: keep typed records only in S1 and link by id (smaller; decide first) | Dec 1; one session owns `register.py`/`schemas.py` (shared with Machine A Slice 1) | none | M |
| S3 expiry marking | EXPIRED label on old notes in report panel; gate 4 count stops counting dead alerts | `register.py:151 transition_status` [V], no production caller (`grep -rn transition_status ipos scripts` = only its def) | A caller that sets EXPIRED from `expires_at`; display of EXPIRED | Dec 1, 10, 12 | none | S-M |
| S4 stale-note cleanup (no code) | Next weekly panel lists only true items (7 notes: 2 year-old ideas, 4 demo/test, 1 empty) | `data/action_watch_register.json` (tracked on purpose, `.gitignore:5`) | Owner closes/archives | Dec 12, Q13 | none | S |

### B3. Machine A slots

| Id | Operator sees | Reuse | Missing | Blocked by | Feed | Size |
|---|---|---|---|---|---|---|
| A1 threshold reader (3 landings) | "Level 4.74 on 10y yield: reached / not reached" | fields `schemas.py:70-71` [V]; only writers exist (`email_adapter.py:258` [V] puts a stop price there, wrong meaning) | Reader comparing `target_threshold` to snapshot indicator; separate meaning from stop prices | Dec 8; S2 | DGS10 active; DGS30 candidate `configs/registry_120.yaml:357` [V] | M |
| A2 market-implied rate series (4 records) | "Market shows" row filled: 2y yield beside policy rate | candidate `configs/registry_120.yaml:291 DGS2` [V]; reachable per `docs/machine-a/input-availability.md:61`; SOFR candidate `:445` [V]; active registry has DFF, DGS10, T10Y2Y, T10Y3M only | Activate series in registry (change to weekly run), fresh DFF (frozen placeholder), ECB rate | Machine A D1, E8R | 2-year yield, fresh policy rate, ECB rate | M-L |
| A4 labelled scenario beside stance (3 records) | Line "Source view: rates up / IPOS duration stance -0.44" | stance read `ipos/export/snapshot.py:177,185` [V] | Overlay input and display, never replacing stance | Dec 2, 14 | none | S-M (inside R1) |
| A6 confidence adjustment (1 record) | Macro confidence lowered while a sourced view disagrees | `ipos/transforms/run.py:203 _confidence` [V] (staleness + stability only) | Rule, cap, expiry | Dec 9 | GrowthRisk score | M |
| A7 register helper for contradictions (5 records) | Contradictions panel bullet "source says X, IPOS computes Y" | `ipos/aggregate/contradictions.py:31 _ALLOWED_FUNCS` [V] (10 helpers, none read register); precedent EQ_vs_RATES | Helper reading register/records; yaml rules in `configs/contradictions.yaml` | Dec 6, 11, 19, 20; S1/S2 | stance values | M |
| A9 calendar dates (1 record + "next event" row) | Next FOMC/ECB, named events in Events panel and highlight block | `configs/calendar.yaml:35-38` [V] FOMC list ends 2026-12-09; `ipos/export/snapshot.py:393 events_for` [V]; no earnings entries | Owner-supplied dates (agent never invents) | Dec 13 | dates only | S |
| A10 scorecard for source claims (9 records) | "Source claim X: hit/miss/not scoreable at expiry" | `ipos/forecast.py:91 record()` [V] fed only by IPOS tilts; `:19-24` mechanical-resolution rule | Writer for source claims, baseline price at said_on, horizon, resolver | Dec 1, 3, 5; A3 | price history at source date, single-name prices, horizon | L |

### B4. Machine B slots (stays out of next sprint per handover 7.2)

| Id | Operator sees | Reuse | Missing | Blocked by | Feed | Size |
|---|---|---|---|---|---|---|
| B5 dated gate on adds for named sector | "Adds paused until earnings date" | `ipos/portfolio/decision.py:177-206` [V] (`allow_adds` is one global boolean) | Per-sector gate, date source | Dec 18; Machine B OD-2 | earnings dates | M |
| B6 sector view to instrument target | none lands today | `action_matrix.py:195-198` [V] reads label only | Policy first | Machine B OD-2 | none | L |
| B8 research reference on ticket | Research text on a staged ticket | `ipos/portfolio/order_staging.py:44` [V] `OrderTicket` | none; handover says not recommended (tickets stay information only) | Dec 7 | none | S (do not build) |
| B2/B3/B7 wiring (EXISTS) | Only if owner files a view as OPEN ACTION; sign problem on bullish ideas (x0.80) | `decision.py:147-161,213-218,269-295,352-356` [V]; `action_matrix.py:198,256` [V] | Nothing to build; policy answers only | Dec 4, 15, 16, 17 | none | none |

### B5. Weekly report

| Id | Operator sees | Reuse | Missing | Blocked by | Feed | Size |
|---|---|---|---|---|---|---|
| R1 `P_HIGHLIGHT` block | Per record: source expects / market shows / IPOS computes / next event, expired greyed, `FEED MISSING` visible | Template neighbour `ipos/report/html.py:748` [V] (register panel); markdown twin `ipos/export/report.py:143-153` [V]; layout and numbers logic `AGG/build_page.py` + `aggregate.py dash_block` (`:547`) [V]; tests `tests/test_report_html.py` | Block in BOTH html and md templates, snapshot key `highlights`, S1 output wired into snapshot build near `snapshot.py:430-441` [V] | S1; layout approval; Dec 2, 14 for the "IPOS computes beside scenario" row | none for v0 | M |
| R2 `P_CONTRA` bullet | See A7 | `html.py:402` [V] | via A7 | A7 | - | in A7 |
| R3 `P_EVENTS` next event row | See A9 | report.md lines 226-231 (per audit) | via A9 | Dec 13 | - | in A9 |
| R4 `P_INDIC` per-series observation date | "Value as of" per indicator | `html.py:790` [V] | Observation date in snapshot (carries only a stale flag) | none | per-series date | S-M |

### B6. Owner page views (the page itself)

| Id | What | Status | Size |
|---|---|---|---|
| V1 page regenerated weekly | `research_flow.html` rebuilt by a scheduled step from latest records and snapshot | not scheduled; generator hard-coded (see S1) | S after S1 |
| V2 page promoted into repo-tracked code | `aggregate.py`/`build_page.py` sit under `orchestration/` and read private paths | fine as owner tool; no change needed if S1 parametrises | S |

## C. The "proposed" visualizations

| View | Shows | Numbers |
|---|---|---|
| Dashboard group 1: Policy-rate path (R1-H1, R2-H3, R3-H1, R3-H2, R3-H3) | 5 source views side by side (up 1, neutral 1, down 2, relative 1) marked CONFLICT; source expects / market data / IPOS computes / next event | Real: DFF 4.499 (flagged stale, one of 9 frozen placeholders), stance vector (duration -0.4401, usd -0.1795), module scores from `snapshots/2026-12-04/snapshot.json`, FOMC list from `configs/calendar.yaml`; sign-check by `aggregate.py` code; rows "market-implied path", "ECB rate", "next meeting" are `FEED MISSING`. Layout is mock-up. |
| Dashboard group 2: Long yields and curve (R1-H2, R2-H1, R2-H2) | rising yields vs flattening-curve recession signal, CONFLICT | Real: DGS10, T10Y2Y, GrowthRisk, RatesLiquidity; DGS30 `FEED MISSING` |
| Dashboard group 3: Dated risk events (R2-H5) | Earnings date vs calendar | Real: calendar events; source date 2026-08-26 is 106 days expired; earnings entries 0 |
| Machine B today vs proposed (9 rows) | Per record: register gate, cluster tilt, what B2/B3/B7 does today, proposed build slots, owner decision | "Today" = real (gate ACTIVE_ALERTS, 2 open ACTION, 0 of 6 clusters with active item, regime SCALED, risk scaler 0.5, tilts e.g. 1.379, 0.981); "Proposed" = text only |
| Flow, landing matrix (18 x 21), ranked gaps, records list | Counts and statuses | Real counts from `landing.json`; statuses were written by the LLM route runs and recounted by the audit (equal); records list quotes re-verified 18/18 |
| `orchestration/machine-c-runs/runs-out/RUN-04/panel.html` (pilot, 5 records) | Earlier version of the dashboard block | Real numbers, pilot |

## D. Dependency order

Chain: (0) owner answers Dec 1 only if a default expiry is wanted; display can ship with "no date stated". 1. S1 loader (args for folder/snapshot/today). 2. R1 `P_HIGHLIGHT` v0 display-only from S1 records (works with FEED MISSING rows). 3. I1 intake check by owner, then I2 weekly extraction writing to S1's folder (without I1 nothing new arrives; with only I2, the 3 old mails/articles are re-extracted). 4. A9 owner dates (parallel, S). 5. S2+S3 (register fields, expiry) after Dec 1 and after one owner is named for `register.py`/`schemas.py`. 6. A2 feeds after Machine A D1/E8R; fills R1 "market shows". 7. A7 and A4 after S1/S2 and Dec 2, 6, 11, 14, 19, 20. 8. A10 after S2, a horizon and price history. 9. A1 reader after S2 and feed choice. 10. Machine B last (OD-2 first).

Shared code:
- `ipos/evidence/register.py` + `schemas.py`: S2, S3, A1, and Machine A Slice 1 (one owner).
- `configs/registry.yaml`/`registry_120.yaml`: A2 (DGS2), A1 (DGS30), A10 (price series), Machine A D1; one change set with one run review.
- `ipos/report/html.py` + `ipos/export/report.py`: R1, R2, R3 (always edit html and md together).
- `ipos/export/snapshot.py:430-441`: where S1 records enter the snapshot (R1), also A8/A11 path.
- `configs/calendar.yaml`: A9, R3, B5.
- `ipos/forecast.py`: A10 only.
- `AGG/aggregate.py` verify functions: I2 verifier and S1 (one quote-check implementation; `claims.py:71` already exists for transcripts).

## E. Ceremony: no visible operator output (cut or defer)

1. Landing matrix, flow diagram, "records with a working landing 16 of 18" metric: design artefacts; "16" does not mean loaded (audit C1). Keep as design page, drop from the build scope.
2. Slots already EXISTS with nothing to build: A8, A11, B9, P_DECISION, P_INDIC (display exists). Remove from plan.
3. B8 ticket reference (against the information-only rule), B6 (no record lands, needs Machine B OD-2), B5 (one record, Dec 18).
4. A6 confidence adjustment (1 record, changes numbers, Dec 9); A10 scorecard for 372-day-old claims (Dec 3): both wait until live records exist.
5. Feeds ranked 6, 8, 10-14 (one record each: semiconductor index, earnings dates, gold real yield, next meeting, nomination date, observation date). Feed 11 and 12 are covered by A9 owner dates.
6. Decisions that block no visible output: 4, 7, 9, 15, 16, 17, 18 (audit section D).
7. Owner-sheet chores: RULINGS/QUEUE/RUNLOG upkeep, Goose cost log, the 2 contract warnings (`R1-H3/P_CONTRA`, `R3-H2/A9` status mismatch), commit-scope step 0.
8. Spec questions Q1-Q13 and V0 questions beyond those needed for R1/A4: defer.
9. Data caveat for the whole page: all 18 records are demo (0 active). Value to the operator only starts when I1+I2 deliver a record whose date is in the future.
