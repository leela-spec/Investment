# Deep research prompt: macro environment dashboard over time

Paste this file as the prompt and attach the other files in this folder. This prompt does not depend on any other source. Attachments are described in `README_FILES.md`.

---

## Role and goal

You are a research analyst for a private, non-professional investor who is not a developer. He runs a local weekly routine on Windows that scores macro indicators. He wants a dashboard that tells him at a glance whether the surrounding economic environment is sound or bad, per area and overall, and how the areas develop over time and relative to each other. The result feeds one decision: how much risk to hold in his portfolio.

Do not recommend building a charting engine or inventing a new index. Find what already exists and has been used in practice, show how it works, and recommend the smallest reuse that fits.

## The system (facts; read the attachments for detail)

- 22 input series, one value per week (Fridays): the 10-year Treasury yield, the 10y-2y and 10y-3m curves, the Chicago Fed financial conditions index (NFCI), high-yield and investment-grade credit spreads, VIX, S&P 500, Nasdaq 100, Russell 2000, DAX, WTI oil, gold, copper, a trade-weighted dollar index, EURUSD, the Fed balance sheet, bank reserves, jobless claims, consumer sentiment, the fed funds rate. Catalog: `data/indicators_catalog.csv`.
- Each series becomes a score from 0 to 100, high meaning supportive for risk, against its own trailing 2 to 3 years. 8 modules (GrowthRisk, RatesLiquidity, FX, Credit, EquityRisk, Liquidity, Fundamentals, Commodities) average their members. The base risk budget is the equal-weight mean of the 8 modules. A regime label from S&P 500 closes scales it. Method and rationale: `01_METHOD_EXPLAINED.md`.
- Also computed weekly: 8 stance tilts from -1 to +1, a confidence from 0 to 100 (data freshness and score stability), and a list of "contradictions" where modules disagree.
- History available in the pack: 260 weeks of series scores (`data/series_scores_weekly_260w.csv`), module scores and the base budget recomputed for every week (`data/module_scores_weekly_260w_recomputed.csv`, `data/base_risk_budget_weekly_recomputed.csv`), and one full sample week (`data/snapshot_2026-12-04_sanitized.json`). Nine series are marked PLACEHOLDER: their values are frozen stand-ins that will be replaced by real data later. Design for them as normal data, and show how a placeholder state would be displayed.
- The current report is a static HTML page made of plain inline SVG (no plotting library). Its charts and gaps are inventoried in `earlier-research/dashboard-prior-research.md`. It has module bars, a 22-indicator by 52-week score heatmap, sparklines scaled separately per row, a regime map. It has no shared-axis view of the 8 modules, no per-module direction marker, no lead-lag, divergence or correlation view, no long-history view and no drill-down.
- Earlier research already ranked basic chart types and screened Quarto, Observable, Evidence.dev and marimo (see `earlier-research/`). Do not repeat that. New ground: how established composites are built and displayed, relative development of indicators, and tools not yet screened (ECharts, Grafana, Metabase, Superset, Plotly, Altair, Panel, Dash).
- Constraints: free or very cheap; offline on Windows; data in a local DuckDB file or CSV; output as a static HTML file or a very light local app; maintainable by an AI agent without a developer; no red-amber-green traffic lights, prefer continuous color scales.

## Questions to answer

1. **What is tracked, and on which axes?** The default is time on the horizontal axis and a 0 to 100 score on the vertical axis. List the alternatives used in practice and say when each is better: heat strips (time by indicator, color is score), small multiples, horizon charts, stacked contribution areas (the composite equals the sum of module contributions), bump or rank charts, connected scatter or phase plots such as relative rotation graphs (level against momentum), parallel coordinates, radar snapshots, regime-shaded bands. Give one real example with a link for each.
2. **How do established composites aggregate indicators?** Cover at least: Chicago Fed NFCI and ANFCI, St. Louis Fed Financial Stress Index, Kansas City Fed Financial Stress Index, OFR Financial Stress Index, Goldman Sachs and Bloomberg financial conditions indexes, OECD Composite Leading Indicator, Conference Board Leading Economic Index, CNN Fear and Greed Index, BofA Bull and Bear Indicator, State Street risk appetite. For each: standardization (z-score, percentile, rank), weighting (equal, PCA, dynamic factor, regression), handling of missing data, update frequency, published thresholds for "good" and "bad", and how it is displayed. Say which publish their method openly and which are proprietary.
3. **Which aggregation fits this design?** Compare, for 22 series scored 0 to 100 in 8 equal-weight modules: equal weights against PCA or dynamic-factor weights, percentile against z-score, and a composite against showing the modules without a composite. Give evidence, and say what is judgment.
4. **How do published dashboards show a composite and its parts over time?** Examine the OFR FSI (contributions by category), the Chicago Fed NFCI (risk, credit, leverage subindexes), FRED, Federal Reserve financial conditions charts, and professional macro dashboards (for example Koyfin, TradingView, Bloomberg screens, public macro chart packs). Extract the layout rules that make "sound or bad" readable in seconds.
5. **How to show how the indicators develop relative to each other?** Methods for lead and lag, divergence from the composite, rolling correlation, contribution to change, dispersion across modules. Prefer methods with a ready implementation in a free library.
6. **Which existing free tool fits?** Compare, for a non-developer on Windows with DuckDB or CSV data and a static output: Plotly, Altair or Vega-Lite, Bokeh, Apache ECharts, Observable Plot, Evidence.dev, Streamlit, Panel, Dash, Marimo, Quarto dashboards, Grafana, Metabase, Apache Superset. Criteria: setup effort, DuckDB or CSV support, static single-file export, offline use, maintenance burden, support for the chart types above, licence. Name the top two and the cheapest first step.
7. **How to show uncertainty?** Visual encodings for stale or placeholder data and for low confidence (opacity, hatching, line style), and how to show contradictions between modules without a traffic light.
8. **What do operators need?** Evidence from dashboard design practice (Few, Tufte, Cleveland, Datawrapper and Observable guidance, colorblind-safe diverging scales) on thresholds, annotations, and how many panels a dashboard can hold before it stops being readable.
9. **How should "sound" and "bad" be defined?** Propose threshold bands for a 0 to 100 score, with a source or a stated judgment, and a way to show the band without a traffic light.

## Output format

- A decision memo of at most 6 pages, conclusion first.
- A table of the top three design options: what the axes are, which existing index or dashboard it copies, which free tool draws it, effort in hours for a non-developer with agent help, and the main risk.
- The exact formulas of any recommended aggregation or normalization, with the source.
- A mapping table from each recommended chart to the data in the attachments (series score, module score, base budget, regime, confidence).
- Every factual claim carries a link to a primary source (central bank, index publisher, tool documentation). Mark each claim as fact, source-reported, or your judgment. Say plainly where no source could be found. Do not invent examples, screenshots or metrics.
- Finish with the three questions you would ask the owner before anything is built.
