# Machine A audit, 2026-12-11 18:40 local (read-only; trusted code and data, not docs)

Ran: ls/stat on data/exports and logs; read-only duckdb queries on data/warehouse.duckdb (read_only=True); `docs/ipos-overview/check_freshness.py` (read-only, opens warehouse read_only); the detection query of the integrity note; `git apply --check` on 4 patches (no write); pytest on the 5 Machine A test files. NOT run: dashboard generator (not needed), scheduler query (denied by the permission layer, so the registered task is unverified). `find data/archive -newer dashboard.html` before and after pytest: empty (no recontamination).

## A. What the operator can open RIGHT NOW

| File | Modified | Shows | Real vs placeholder |
|---|---|---|---|
| `data/exports/snapshots/2026-12-04/report.md` and `data/exports/latest.html` (weekly report) | 2026-12-05 09:54 | scaled budget 26.9 (base 53.8 x CHOPPY 0.5), confidence 69.1, "What moved the budget", 8 module scores+tilts, stance vector, portfolio vs stance, action matrix, tickets, research register, top movers, indicators, "Degraded run: 9 stale" banner | 13/22 inputs real (obs to 2026-12-03/04); 9/22 frozen at obs_date 2026-07-17 (UMCSENT 2026-06-26), 147-168 days old. 3 of 8 modules (Credit, Fundamentals, Liquidity) rest only on frozen data. Banner says "9 stale" but not "frozen 5 months" nor which modules are placeholder-only |
| `data/exports/machine-a/dashboard.html` (8.4 MB, offline, 12 panels) | 2026-12-11 11:11 | P1 header, P2 budget over 240 weeks, P3 module small multiples, P4 divergence, P5 22-series heat strip, P6 research lane, P7 data trust, P8 week replay, P9 shadow rule hits, P10 placeholder effect, P11 index explorer, P12 correlations | Marks placeholders in every panel (P1: "Live 13/22, Placeholder 9/22; 3 of 8 modules placeholder-only"). 8 holiday weeks hatched. Latest week = stored/recomputed real+placeholder mix; shadow elements labelled "real FRED data (shadow, not used)". Footer says HEAD 2d64bf3 "uncommitted" (stale, see C5) |
| `data/exports/automation_status.json` | 2026-12-05 09:54 | `execution_status: OK` | WRONG: the same run's log says `status=DEGRADED` (`logs/scheduled/run_2026-12-05.log:2`). Fix is committed in `scripts/run_pipeline_automated.ps1` but not yet exercised |
| `docs/machine-a/operator/owner-decisions.html` | 2026-12-11 12:21 | 16 open decisions, reply template | n/a (decision sheet) |
| `docs/machine-a/operator/data-flow.html`, `critical-path/visuals/critical-path.html`, `overview.html`, `decision-d3-bands.html` | 12-11 11:43 / 11:44 / 12-10 15:29 / 12-10 16:43 | process pictures and band options | n/a |
| `data/exports/machine-a/history*/` CSVs (history 12-10 21:09, history_real 12-10 22:10, history_fixed 12-11 11:10) | see left | 240-week budget/module/series/regime history; real-data shadow; HVF shadow | history = stored mix; history_real = shadow only |

Evidence: `ls --time-style=long-iso`; `check_freshness.py` output "9 of 22 series stale" (UMCSENT 168 d, DFF/DTWEXBGS/HY_OAS/ICSA/IG_OAS/NFCI/WALCL/WRESBAL 147 d; 13 others 7-8 d); duckdb `max(obs_date)` per series (warehouse `fact_observation`) agrees; `fact_weekly` 2026-12-04 rows for the 9 carry obs_date 2026-07-17.
Spot checks: dashboard P1 base 53.8, scaled 26.9, 0.50 = `agg_regime` 26.924 / `budget_history.csv` last row 53.848 (module contributions + 50 sum to 53.848). Module scores in dashboard P8 equal `agg_module` for 6 of 8 modules exactly; Commodities and RatesLiquidity differ from a plain mean of series scores (71.44 vs 71.37; 28.0 vs 25.6), consistent with configured weights (not verified here).

## B. Chain table

| Link | Arrive | Dissect | Present | Feed B | Feed C | Feed weekly report |
|---|---|---|---|---|---|---|
| 13 live inputs (SPX NDX RUT DAX GOLD COPPER EURUSD US10Y_STOOQ VIXCLS WTI DGS10 T10Y2Y T10Y3M) | WORKING: Yahoo/Stooq/UST chains, `configs/registry.yaml`; archive files to 2026-12-04 (`data/archive/yahoo/SPX`); last fetch 2026-12-05 09:54 | WORKING: percentile scoring, 156w window | WORKING: report + dashboard | WORKING: B reads scaled budget `ipos/portfolio/decision.py:412`, `action_matrix.py:84`; snapshot `overall.risk_budget`=26.924 | MISSING: no research changes any A number (22 series read none) | WORKING |
| 9 FRED-only inputs (DFF DTWEXBGS HY_OAS ICSA IG_OAS NFCI UMCSENT WALCL WRESBAL) | BUILT-BROKEN: `ipos/etl/fred.py:24-26` raises without `FRED_API_KEY`; run replays seed file `data/archive/fred/<ID>/2026-07-24.parquet` (`ipos/etl/base.py:130-139`); no FRED fetch ever since 2026-07-17 data | WORKING arithmetic on frozen values | Shown but flagged: dashboard marks them; report only "9 stale" | contaminates B (51% of base weight is placeholder; B's scaled budget 26.9 vs shadow 23.2) | MISSING | WORKING (as stale banner) |
| Scoring -> 8 modules -> base budget -> regime scaler | n/a | WORKING: `agg_regime` 53.85*0.5; contributions sum to base (checked) | WORKING | WORKING | n/a | WORKING |
| Regime scaler 0.5 (CHOPPY) | n/a | WORKING but unreviewed; backtest shows no timing skill (handover E10) | WORKING | halves every target risk % (`action_matrix.py:84-90`) | n/a | WORKING |
| Seed contamination guard (HVF/ARF/ARQ) | 14 bad vintages still in `fact_observation` (detection query: 14 rows, run by me) | HVF patch `git apply --check` OK; ARF OK; weekly-history-step OK; qa-a3-draft.patch CORRUPT (line 19) | DESIGN-ONLY (nothing applied) | B's `AVG(value)` over all vintages (`returns.py:75-83`) still sees them | n/a | hatched weeks only in dashboard, not in weekly report |
| History layer (240 weeks) `ipos/history/build.py` | WORKING from warehouse; but only manual (4 commands); nothing in weekly run calls it (grep of `ipos.history` outside ipos/history, tests, docs: no hit) | WORKING; parity 7/11, 4 flagged | WORKING in dashboard only | MISSING | MISSING | MISSING (patch `weekly-history-step.patch` DESIGN-ONLY) |
| Dashboard `ipos/history/dashboard.py` | reads CSVs + warehouse + shadow db | WORKING; 113/113 tests pass (my run: `pytest` 5 files, all dots, 100%) | WORKING, local file, not refreshed by weekly run | MISSING | partly: P6 research lane | MISSING |
| Playbook rules (126) `ipos/advisor/rule_engine.py` | uses same 22 inputs | BUILT-BROKEN as input to budget: not called by weekly run; 37 evaluable (rule-map) | shadow only: dashboard P9 | MISSING | MISSING | MISSING |
| Real-data shadow (9 series from FRED public CSV) | WORKING once (2026-12-10 download in `data/exports/machine-a/fred-public/2026-12-10`) | WORKING (`history_real/`) | P10, P1 last line | MISSING (not used) | n/a | MISSING |
| Research items (register, e-mail poller) | WORKING: poller ran 2026-12-11 17:30, ok, 0 new (`data/exports/email_fetch_status.json`) | counts only (`ipos/history/research.py`) | dashboard P6; weekly report "Active Research Theses" | MISSING for numbers | DESIGN-ONLY: Machine C landings A1-A10, 35 of 52 need building (handover "Inputs from Machine C") | WORKING (register table in report) |
| Weekly scheduler | Last runs: 10-03, 10-24, 10-31, 11-07, 11-14, 11-21, 12-05 (logs); no log for 10-10, 10-17, 11-28 weeks; start times 07:53-13:43, not 06:00 (catch-up after power-on); registered task itself UNVERIFIED (query denied) | | | | | |

## C. Claims that do NOT hold

1. Handover `HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md:20,60` and section 9 row 10: "nothing from the sprint is committed; ipos/history untracked". False: commit `56ab8da` (2026-12-11 12:27, 117 files, ipos/history 3,579 lines, five tests, docs, MA-runs) is on local `main`, ahead of origin by 1, not pushed (`git status -sb`: ahead 1; `git ls-files ipos/history`). Only 4 Machine A-related files are still modified (F).
2. `PROJECT_STATE.md:38`: "keyless sources (DBnomics/US Treasury) so live runs need no FRED key ... synthetic-leak purged ... no single-sourced critical series". Code says opposite: `configs/registry.yaml:13-15` DBnomics legs removed; 9 FRED-only series (`registry.yaml:32`, chains at T10Y2Y..WRESBAL); `ipos/etl/fred.py:24-26`. PROJECT_STATE.md:17 itself says the purge claim is untrue for 9 inputs; the old table row was left in.
3. `data/exports/automation_status.json` reads OK while `logs/scheduled/run_2026-12-05.log:2` reads DEGRADED (handover admits it; confirmed).
4. Decision sheet `04-owner-decisions.md:94` "Friday run on 2026-12-11" and handover "2026-12-11 run": the scheduler is Saturday (`scripts/register_scheduler.ps1:4-5,90`); the run for as-of 2026-12-11 happens 2026-12-12 or later. Nominal 06:00; real runs start 07:53-13:43. Not a code error, but "due 06:00" is not what happens.
5. Dashboard footer: "repository HEAD 2d64bf3, built from working tree (uncommitted)" vs HEAD now `56ab8da`. Cosmetic.
6. Handover section 8 / PROJECT_STATE: "9 of 22 inputs ... placeholders ... DD-05: not a blocker" while the weekly report only says "9 stale" (report.md:12); nothing tells the operator that 3 of 8 modules have no live input. The dashboard does (P1), the weekly report does not.
7. The two OPEN ACTION register items are dated 2025-11-27 and 2025-12-03 (`data/action_watch_register.json` created_at; read with python, content not copied): 12 months old, still OPEN, shown in the weekly report and counted as "Research items open 7" in dashboard P1. No expiry rule exists (Machine C decision 1 open).
8. Handover section 3 step 1 `check_freshness.py` prints broker input file names; do not paste its output into any public doc (it also says "Weekly run last: status=OK", the wrong status).
9. Holds: 14 bad vintages (my detection query = 14 rows, same ids), 22 seed files (`ls data/archive/*/*/2026-07-24.parquet` = 22), 7/11 parity (`history/manifest.json`), 113 tests pass, the four patches except qa-a3 apply cleanly, warehouse mtime 2026-12-05 (no run since).

## D. Owner decisions that block a VISIBLE output

| Id | Unblocks |
|---|---|
| E8R (key route a, or b no-key fallback) | the only way the 9 frozen inputs become real: budget 26.9 -> about 23.2, Credit 47.4 -> 13.5 in weekly report and dashboard. Highest visible value |
| HVF | corrects 8 history weeks and the latest base budget 53.85 -> 51.75 in report and dashboard; removes hatch |
| D3 (bands) + D5 + D4 | per-module blocks with bands in the weekly report (E3) and promoting the dashboard (E6) |
| MAP then D2, D1, D6 | rules module / playbook view in the report (E5, E7, E9) |
| PH, HZ | final form of dashboard panels P2 to P4 |
| Machine C decision 1 (expiry rule) | stale ACTION items leaving the report/open count |
Process-only (ignore): ARF, ARQ (invisible; prevent future seed storage), HIST, Q3, Q4, MAP-as-acceptance.

## E. Next steps ranked by operator value

1. Connect real data for the 9: owner sets `FRED_API_KEY` in the environment the scheduled task sees (S, ~10 min; unknown whether scheduler sees it, so verify via next run log). Visible: weekly report and dashboard stop showing 147-day-old data. Needs owner; or E8R=b then agent codes a no-key fallback in `ipos/etl/fred.py` (M, changes weekly run).
2. After the next weekly run (Saturday): agent runs `check_freshness.py`, detection query, reads status file (S, agent). Visible: confirms DEGRADED status fix; tells whether new seed vintages appeared.
3. Apply HVF patch (S, agent, needs owner "apply" word; before 2026-12-18 run). Visible: corrected history and budget; includes rebuilding history+dashboard (4 commands, S).
4. Make the weekly report say the truth about placeholders: add one line "3 modules (Credit, Fundamentals, Liquidity) rest on data frozen since 2026-07-17" to the Degraded banner in `ipos/report` (S, agent; changes report text, not numbers; needs owner nod). Visible immediately, no decision needed beyond approval.
5. Auto-refresh the dashboard weekly: apply `weekly-history-step.patch` (S-M, agent, after item 2; owner agreement) so `dashboard.html` is no longer frozen at 2026-12-04 when the Saturday run adds a week. Needs a normal run to test.
6. A3 weekly copy of HY_OAS/IG_OAS public CSVs (S, agent script or owner; no key needed) before the 3-year window drops weeks; until E8 is live this is the only way to keep history.
7. Owner replies D3/D5/D4 in one message, then E3 per-module report blocks with bands and module history (M-L, agent). Visible: trend and band reading per module in the weekly report. Also expire/close the two year-old ACTION items (owner call; S).

## F. Uncommitted Machine A work and public-repo safety

`git status --short` Machine A-related: `M HANDOVER_MACHINE_A_CONTINUATION_2026-12-11.md` (4 path edits of spec.md and aggregate.json into data/private; no private values), `M AGENTS.md` (+2 lines: pointers to B and C handovers, text read via `git diff`; no values seen), `M PROJECT_STATE.md` (+2 lines B and C status, no values seen), `M docs/machine-a/operator/03-research-tracking-spec.md` (path edit only). Everything else untracked/modified belongs to Machines B, C, chart-alerts, spec-review, email adapter. Committed-but-unpushed `56ab8da`: targeted grep for WKN/IBAN/e-mail address/source names/broker names across ipos/history, docs/machine-a, orchestration/machine-a-runs, Machine A tests found only schema-level mentions and fake test values (`WKN: ZZ9999`, `WKN: 123`); the MA-16 privacy hits at `test_machine_a_research_history.py:175,178` were fixed. No unsafe Machine A content found; I did not review all 117 files line by line.
Already PUBLIC (origin/main) and not Machine A: `data/action_watch_register.json` is tracked (commit 6a9e712) and contains third-party newsletter order recommendations with a WKN, instrument names and prices; `tests/test_email_adapter.py` holds a real WKN (`git grep -l FC015B origin/main` hits both); `PROJECT_STATE.md:46,50-52` and `AGENTS.md:18` name a mail provider/research source (MA-16 report). This is Machine B's OD-1; pushing `56ab8da` does not add to it, but the owner should decide before the next push.
Do not push without the owner: `56ab8da` is local only.
