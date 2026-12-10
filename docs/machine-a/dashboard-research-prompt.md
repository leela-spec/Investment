---
type: research-prompt
title: Deep research prompt, macro environment dashboard over time
description: "Answers: how do established indices and dashboards track, aggregate and show a set of macro indicators over time, and which existing method and free tool fit IPOS Machine A?"
tags: [ipos, machine-a, dashboard, visualization, deep-research]
timestamp: 2026-12-10
authority_tier: 3
status: draft
owner: machine-a
---

# Deep research prompt

**Superseded 2026-12-10 by the self-contained pack in [research-pack/](research-pack/00_PROMPT.md)** (prompt plus attachments, no repo knowledge needed). Use that one; this older version links into the repo.

Paste everything below the line into a deep research tool. Prior in-repo work is inventoried in [dashboard-prior-research.md](dashboard-prior-research.md) (the main earlier run is [2026-07-29_dashboard_visualization_audit.md](../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md)); attach both if the tool accepts files.

---

## Role and goal

You are a research analyst for a private, non-professional investor who is not a developer. He runs a local weekly routine on Windows that scores macro indicators and wants a dashboard that tells him, at a glance, whether the surrounding economic environment is sound or bad, per area and overall, and how the areas develop over time and relative to each other. The result feeds portfolio decisions: how much risk to hold.

Do not recommend building a charting engine or a new index from scratch. Find what already exists and has been used in practice, show how it works, and recommend the smallest reuse that fits.

## What exists (facts, do not re-derive)

- 22 input series, one value per week (Fridays). Examples: 10-year Treasury yield, 10y-2y curve, Chicago Fed financial conditions (NFCI), high-yield and investment-grade credit spreads, VIX, S&P 500, Nasdaq 100, Russell 2000, DAX, WTI oil, gold, copper, trade-weighted dollar, EURUSD, Fed balance sheet, bank reserves, jobless claims, consumer sentiment, fed funds rate.
- Each series is converted to a score from 0 to 100, where high means supportive for risk. Methods: percentile rank, tanh-damped z-score, or fixed bands, always against the series' own trailing history (2 to 3 years), inverted where high is bad.
- The 22 scores form 8 modules with fixed weights: GrowthRisk, RatesLiquidity, FX, Credit, EquityRisk, Liquidity, Fundamentals, Commodities. Each module score is a weighted mean of its members. The overall base budget is the equal-weight mean of the 8 modules.
- Derived per week: 8 stance tilts from -1 to +1, a confidence from 0 to 100 (data freshness and score stability), a regime label (CHOPPY, TRENDY, MOMENTUM, UNCERTAIN) that scales the budget, and a list of "contradictions" where signals disagree.
- History (measured 2026-12-10, read-only): scores per series exist weekly for 2,971 weeks (from 1970) for S&P 500, 1,927 to 2,149 weeks for rates, VIX and equity indices, 1,201 to 1,371 weeks for FX and commodities, and only 240 weeks (from May 2022) for 9 FRED-only series. Module and regime history are stored for only 11 weeks, but module scores can be recomputed for every week from the stored series scores.
- The current static HTML report (plain inline SVG, no plotting library) draws: risk budget and confidence with sparklines, module contribution bars, a stance table, a regime map and timeline, contradiction strips, top movers, a modules table with one sparkline per module, an indicators table, and a 22-indicator by 52-week score heatmap. The owner is not satisfied: he cannot see how the inputs and modules develop relative to each other. Gaps: no shared-axis view of the 8 modules, no per-module direction marker, no lead or lag, divergence or rolling-correlation view, no long-history view with recession shading, no drill-down.
- Earlier research in the repo (July 2026 dashboard audit, stack validation) already ranked basic chart types, screened Quarto, Observable, Evidence.dev and marimo, and chose a static HTML report over Streamlit. Do not repeat that. It never covered financial conditions indexes, composite construction, horizon charts, Grafana, Metabase, Superset or ECharts, which is the new ground.
- Constraints: free or very cheap, runs offline on Windows, reads DuckDB or CSV, output as a static HTML file or a very light local app, maintainable by an agent without a developer. The master plan rules out traffic lights; prefer continuous scales.

## Questions to answer

1. **What is tracked, and on which axes?** The default is time on the horizontal axis and a 0 to 100 score on the vertical axis. List the alternatives used in practice and say when each is better: heat strips (time by indicator, color is score), small multiples, horizon charts, stacked contribution areas (composite equals the sum of module contributions), bump or rank charts, connected scatter or phase plots such as relative rotation graphs (level against momentum), parallel coordinates, radar snapshots, regime-shaded bands. For each give one real example with a link.
2. **How do established composites aggregate indicators?** Cover at least: Chicago Fed NFCI and ANFCI, St. Louis Fed Financial Stress Index, Kansas City Fed Financial Stress Index, OFR Financial Stress Index, Goldman Sachs and Bloomberg financial conditions indexes, OECD Composite Leading Indicator, Conference Board Leading Economic Index, CNN Fear and Greed Index, BofA Bull and Bear Indicator, State Street risk appetite. For each: standardization (z-score, percentile, rank), weighting (equal, PCA, dynamic factor, regression), handling of missing data, update frequency, published thresholds for "good" and "bad", and how it is displayed. State which of these publish their method openly and which are proprietary.
3. **Which aggregation fits this design?** Given 22 series scored 0 to 100 in 8 equal-weight modules, compare keeping equal weights against PCA or dynamic factor weights, percentile against z-score, and a composite against showing the modules without a composite. Give evidence, not opinion, and say what is judgment.
4. **How do published dashboards show a composite plus its parts over time?** Examine the OFR FSI (contributions by category), the Chicago Fed NFCI (risk, credit, leverage subindexes), FRED, Federal Reserve financial conditions charts, and professional macro dashboards (for example Koyfin, TradingView, Bloomberg screens, Apollo or similar public macro chart packs). Extract the layout rules that make "sound or bad" readable in seconds.
5. **How to show how the indicators develop relative to each other?** Methods for lead and lag, divergence from the composite, rolling correlation, contribution to change, and dispersion across modules. Prefer methods with a ready implementation in a free library.
6. **Which existing free tool fits?** Compare, for a non-developer on Windows with DuckDB data and a static output: Plotly, Altair or Vega-Lite, Bokeh, Apache ECharts, Observable Plot, Evidence.dev, Streamlit, Panel, Dash, Marimo, Quarto dashboards, Grafana, Metabase, Apache Superset. Criteria: setup effort, DuckDB support, static single-file export, offline use, maintenance burden, chart types needed above, licence. Name the top two and the cheapest first step.
7. **How to show uncertainty?** Visual encodings for stale or placeholder data and for low confidence (opacity, hatching, line style), and how to show contradictions between modules without a traffic light.
8. **What do operators need?** Evidence from dashboard design practice (Few, Tufte, Cleveland, Datawrapper and Observable guidance, colorblind-safe diverging scales) on thresholds, annotations and the number of panels before a dashboard stops being readable.

## Output format

- A decision memo, no more than 6 pages, conclusion first.
- A table of the top three design options: what the axes are, which existing index or dashboard it copies, which free tool draws it, effort in hours for a non-developer with agent help, and the main risk.
- The exact formulas of any recommended aggregation or normalization, with the source.
- A mapping table from each recommended chart to our data (series score, module score, base budget, regime, confidence).
- Every factual claim carries a link to a primary source (central bank, index publisher, tool documentation). Mark each claim as fact, source-reported, or your judgment. Say plainly where no source could be found. Do not invent examples, screenshots or metrics.
- Finish with the three questions you would ask the owner before building anything.
