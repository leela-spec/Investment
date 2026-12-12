# Independent validation of operator pages v3 (2026-12-12)

Scope: `data/exports/versions/v3/` (+ live start page `data/exports/index.html`, `versions/index.html`) against v2, `v3-plan-2026-12-12.md`, `operator-review-2026-12-12.md`, `design-research-2026-12-12.md`. Read-only; no code or data changed, nothing committed. Shots: `docs/dashboard/v3-validation-shots/` (small, 181 px phone / 616 px desktop captures from the 0.5 MB-limited pane).

**Method limits.** The pane refuses files over about 0.5 MB. Opened whole: start page, weekly_report (375 KB), machine_b (19 KB). Rendered from trimmed temp copies (head + CSS + one section; copies deleted afterwards): dashboard (P0 sections verdict, macro rows, sectors, research, holdings), research_flow, trace. Not rendered live: the Plotly panels P1-P12 (judged from text and JSON; page is still 5.6 MB). Numbers were checked with duckdb `read_only` (`agg_regime`, `agg_module`, `backfill_budget`, `backfill_module`, `backfill_series`, `fact_score`, `sector_weekly`, `cluster_weekly`), `research_markers.json`, `records/CANONICAL.json`, the canonical `highlights.json` files and `snapshots/2026-12-11/snapshot.json`.

## 1. Verdict per page (v3 vs v2)

| Page | Verdict | Why |
|---|---|---|
| start page `index.html` (new) | Better (was: no entry point) | One verdict line, four data ages, every page one click away, run stamp. Holdings age in red. One wrong cell: "newest research document 2 days" (section 5). |
| dashboard | Better | Verdict strip, bullet bars, grouped state changes, cluster heat table, rotation plot, holdings join, honest "1 source" chip, scorecard with n guard, sticky bar. Size 10.1 to 5.6 MB (still above the pane limit). Price scores in the macro rows mix two data bases (section 5, fix 1). |
| weekly_report | Better | Headline now -1.7 (44.5 to 42.8), regime 16 weeks, age warning at every ticket block, macro tilt and price trend side by side, no dead localhost link. Still has contradiction lines and no footer stamp (fixes 2 and 5). |
| machine_b_holdings_research | Same, slightly better | Holdings-age warning and an "unmapped lines" block added. "(single source, 1 source)" and NVIDIA target 0.0% unexplained are unchanged. |
| research_flow | Better | 153 records / 3 sources (matches dashboard), no `[aggregate.json ...]` labels (3,259 in v2, 0 now), test fixture named and not counted, 1.96 MB to 0.85 MB. Builder words remain ("landings", "need building", "slot"). |
| trace_markt_bericht | Same | Start-page link and run stamp added; still links to unfrozen `latest.html` and `machine-a/dashboard.html`; internal vocabulary ("manual stand-in", "FEED MISSING") unchanged. Fits at 390 px. |

## 2. Issue closure (I1 to I20)

| # | Status | Evidence |
|---|---|---|
| I1 | Closed | Report "What changed": `-1.7 pts, base 44.5 -> 42.8 (recomputed, like for like)`; bars "sum to -1.72"; notes the stored 12-04 snapshot (53.8) is not used. DB `backfill_budget`: 44.47 to 42.75. |
| I2 | Closed | Report decision-flow table has two columns, "Macro tilt (Machine B)" (TAILWIND/HEADWIND) and "Price trend (sector prices)" (e.g. Energy Unfavorable down), plus one sentence saying they can disagree. All six price-trend cells equal `cluster_weekly` and the dashboard. |
| I3 | Closed | Warning `holdings as of 2026-09-25 (77 days): ... check the broker before acting on any ticket below` above Decision Flow, Action Matrix, Riskfolio block, Order Tickets and on Machine B; dashboard banner "78 days old"; start page cell in red. Share counts and limit prices are still shown. |
| I4 | Partly | A "Reading note" now says BALANCED and a trim can coexist. The Tempus AI contradiction itself (BALANCED vs trim of 25 %) remains. |
| I5 | Closed | Report "unchanged for 16 weeks, since 2026-08-28" = dashboard = `backfill_budget` (08-21 UNCERTAIN, then 16 CHOPPY weeks). |
| I6 | Open | Text `Read-only; never a trade or rebalancing suggestion` still sits above the TRIM/BUY matrix and 17 tickets. |
| I7 | Open | Still `Active Research Alerts: 2` with every alert cell "-" and `ADDITIONS PERMITTED` on a 77-day-old portfolio. |
| I8 | Partly | Run stamps added on dashboard, research_flow, trace, start page. Report and Machine B have only "as of 2026-12-11" (no run time, no markers-file time). Date-mismatch banner kept (markers 12-12 vs report 12-11). |
| I9 | Closed | Chips read "1 source (Chartzeit Markt-Bericht 2...) · 45 markers · scores 51" in grey, text says one document is one voice; scorecard "3 scored: 3 right, 0 wrong; 91 pending (next 2026-12-27); 158 not scoreable. Hit rate not shown: n = 3". Caveat: the 3 "right" are 3 markers of one 2025-12-03 Eilmeldung on EUR/USD, so one call, not three. |
| I10 | Closed | `research_markers.json` `excluded` lists the fixture (7 records); 0 "fixture" markers; research_flow names it. Undated markers carry "(ingest date)" on the dashboard. |
| I11 | Closed | research_flow 153 / 3 sources = dashboard 153 / 3 = canonical 142 (agent) + 5 (R1) + 6 (R3). Residual: record-level "still active: 2" vs marker-level 190 active (different expiry rule, not explained). |
| I12 | Closed | Sector text states "favorable from +2, unfavorable from -2; a cluster is favorable from +1 and unfavorable from -1". |
| I13 | Partly | Sticky bar, plain P0 and area titles, ids in tooltips. Remain in lower panels: "P2/P5/P6/P8/P9/P11" in captions, "D3 default", "D5", "No real-data shadow found", raw `EquityRisk`, `RatesLiquidity` in the replay table and Plotly. |
| I14 | Partly | P0 uses 13 weeks everywhere; the Plotly area charts (P3) still say "12w -25.8" beside P0 "13 weeks -24.7" for the same module. |
| I15 | Partly | Dead `127.0.0.1` link gone; tables sit in scroll boxes (390 px: no page overflow; desktop 1010 vs 1004 px, 6 px). The 10-column Action Matrix, the 56 absolute `file:///` PDF links and the missing table of contents are unchanged. |
| I16 | Partly | Dashboard top says "1 stale" and the UMCSENT input row shows "stale, last observation 2026-10-01". The Economy and sentiment module row shows "oldest 2026-10-01" with an empty FLAGS cell. |
| I17 | Not checked | Plotly marker panel (P3) is not renderable in the pane; the row-level chips replace the dot lane in P0. |
| I18 | Partly | One state palette (#1f5a96 / #9a4a0a / grey) on dashboard, start page and report price-trend cells. The report still uses green TAILWIND pills, blue/red bars and yellow/green TRIM/BUY with no legend nearby. |
| I19 | Partly | 10.1 MB to 5.6 MB page + shared `plotly.min.js`; still refused by the pane (P0 alone is 2.9 MB of inline SVG). No 18 px overflow found at 390 px in the P0 sections. |
| I20 | Partly | "single source, 1 source" still repeated on Machine B; the em-dash/middle-dot encoding was not tested in other tools. |

Count: closed 8 (I1, I2, I3, I5, I9, I10, I11, I12); partly 9 (I4, I8, I13, I14, I15, I16, I18, I19, I20); open 2 (I6, I7); not checked 1 (I17).

## 3. Correctness (v3 vs sources, 2026-12-11)

| Page | Item | Page says | Source says | Result |
|---|---|---|---|---|
| dashboard | 8 module scores | 68 / 8 / 66 / 15 / 53 / 58 / 50 / 22 | `agg_module`: 68.0 / 7.7 / 65.8 / 15.4 / 53.2 / 57.5 / 50.1 / 22.0 (`backfill_module`: Commodities 68.7, FX 17.0) | match live table |
| dashboard | Base budget, 4w, 13w, 1w | 42.5; -7.1 (49.6); -24.2 (66.6); -2.0 | `agg_regime` 21.24 x2 = 42.48; `backfill_budget` 49.59 (11-13), 66.65 (09-11), 44.47 (12-04) | match (mixes live and backfill) |
| report | Base, 1w | 42.8; -1.7 (from 44.5) | `backfill_budget` 42.75; 44.47 | match; differs from dashboard 42.5 / -2.0 |
| report | Headline, confidence, regime age | 21.2, 84.3, 16 weeks | `agg_regime` 21.24 / 84.34; 16 CHOPPY weeks since 08-28 | match |
| dashboard / report | Cluster states | Healthcare Fav up, Energy Unf down, Crypto Unf down, Defense Unf, Tech Neu, Financials Neu | `cluster_weekly` 12-11 identical; Energy -1.0 (v2 said -1.1) | match |
| dashboard | Rotation level / 4w change | +3.3/+0.7, +0.7/-1.5, -0.9/-0.2, -1.0/-0.3, -1.3/+1.5, -3.8/-0.8 | `cluster_weekly` 12-11 vs 11-13 | match |
| dashboard | Sector states | 54: 19 / 18 / 17 | `sector_weekly` 12-11 19 / 18 / 17 (v2 said 51) | match |
| dashboard | State changes this week | 10 (6 sectors, 3 clusters, DFF) | `sector_weekly` 6 changed, `cluster_weekly` 3, DFF 57 to 36 | match |
| dashboard | Copper / EUR/USD input score | Copper 68, EUR/USD 19; chart panel "score 66.0" | `backfill_series` 67.9 / 18.6; `fact_score` (live) 66.0 / 15.4 | MISMATCH inside one page (two bases) |
| dashboard | FX module vs its inputs | module 15; inputs 15 and 19 | live module 15.4 (inputs avg 17.0 = backfill) | inconsistent row |
| dashboard vs report | Top movers | IG OAS -7.1, DFF 57 to 36 | snapshot `top_movers`: EURUSD -7.1, DFF -20.2 | differ by basis |
| markers | 252 markers, 153 records, 53 targets, 3 sources | as shown on dashboard, start page, research_flow | `research_markers.json` counts: 252 / 153 / 53 / 3 | match |
| markers | NVIDIA | 10 markers, 8 active, scores 62 (Machine B: 62.5) | file: 10 / 8 / 62.5 | match (rounding differs) |
| markers | Scorecard | 3 right, 91 pending, 158 not scoreable | `counts.by_outcome` same; sum 252 | match |
| research_flow | Records | 153; 295 gone | 142 + 5 + 6 from canonical `highlights.json`; R2 fixture 7 excluded | match |
| report | Tempus AI, breadth | 10,602 EUR, 26.3 %, TRIM -144; 45 % (10 of 22) | `snapshot.json` 10,602.0; 26.34; -144; 10 of 22 | match |
| **start page** | Newest research document | "2 days, said on 2026-12-10" | 2026-12-10 is the ingest date of The Elephant In The Room (`said_on` null, `date_basis` ingested_on, chart_date fallback in `index_page.research_facts`). Newest dated document: Chartzeit Markt-Bericht, said 2026-11-29 = 13 days old. | WRONG |

## 4. Acceptance

| Criterion | Result |
|---|---|
| Review correctness table matches sources | Pass except rows in section 3 marked mismatch/WRONG. |
| Same state, same word and colour on every page | Partly. Pass: regime CHOPPY, 2/3/3 macro areas, six cluster states, state palette. Fail: base budget 42.5 (dashboard) vs 42.8 (report; the report says it uses the history table "so this page matches the dashboard", which is not true); Copper 68 vs 66; holdings age 78 vs 77 days; warning threshold 14 days (dashboard, start) vs 30 days (report, Machine B). |
| Every page one click from start page and links back | Partly. All 7 start-page hrefs resolve; 0 broken hrefs in v3 pages (dashboard 826, report 75, research_flow 175, trace 341, machine_b 15). Back link `../../index.html` is right only inside `versions/v3/`. The live `latest.html` and `verify_b/machine_b_holdings_research.html`, which the start page links, carry the same relative path and it resolves to `data/index.html`, which does not exist: 2 of 5 pages are a dead end. Dashboard live, research_flow and trace back links resolve. |
| v2 and v3 side by side in `versions/index.html` | Pass. Both rows, 11 page links plus back link, all resolve. |

## 5. Design top 8

| # | Item | Present | Works | Readable |
|---|---|---|---|---|
| 1 | Bullet bar in macro rows | Yes | Yes: 0-100 bar, 4w tick, 13w square, three steps of one hue | Yes at desktop; ticks are small, tiny at 390 px |
| 2 | Verdict strip | Yes | Yes: "2 favorable, 3 neutral and 3 unfavorable ... 21 of 100 ... 10 state changes" matches DB | Yes, first thing seen at 390 px after a long "How to read" |
| 3 | Changes as transitions | Yes, grouped (state changes, crossings, biggest moves) | Yes, matches DB; the "research alerts" group is absent | Long: 26 lines, none collapsed |
| 4 | Sector heat table by cluster | Yes | Yes (cluster header rows, state pill + word, RS) | Yes; no sort control (design said sortable) |
| 5 | Consensus chip with split, n, spread | Partly | Single-source branch only; the 2+ source dot strip, median and spread never render on real data (38 of 38 targets have 1 source) and were not exercised here | Chip text is truncated ("Markt-Bericht 2...") |
| 6 | Cluster rotation plot | Yes | Yes: benchmark, centre 0, quadrant words, ranking table, values match DB | Mostly; Technology and Financials labels overlap |
| 7 | Outcome scorecard with n guard | Yes | Yes, hit rate withheld at n = 3 | Yes |
| 8 | Holdings joined + sticky bar | Yes | Yes: 32 held names under 6 clusters with state pill and chip; bar anchors resolve (0 bad of 281) | Yes; bar wraps to 3 lines at 390 px |

## 6. Regressions vs v2

None of the "keep" items was lost. Kept: P0 row design (state word, 4w/13w, history, last obs), what-changed lists (restructured), summing contribution bars (report "sum to -1.72", dashboard P2), 0-100 scale text, quote + PDF page links (Machine B, report, research_flow "quote verified"), date-mismatch banner, expired and undated counted. "Information only" survives on dashboard, start page, research_flow, trace; the report and Machine B carry only "display only" (same as v2, not a v3 loss). New defects introduced by v3: dashboard and report disagree on base budget (v2 agreed at 42.8); the dashboard now mixes live module scores with backfill input scores; the start page research date is wrong.

## 7. Five-second test (v3)

- start: "CHOPPY, budget 21 of 100; holdings 78 days old, red." Passes.
- dashboard: verdict strip then regime/budget/forces tiles; at 390 px the long "How to read" paragraph pushes the verdict to the second screen. Passes at desktop.
- weekly_report: degraded-run banner, 21.2, CHOPPY, "-1.7 pts"; then 15,000 px, tables scroll in boxes. Passes.
- machine_b: holdings table with action and research cell; the 77-day warning is the first block. Passes.
- research_flow: "153 records from 3 sources; 143 land somewhere ... 151 need something built, 10 have no working landing" (builder framing, not operator). Fails for an operator.
- trace: stage cards "manual stand-in / worked", fine as a developer trace.

## 8. Remaining top 5 fixes (operator value)

1. One data basis per week on every page. Dashboard macro rows take module scores from `agg_module` (FX 15.4) and input scores from `backfill_series` (EUR/USD 18.6, Copper 67.9), while panel P9 shows live Copper 66.0 and the report shows base 42.8 vs the dashboard 42.5. Use `fact_score`/`agg_*` for the newest week or `backfill_*` for all, and correct the report's "matches the dashboard" sentence.
2. Report truth lines (I6, I7, I4): remove "never a trade or rebalancing suggestion" above TRIM/BUY, reconcile "Active Research Alerts: 2" with the empty alert cells, and block "ADDITIONS PERMITTED" while the portfolio is over 30 days old. Add a run stamp and an "information only; the owner trades by hand" footer to the report and Machine B.
3. Fix back links for the live copies (`latest.html`, `verify_b/...`): emit `index.html` relative to the output file, or link the start page to the `versions/v3/` copies.
4. Start page "newest research document": use `said_on` only; show "undated" for documents without it (today 2026-11-29, 13 days).
5. Consistency sweep: one holdings-age date and one threshold (14 vs 30 days; 77 vs 78), 12w to 13w in area charts, plain names in lower panels (P-codes, D3/D5, `EquityRisk`), amber flag in the module row for UMCSENT, and builder wording in research_flow ("landings", "need building").
