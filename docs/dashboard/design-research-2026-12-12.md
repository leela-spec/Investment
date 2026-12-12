# Dashboard v3 design research (2026-12-12)

Scope: how strong tools make macro, sector and research information easy to read, and which small changes fit the IPOS operator dashboard. Evolve, do not overcorrect. Source numbers [n] are at the end. "Verified" means read on the page; "snippet" means seen in search results only.

## 1. What IPOS already concluded (do not repeat)

- `docs/machine-a/dashboard-research-memo-2026-12-10.md`: keep the two-stage equal-weight 0-100 score; show a decomposition timeline, 8 shared-axis small multiples and a 22-series heat strip; no red/amber/green, use a blue-slate-amber diverging scale centred on 50; hatch placeholders; one header strip (budget, regime, confidence, deltas, freshness); modelled on OFR FSI, Chicago Fed NFCI, FRED, OECD CLI. Its own text admits that Koyfin, TradingView, Bloomberg, Few and Tufte were NOT retrieved. This note closes that gap.
- `docs/machine-a/dashboard/index.md` and `03-views-and-axes.md`: purpose is "is the environment sound or bad, and why"; time horizontal, score vertical (D5); all modules share one 0-100 scale; direction next to level; placeholders always visible; V8 level-vs-momentum phase plot is the one view still a gap. Open: D3 bands (default 40/60), HZ horizon (1w vs 4-8w).
- `05_blueprint/research/2026-07-29_dashboard_visualization_audit.md`: position on a common scale is the robust encoding; show a value against its own history; static HTML over Streamlit.
- QMD: `qmd search "dashboard" -c ipos-former-architecture-notes -n 8` returned the E4/E6 critical-path files and the dashboard index (all read via the above). `qmd query "how to visualize macro regime ..."` timed out at 120 s and returned nothing; not relied on.
- Already built in `ipos/history/trends.py` (P0, inline SVG): state pills, 4w/13w arrows, sparklines (`spark_svg`), tiles for regime/budget/macro forces, "what changed" list, research dots plus consensus chip, anchors with "top" links, blue-slate-amber `SCALE`, Okabe-Ito module colours. Most findings below are therefore refinements of P0, not new pages.

## 2. External findings (patterns that matter)

| Pattern | What the primary source shows | Use for IPOS |
|---|---|---|
| RRG [1] | x = relative strength, y = its momentum, both centred on 100 against ONE benchmark; four labelled quadrants; one dot per period, solid dot = latest; trail length adjustable, short trails when many symbols; clockwise rotation; ranking table beside the plot; "not a trading system" | Level + direction in one picture for the 6 clusters. The JdK formulas are proprietary: use IPOS's stored RS and its 4-week change. |
| Heatmaps [2][3] | Finviz: tile colour = chosen metric, switchable timeframe, colour-blind mode; size = market cap. TradingView: colour-blind palette option, group by sector | Colour-by-state grid grouped by cluster. Size-by-cap has no IPOS equivalent; use equal tiles/rows. |
| Quadrant regimes [4][5][6] | Hedgeye: 4 quads from direction of growth and inflation rate of change (vendor claim, unverified). Bridgewater: 4 environments from rising/falling growth and inflation. Fidelity: 4 cycle phases with leading sectors per phase | Confirms "direction matters as much as level". Do NOT add a growth/inflation quadrant: IPOS has 8 modules, not 2 drivers. |
| Bullet graph [7] | Linear bar replaces gauges; featured measure, 1-2 comparison ticks, 2-5 background ranges in intensities of ONE hue (dark = poor, light = good) because hues fail for colour-blind readers; scale from zero | Module score bar with 40/60 ranges and 4w/13w-ago ticks. |
| Sparkline [8] | Word-sized, sits beside the number, grey "normal range" band, colour only on specific marked points (first/last, high/low), no frames; warns against "stoplight charts" | Row sparkline with a 40-60 band and one end dot. |
| Semantic notation [9] | IBCS/Hichert: the same thing always looks the same; variance gets its own consistent encoding; one meaning per colour | One state palette, one direction glyph set, never mixed. |
| Colour [10][11] | Blue is the safest hue; pair with orange; lightness contrast carries meaning; always add a second variable (symbol, pattern, dash, word); diverging scale only with a meaningful midpoint | Keep blue-slate-amber; keep state WORD and arrow next to every colour. |
| Event markers [12][13][14] | TradingView: toggled event circles (earnings, dividends, splits). Grafana: vertical lines/icons on time series, regions with an end time, tag filters, "match any/all". FRED: recession shading on the same time axis | Research dots in a lane on the shared axis, filter by tag (source, module), region for "watch window until outcome". |
| Consensus [15][16][17] | Benzinga: consensus is a weighted average and "masks" a 50/50 split; show the distribution. AAII: three-way split with long-run average beside each reading. Fed SEP: individual projections shown, median as focus, spread = disagreement [17 is partial] | Chip must show the split and n, not only the mean. |
| Track record [18][19][20] | Brier: lower is better, 0.25 = always-50% baseline; scores depend on which questions were chosen; calibration curves use probability bins and need many forecasts; BoE fan chart widens with horizon and was checked against outcomes | With few resolved items show the raw list and n; add Brier and calibration only at volume. |

Gaps stated plainly: no public documentation found for Koyfin heatmap colour scales or Bloomberg event markers (terminal, login-walled); Morningstar sector rotation not found, Fidelity used instead; Few/Tufte checked via Few's PDF spec and Tufte's own sparkline page, small-multiples claim is from the Tufte book summary [21] (snippet).

## 3. Synthesis per IPOS element

Effort: S under half a day, M about 1 day, L several days; for the inline-SVG P0 in `ipos/history/trends.py`.

### 3.1 Top summary
- Best: (a) verdict strip, one sentence plus counts, over the existing three tiles; (b) each tile keeps number + sparkline + 4w delta (Few, Tufte).
- Look: `Environment: 3 favorable | 3 neutral | 2 unfavorable   Budget 54 (middle half of own history), 4w up   5 changes since last week   data 2026-12-11`
- Avoid: gauges and a single Fear-and-Greed-style number (hides module split [15]); more than 4 tiles; colour on counts without words.
- Effort: S.

### 3.2 Macro module rows
- Best: bullet-bar column (Few [7]) next to the existing sparkline (Tufte [8]).
```
Credit      Favorable  68  |..[=====|=====####]....|  ↗ 4w +7  13w +11   ~~~~~~~~·  (52w, 40-60 grey band)
Liquidity   Neutral    51  |..[===|##|=========]...|  → 4w  0  13w  -3   ~~~~~~~~·
                           0     40    60       100   ticks: | = 4w ago, ▪ = 13w ago
```
  Bar = score from 0; background = 3 intensities of one grey-blue hue, darkest for 0-40, lightest for 60-100, as Few specifies [7]; cut points are the D3 default 40/60 and stay labelled "not decided"; every row on the SAME 0-100 scale.
- Avoid: per-row autoscale; fill colour as the only state signal; radar charts; a 2-hue red/green split.
- Effort: S (rect + 2 ticks in SVG, ~40 lines).

### 3.3 Sector and cluster view
- Best 1: heat table, rows = 51 lines grouped under 6 clusters, columns = state, RS, 4w and 13w change, one shared diverging scale, sorted within cluster (Finviz/TradingView [2][3]). Effort S.
- Best 2: RRG-style plot for the 6 clusters only, 4-8 week trail, quadrant words (Leading / Weakening / Lagging / Improving), ranking table beside it [1]. Effort M.
```
 momentum ^   Improving | Leading
 (4w chg) |  o--o       |   o--o--@   @ = now, o = past weeks
          +-------------+----------> RS level vs benchmark
          Lagging       | Weakening
```
- Avoid: 51 trails on one plot (StockCharts itself advises short trails when many symbols [1]); treemap sized by cap; inventing "rotation" signals; calling it a trade signal.
- Open point: IPOS needs one stated benchmark and a stated centre (100 or 50) before any plot.

### 3.4 Research markers and consensus
- Best 1: keep dots on the series, add a marker lane under each history chart on the shared axis; dot colour = 0-100 favorable score, dot shape = outcome (open = pending, filled = right, cross = wrong) so colour carries one meaning only [9][12][13].
- Best 2: consensus chip becomes a mini split bar plus n and spread: `[##|###|#] n=5 median 62 spread 30`; if sources disagree, show the dot strip of their scores with the median tick (Fed-style [17]).
```
Credit  consensus  ▏●  ●●   ●    ▏  median 66, n=4, spread 41   (0 ........ 100)
```
- Avoid: ranking sources by hit rate with n<20; mean-only chips; icons that overlap without clustering (cluster to "3 items" at coarse zoom).
- Effort: lane S-M, split chip S, dot strip M.

### 3.5 Holdings and research candidates
- Best: one table, one row per holding or candidate: name | mapped cluster state pill + arrow | research chip | 52w spark | owner note. Joins that exist already (cluster mapping, markers); no new model. Show information only (no order wording; owner rule).
- Avoid: portfolio treemaps sized by weight, P&L-led layout, any "buy/sell" colouring.
- Effort: S-M.

### 3.6 History charts
- Best: FRED-style shared time axis, faint 40-60 ribbon, regime shading under the line, marker lane beneath, same x-range and y-range on every row (small multiples [8][14]). Already largely in P2/P3.
- Avoid: dual y-axes, overlaying 8 lines, a per-panel y-range, hatching that hides lines.
- Effort: S (alignment and lane only).

### 3.7 Weekly "what changed"
- Best: state transitions first (`Liquidity: Neutral -> Favorable`, `Credit crossed 60`), then biggest 4w mover, then new/closed research items; variance shown with one fixed glyph pair [9].
- Look: `▲ Liquidity  Neutral -> Favorable  (51 -> 61)` / `▼ Commodities  Favorable -> Neutral (62 -> 56)` / `● Research: 2 new, 1 resolved (right)`.
- Avoid: a flat list sorted by size only; the same item twice (module and series); colour on delta text beyond the arrow.
- Effort: S (data exists in `what_changed`).

### 3.8 Navigation between pages
- Best: keep one scrolling page (Few: key information within one view [7]); add a sticky anchor bar (Summary | Macro | Sectors | Research | Holdings) and identical row layout everywhere so a reader learns it once (IBCS UNIFY [9]); every number links down to its detail, every detail has "top".
- Avoid: tabs that hide placeholder or stale marks; new pages for what a section can hold.
- Effort: S.

## 4. Top 8 recommendations (operator value per unit of change)

| # | Change | Why | Effort |
|---|---|---|---|
| 1 | Bullet-bar column in macro rows: 0-100 scale, 40/60 ranges in one hue, 4w and 13w-ago ticks | Favorable vs unfavorable plus direction readable in one glance; same scale for all rows | S |
| 2 | Verdict strip above the tiles: counts of favorable/neutral/unfavorable, budget against its own history, number of changes, data date | Answers "sound or bad" before any chart | S |
| 3 | "What changed" as state transitions first, then movers, then research | Weekly trackability without comparing two pages | S |
| 4 | Sector heat table grouped by the 6 clusters, shared diverging scale, sortable columns | Fast scan of 51 lines; no new model | S |
| 5 | Consensus chip shows split, n, median and spread (dot strip when sources disagree) | Stops a mean hiding disagreement | S-M |
| 6 | Cluster rotation plot (6 dots, 4-8w trail, quadrant words) | Fills V8, the one open view; level plus momentum | M |
| 7 | Research outcome scorecard: raw right/wrong list with n; Brier and calibration only above about 30 resolved items | Honest track record, no false precision | S |
| 8 | Holdings table joined to cluster state and research chip; sticky anchor bar | Connects macro to what the owner holds; navigation without new pages | S-M |

Do not do (overcorrection): quadrant macro model, gauges, a single Fear-and-Greed score, treemaps, horizon charts, calibration plots on small n, new pages, a new palette. The existing blue-slate-amber scale and Okabe-Ito module colours already meet [10][11]; keep state word and arrow beside every colour.

## 5. Sources

1. StockCharts ChartSchool, Relative Rotation Graphs (verified): https://chartschool.stockcharts.com/table-of-contents/chart-analysis/chart-types/relative-rotation-graphs-rrg-charts
2. Finviz, Matrix heatmap (verified): https://finviz.com/blog/the-finviz-matrix-market-breadth-visualized/
3. TradingView, heatmap view mode (verified): https://www.tradingview.com/support/solutions/43000794279/
4. Hedgeye, macro playbook (snippet; vendor claims): https://landing.hedgeye.com/learn-macro-playbook/
5. Bridgewater, The All Weather Story (snippet): https://www.bridgewater.com/research-and-insights/the-all-weather-story
6. Fidelity, intro to sector rotation (verified): https://www.fidelity.com/learning-center/trading-investing/markets-sectors/intro-sector-rotation-strats
7. Stephen Few, Bullet Graph Design Specification, 2013 (verified; Telerik-hosted copy): https://www.telerik.com/docs/default-source/blogs-docs/bullet_graph_design_spec-pdf
8. Edward Tufte, Sparkline theory and practice (verified): https://www.edwardtufte.com/notebook/sparkline-theory-and-practice-edward-tufte/
9. IBCS Standards v1.2 (snippet): https://www.ibcs.com/standards/
10. Datawrapper, colorblindness part 2 (verified): https://www.datawrapper.de/blog/colorblindness-part2
11. Datawrapper, diverging vs sequential scales (snippet): https://www.datawrapper.de/blog/diverging-vs-sequential-color-scales
12. TradingView, earnings/dividend/split chart events (snippet): https://in.tradingview.com/support/solutions/43000494799-how-can-i-enable-disable-colored-circles-of-earnings-splits-or-dividends-on-a-chart/
13. Grafana, annotate visualizations (snippet): https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/annotate-visualizations/
14. FRED Help, recession bars (snippet): https://fredhelp.stlouisfed.org/fred/data/understanding-the-data/recession-bars/
15. Benzinga, consensus ratings explained (verified): https://docs.benzinga.com/api-reference/guides/consensus-ratings-explained
16. AAII Sentiment Survey (verified): https://www.aaii.com/sentimentsurvey
17. Federal Reserve, SEP FAQ (verified, partial: no dot-plot text) https://www.federalreserve.gov/faqs/summary-economic-projections-sep.htm ; dot-plot reading from Fidelity (snippet): https://www.fidelity.com/learning-center/trading-investing/federal-reserve-dot-plot
18. Moore, Swift et al., calibration of geopolitical forecasters (snippet): https://www.stat.berkeley.edu/~aldous/157/Papers/moore_swift.pdf
19. Metaculus, analysis of 20,000 predictions (calibration bins, Brier baseline; snippet): https://www.metaculus.com/news/2016/10/15/prediction-analysis/
20. Bank of England, understanding the fan chart (snippet): https://www.bankofengland.co.uk/quarterly-bulletin/1998/q1/the-inflation-report-projections-understanding-the-fan-chart
21. Tufte, Visual Display of Quantitative Information, full text (small multiples, data-ink; snippet only): https://ia800408.us.archive.org/15/items/tufte_visual_display_of_quantitative_information_low-res/tufte_visual_display_of_quantitative_information_low-res_text.pdf
22. IPOS internal: `docs/machine-a/dashboard-research-memo-2026-12-10.md`, `docs/machine-a/dashboard/03-views-and-axes.md`, `05_blueprint/research/2026-07-29_dashboard_visualization_audit.md`, `ipos/history/trends.py`.
