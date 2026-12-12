# Operator review of the frozen v2 pages (2026-12-12)

Scope: `data/exports/versions/v2/` (dashboard, weekly_report, machine_b_holdings_research, research_flow, trace_markt_bericht). Read-only; no code or data changed. Screenshots: `docs/dashboard/review-shots/`.

**Method limits (read first).**
- The built-in browser refuses every file over roughly 0.5 MB. Only `weekly_report.html` (366 KB) and `machine_b_holdings_research.html` (16 KB) opened directly.
- Dashboard: I rendered a trimmed temporary copy (head and P0 only, no Plotly; deleted afterwards) at desktop and phone width. Panels P1..P12 are drawn by Plotly from embedded JSON and were NOT viewed live. They are judged from `docs/machine-a/screenshots/` (older, "prototype" title) and `ipos/history/dashboard.py`.
- `research_flow` and `trace_markt_bericht` were judged from extracted text and CSS only (not rendered).
- `warehouse.duckdb` was read read-only. The pipeline re-ran 2026-12-12 08:31-08:45, AFTER the v2 freeze, so some values legitimately differ ("drift" in section 3).

## 1. Summary table

| Page | 5-second verdict | Top 3 issues | Keep |
|---|---|---|---|
| dashboard (P0) | Clear: CHOPPY, budget 21.4 of 100, 2 favorable / 3 neutral / 3 unfavorable modules, 19/17/15 sectors. | (1) No link to or from any other page. (2) Same clusters coloured opposite to the report (I2). (3) Jargon: "P0..P12", "Slice 1 under the D5 default", "real-data shadow", "Bands are not decided". | State word + 4w/13w direction + history line per row; "how to read" line; budget card with "what drove it"; "What changed this week". |
| weekly_report | Top block is clear (budget, confidence, regime, diff, movers); then 14,600 px of tables, no menu. | (1) Headline "-11.1 pts, base 53.8 -> 42.8" is not like-for-like (I1). (2) 17 broker tickets and TRIM 25% of Tempus AI rest on a 77-day-old portfolio; warning is far above (I3). (3) Tables overflow: 1321 px at desktop, 1252 px at a 390 px phone. | Degraded-run banner, "What changed", contribution bars that sum, plain-words section intros, quote + page link on research notes, expired/undated counted not hidden. |
| machine_b_holdings_research | Clear: holdings, action, research cell. | (1) 30 of 32 rows say "no research". (2) No age of the portfolio (77 days). (3) "single source, 1 source" says it twice; NVIDIA HOLD with target 0.0% unexplained. | "markers 12-12 vs report 12-11" banner; "held per research, not in matrix" block. |
| research_flow | Not an operator page; a builder's audit (landings, slots, EXISTS/BUILD). | (1) Visible JSON paths like `[aggregate.json.counts.records_total]` after nearly every number. (2) 295 records / 6 sources vs 160 / 4 elsewhere (I11). (3) "landing", "slot", "BUILD" are internal words. | "295 of 295 quotes verified"; "information only, owner trades by hand". |
| trace_markt_bericht | Per-document audit; fine as developer trace, not weekly reading. | (1) Links to unfrozen `file:///` paths (`latest.html`, `machine-a/dashboard.html`). (2) No @media / dark-mode rules. (3) Internal vocabulary ("manual stand-in", "FEED MISSING"). | PDF page links; status legend worked / stand-in / broken / not built. |

## 2. Ranked issues

Severity: S1 wrong or misleading number/action; S2 hides meaning or trust; S3 readability; S4 polish.

| # | Sev | Page / element | Issue |
|---|---|---|---|
| I1 | S1 | weekly_report: "What changed" card, "Which modules moved the budget" bars | "RISK BUDGET -11.1 pts, base 53.8 -> 42.8" compares the stored 12-04 snapshot (53.85, older inputs) with a recomputed 12-11. Like-for-like (warehouse) it is 44.5 -> 42.8 = -1.7, which the dashboard shows. The bars sum to -11.10 and look rigorous. The re-run snapshot now says -2.0. Headline off by about 9 points. |
| I2 | S1 | dashboard P0 clusters vs report "Macro-to-Portfolio Decision Flow" | Opposite verdicts on the same six clusters. Dashboard: Energy, Defense, Crypto unfavorable; Healthcare favorable; Technology neutral. Report: Energy TAILWIND 1.43x, Defense TAILWIND 1.23x, Crypto NEUTRAL, Healthcare HEADWIND 0.79x, Technology HEADWIND 0.71x. Neither page says one is price trend and the other macro stance. |
| I3 | S1 | weekly_report Action Matrix and "Staged Broker Order Tickets" | "17 executable tickets, EUR 33,149 released, TRIM Tempus AI 144 shares" is built on a portfolio CSV 77 days old (`snapshot.portfolio.freshness.age_days = 77`). The warning appears only in "Portfolio vs. Stance". No age beside the tickets. |
| I4 | S1 | weekly_report "Riskfolio-Lib diagnostics" vs Action Matrix | Risk Status "BALANCED" for Tempus AI (risk contribution 30.5% vs parity target 5.0%) while the matrix trims it by 96%. |
| I5 | S2 | report vs dashboard, regime age | "CHOPPY unchanged for 11 weeks" vs "since 2026-08-28 (16 weeks)". Report counts snapshot rows (only 12 since 07-17, week 10-16 missing); backfill shows 08-21 was UNCERTAIN, so 16 is right. |
| I6 | S2 | weekly_report wording | "Portfolio vs. Stance ... never a trade or rebalancing suggestion" precedes TRIM/BUY, limit prices and share counts. |
| I7 | S2 | weekly_report gating line | "Active Research Alerts: 2" but every row's alert cell is "—"; snapshot gating says 0 active contradictions while the page lists 3 (1 HIGH) and still says "ADDITIONS PERMITTED". |
| I8 | S2 | all pages, provenance | No "computed at" stamp. The re-run changed 12-11 values after the freeze (FX 17.0 -> 15.4, base 42.8 -> 42.5, markers 211 -> 265). Report is "as of 12-11", markers "12-12" (banner warns; good). |
| I9 | S2 | dashboard "Where research is", consensus chips | Every row is "1 source". Chartzeit Markt-Bericht supplies 228 of 265 markers; analysts (S&P, Citi, Baird) are second-hand. "Consensus", "aligned" and "mean 62" overstate. Outcome column: 0 right / 0 wrong; the rest pending or not scoreable, so it shows nothing yet. |
| I10 | S2 | research sources | `implementation-runs/fixture-acceptance/.../markus-koch-tech-pressure.json` (13 markers) is a test-fixture path shown as a source beside real ones; 17 markers are undated and plotted at ingest date. |
| I11 | S2 | research_flow | 295 records / 6 sources / NVIDIA 20 records vs dashboard 160 / 4 / NVIDIA 12 markers (8 active). Both folders of the same PDF are counted (format v1 26, v2 269). |
| I12 | S2 | dashboard sector legend | Text says favorable from +2, unfavorable from -2; clusters are coloured on a different threshold (TECHNOLOGY_AI -0.88 neutral, ENERGY -1.0 unfavorable). Cluster rule not stated beside the chips. |
| I13 | S3 | dashboard titles | "Machine A: risk budget over time", "P0..P12" (P12 sits between P4 and P5), "Slice 1 under the D5 default", "D3 default, not decided", "real-data shadow", "backfilled", `ipos.sectors`. Raw names: RatesLiquidity, EquityRisk, VIXCLS, DTWEXBGS. |
| I14 | S3 | wording across pages | 13 weeks (P0) vs 12w (P3); "usable budget" vs "risk budget"; Favorable vs TAILWIND vs "aligned"; "EquityRisk" vs "Equity risk appetite". |
| I15 | S3 | weekly_report layout | Horizontal scroll at every width. Action Matrix has 10 columns and repeats one guidance sentence 15 times. No table of contents. Links: dead `http://127.0.0.1:3000/dashboard/preview/...` and absolute `file:///` PDF paths. |
| I16 | S3 | stale marking | Report banner flags UMCSENT; dashboard Fundamentals row shows only "oldest 2026-10-01", FLAGS column empty. |
| I17 | S3 | dashboard P3 markers (older screenshot) | Circles sit on the right edge of eight small charts, 3-4 overlap, numbers about 7 px; usable by hover only. |
| I18 | S3 | colour meaning | Green/amber/red mean state, marker value, change direction (budget bars) and action (TRIM yellow, BUY green). No legend near the report tables. |
| I19 | S3 | dashboard size | 10.1 MB single file (4.8 MB Plotly inline); will not open in some viewers; 18 px horizontal overflow at 390 px. |
| I20 | S4 | text | Machine B repeats "single source, 1 source"; em-dash and middle-dot titles show as "?" in some tools. |

## 3. Correctness check (read-only; DB = `data/warehouse.duckdb`)

| Page | Item | Page says | Source says | Result |
|---|---|---|---|---|
| dashboard | 8 module scores | 69 / 8 / 66 / 17 / 53 / 58 / 50 / 22 | backfill_module 12-11: 68.7 / 7.7 / 65.8 / 17.0 / 53.2 / 57.5 / 50.1 / 22.0 | match |
| dashboard | Base budget; 4w; 13w | 42.8; -6.8 (49.6 -> 42.8); -23.9 (66.6 -> 42.8) | backfill_budget: 42.75; 49.59 (11-13); 66.6 (09-11) | match |
| dashboard | Regime age | CHOPPY since 2026-08-28, 16 weeks | backfill_budget: 08-21 UNCERTAIN, then 16 CHOPPY weeks | match |
| dashboard | Weekly base change | -1.7 | backfill 44.47 -> 42.75 | match |
| dashboard | XLRE | neutral -> favorable, +2 | sector_weekly: 12-04 score 1 neutral; 12-11 score 2 favorable | match |
| dashboard | ENERGY cluster score | -1.1 | cluster_weekly -1.0 (prev -0.56) | mismatch -1.1 vs -1.0 (drift) |
| dashboard | Sector/industry states | 51: 19 fav / 17 neu / 15 unf | sector_weekly 12-11: 54: 19 / 18 / 17 | mismatch (market lines added after freeze, commit 3697d6b) |
| dashboard | Markers | 211, 160 records, 32 targets; EquityRisk 39 (38 active) | research_markers.json: 265, 160 records, 38 targets; EquityRisk 45/45 | records match; counts drift (file regenerated 12-12) |
| dashboard | NVIDIA | 12 markers, 8 active, mean 62 | file: 12, 8, 62.5 | match |
| weekly_report | Risk budget / confidence | 21.4 / 84.4 | agg_regime 12-11: 21.24 / 84.34; backfill scaled 21.38 | match within re-run drift |
| weekly_report | Base change | -11.1 (53.8 -> 42.8) | agg_regime 12-04 now 44.47 (old snapshot 53.85) | MISMATCH; like-for-like -1.7 (I1) |
| weekly_report | Regime age | 11 weeks | 16 consecutive CHOPPY weeks | MISMATCH (I5) |
| weekly_report | FX / Commodities | 17.0 / 68.7 | agg_module (re-run): 15.4 / 68.0; backfill_module 17.0 / 68.7 | tables disagree for the same date |
| weekly_report | Breadth, stale | 45% (10 of 22); UMCSENT | snapshot.json: 10 of 22 (45.45%); ["UMCSENT"] | match |
| weekly_report | Tempus AI row | 10,602 EUR, 26.3%, TRIM -144, delta -10,167 | snapshot action_matrix: 10,602; 26.34%; TRIM -144; -10,171 (budget 21.2 vs 21.4) | match within drift |
| weekly_report | Research counts | 165 + 30 + 16 = 211 | file: 190 + 58 + 17 = 265 | drift |
| machine_b | NVIDIA 8 notes 62.5; Nebius 7 / 58.6; Lumentum 1 / 50.0 | as shown | consensus[]: 62.5, 58.6, 50.0 (n 8, 7, 1) | match |
| machine_b | Tempus TRIM, Knaus BUY, NVIDIA HOLD 197 EUR | as shown | snapshot action_matrix.items (32 items) same actions | match |
| research_flow | Records / sources | 295 / 6 | canonical: 142 + 5 + 7 + 6 = 160 / 4 (highlights.json counts) | MISMATCH (double count) |
| trace | Records | 142 | `markt-bericht-agent/highlights.json`: 142 | match |

## 4. What works and must be kept

- Dashboard P0: one row per force with state word, number, 4w/13w direction, full-history line; "how to read" sentence; budget card that says why (Credit -2.8, FX -2.2). Do not redesign.
- P3 small multiples (52w/156w/all) with the 40-60 ribbon and today dot; P0 "What changed this week".
- Weekly report top block, contribution bars that sum, regime map and timeline, degraded-run banner, plain-words intro under every heading.
- Research: 0-100 scale defined once (100 = most favorable, 60+ favorable, 40- unfavorable), verbatim quote plus PDF page link, expiry dates, expired and undated notes counted not hidden, date-mismatch banner, "display only".
- "Information only; the owner trades by hand" on every page.

## 5. System view

- No entry point. The dashboard has 686 links, none to another page; the report links only to PDFs and one dead localhost URL; the trace links to `latest.html` and `machine-a/dashboard.html` (unfrozen). No page links back.
- Same state, different numbers or words: regime age (16 vs 11 weeks), cluster verdicts (I2), research records (160 / 295), stale flag (banner vs empty FLAGS), marker totals (211 / 265).
- Holding-level question ("is my sector favorable, how did it move, what does research say") needs three pages; none shows all three.

## 6. Ten proposals (operator value, small change first)

1. **One front page `index.html`** with links to the five pages, as-of date, run time and four numbers (regime, budget, stale count, portfolio age); a header bar with the same links on each page. Fixes the entry-point gap.
2. **Make "what changed" like-for-like.** Compute the weekly diff from the warehouse (as the dashboard does), not from the previous stored snapshot, or print "vs old run, inputs changed". Fixes I1, I5.
3. **Print portfolio age beside every holdings table and the tickets** ("portfolio file 77 days old"), red when over 14 days; hide share counts and limit prices then. Fixes I3.
4. **Name the two cluster verdicts**: "price trend" (dashboard) and "macro fit" (report), shown side by side in one six-row table. Fixes I2.
5. **Run stamp in every footer**: run id, pipeline time, markers-file time, table used. Fixes I8.
6. **Plain titles**: drop P0..P12, Slice 1, D5, D3, "real-data shadow" from headings (keep ids in the legend); show "Rates and liquidity" instead of RatesLiquidity. Fixes I13, I14.
7. **Honest research chip**: "one source (Chartzeit)" in grey until two independent sources agree; hide fixture sources; "outcome: nothing scoreable yet" instead of 0/0/pending. Fixes I9, I10.
8. **research_flow clean-up**: hide the `[aggregate.json...]` labels (tooltip only) and count canonical records only (160). Fixes I11.
9. **Phone and size**: scroll container around report tables, a 6-column Action Matrix (holding, action, current, target, research, why), dashboard loads Plotly from one shared file. Fixes I15, I19.
10. **Stale in colour**: an amber dot in the P0 FLAGS column when a module's oldest input exceeds its cadence (UMCSENT, monthly); the report banner links to that row. Fixes I16.
