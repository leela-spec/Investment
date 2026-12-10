---
type: research-inventory
title: Dashboard prior research, existing visualization code and history depth
description: "Answers: what earlier IPOS work covers dashboard design and visualization over time, what the weekly report draws today, how much history exists, and what is still not shown."
tags: [ipos, machine-a, dashboard, visualization, inventory]
timestamp: 2026-12-10
authority_tier: 3
status: draft
owner: machine-a
---

# Dashboard prior research (what exists, what is drawn, what is missing)

## Summary

1. One real earlier research run exists: [2026-07-29 dashboard visualization audit](../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md). It ranked chart types and led to a build the same day.
2. The tool choice was settled on 2026-07-19: a static weekly HTML file, Streamlit only as an optional later explorer ([01_DECISION_ANALYSIS.md](../../05_blueprint/01_DECISION_ANALYSIS.md) D3). Nothing earlier researched composite indices (NFCI, OFR, and so on) as a method for combining the 22 series.
3. The report draws 22 indicators and 8 modules but never puts them on one shared time axis. Heatmap: 22 rows by 52 weeks. Everything else is tiny sparklines.
4. Score history is deep (22 series, 240 to 2971 weeks each). Module history is shallow: `agg_module` holds only 11 weeks (2026-07-17 to 2026-12-04). Module scores for earlier weeks have to be recomputed from `fact_score`.
5. The 2026-07-29 audit rejected "small multiples of module history" as redundant with the heatmap. That rejection is the reason the owner's current complaint has no existing answer.

## Prior research artifacts

How found: `qmd search` and `qmd query` over the `ipos-*` collections, then `rg` over the repo, then each file opened. No hits relevant to this topic in `apex-informatics-final` (hits were about writing profiles and file catalogs). No `apexai-os-meta` collection exists in the index (`qmd collection list`).

| Artifact | Date | What it concluded about visualization | Relevance to 22 indicators and 8 modules over time |
|---|---|---|---|
| [dashboard visualization audit](../../05_blueprint/research/2026-07-29_dashboard_visualization_audit.md) | 2026-07-29 | Position on a common scale is the only robust encoding (§1.1). Show a current value against its own history (percentile strip, JP Morgan style). Show a composite together with its parts (OFR Financial Stress Index contributions, §1.3). Lead with "what changed". Avoid gauges, pies, dual axes, traffic lights. Gap was rendering, not chart types (§3). Tier 2 deferred: long-history level charts, regime persistence, correlation matrix (§4). Rejected: small multiples of module history (line "Rejected outright"). | High. Direct basis for module contribution bars and percentile strips. Names the missing pieces: long history charts and rolling correlation. States "~3,847 weeks" of scored history; the DB now shows 2,971 (see History available). |
| [01_DECISION_ANALYSIS.md](../../05_blueprint/01_DECISION_ANALYSIS.md) D3 and the 2026-07-29 amendment (decisions 20 to 25) | 2026-07-19, amended 2026-07-29 | Static self-contained HTML over Streamlit, Quarto, Evidence, Observable. Switch triggers: need for interactive filtering leads to a Streamlit explorer; limiting layout leads to Quarto. Contribution bars are zero-anchored, not a waterfall (decision 22). Level percentile drawn grey and not direction-adjusted (decision 23). | High. Records the owner-level decisions and the switch triggers a new dashboard must respect. |
| [C7_reporting_visualization.md](../../05_blueprint/meso/C7_reporting_visualization.md) | 2026-07-19 | Plan: one scrolling report with header, stance bars, contradictions, movers, per module "score line (52w) plus member table", 52-week heatmap, regime map, sparkline grid. Charts through one helper module. | High. Defines what was meant to exist. Plan names Plotly; the code uses plain inline SVG (see below). The per-module score line plus member table is only partly built. |
| [2026-07-19_stack_validation.md](../../05_blueprint/research/2026-07-19_stack_validation.md) | 2026-07-19 | Quarto dashboards are the best static upgrade path; Observable Framework needs a JS toolchain; Evidence.dev has company risk; Datapane is dead; marimo can export static HTML. | Medium. Tool shortlist already screened once for this exact machine and cadence. |
| [00_MASTER_PLAN.md](../../05_blueprint/00_MASTER_PLAN.md) rows A3, C7, item 12 | 2026-07-19 | Static HTML is the primary UI; Streamlit explorer is Phase 4, rated low priority ("static report covers 90% of weekly need"). | Medium. Shows the owner's current need was not foreseen. |
| [IPOS Blueprint.md](../../IPOS%20Blueprint.md) (identical copy: [Automated Investment Playbook.md](../../Automated%20Investment%20Playbook.md)) | first committed 2026-07-26, undated inside | Original pick: Streamlit multipage, with Grafana and others as brief alternatives (lines 18 to 23, 51). Superseded by D3. | Low. History only. |
| [indicator-and-macro-tracking.md](../../05_blueprint/specs/chart-alerts/indicator-and-macro-tracking.md) and [I1_indicator_tracking_design.md](../../05_blueprint/research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md) Q4 | 2026-12-10 | "Dashboard" in the alert specs means `report.html` / `latest.html` until the owner names another (I1 line 224). Open owner question at I1 line 324. States `explorer.html` is static with hard-coded numbers (I1 line 221). | Medium. Confirms there is no separate dashboard product and no dashboard spec beyond the report. |
| [HANDOVER_INITIAL_PLAN_CONTROL.md](../../HANDOVER_INITIAL_PLAN_CONTROL.md) lines 61, 77, 157 to 158, 189 | undated | Repeats D3: Streamlit explorer deferred to Phase 4, to read `data/warehouse.duckdb` read-only. | Low. Confirms Streamlit explorer is still unbuilt. |
| [Research2Advice_gem_tooMuchCustom.md](../../Transcript2Knowledge/Research4Options/Research2Advice_gem_tooMuchCustom.md) and [FullInvestPipelineStack_perp.md](../../Transcript2Knowledge/Research4Options/FullInvestPipelineStack_perp.md) | first committed 2026-10-06 | Whole-pipeline stack surveys; both name Streamlit as the dashboard layer. No time-series chart design. | Low. |
| [dashboard-research-prompt.md](dashboard-research-prompt.md) and [task-spec.md](task-spec.md) T5 | 2026-12-10 | The new deep research prompt for this task; it asks the questions the earlier work did not answer (composites, heat strips, horizon charts, relative development). | Context. This file feeds it. |

Not found: any earlier run on financial conditions indexes, composite or z-score composites, horizon charts, small multiples as a design option, Grafana, Metabase, Superset or ECharts as candidates. Command: `rg -il 'financial conditions|composite index|horizon chart|small multiples|echarts|metabase|superset' --glob '*.md'` returned only the files above plus unrelated Sources and research files (NFCI appears only as a data series in [C2_ingestion_connectors.md](../../05_blueprint/meso/C2_ingestion_connectors.md) line 10, and the Grafana mention is the Blueprint line 23).

## What the report draws today

Code: [ipos/report/html.py](../../ipos/report/html.py) (1,088 lines; template sections and the `_*_history` queries) and [ipos/report/charts.py](../../ipos/report/charts.py) (508 lines). Header of `charts.py` (lines 1 to 12): no plotting library and no CDN, every chart is inline SVG or CSS. The C7 plan said Plotly; the build did not use it.

| Chart | Code location | Data source |
|---|---|---|
| Risk budget bar with 26-week sparkline | `gauge_html` charts.py:50, `sparkline_svg` charts.py:84, `_headline_history` html.py:130 | `agg_regime.risk_budget_0_100` |
| Confidence bar with sparkline | same | `agg_regime.confidence_0_100` |
| Breadth sparkline ("% of indicators above 50") | `_breadth_history` html.py:145 (52 weeks) | `fact_score` joined to `dim_series` |
| Contribution bars: which modules moved the base budget this week | `contribution_bars_svg` charts.py:453, used after "What changed this week" | `agg_module` (current and prior week) and `agg_regime.params_json` |
| Stance table: tilt bar, 26-week sparkline, change vs 1 month, per dimension | `tilt_bar_html` charts.py:498, `_stance_history` html.py:166 | `agg_module.stance_value` |
| Regime map: growth (x) by commodities/inflation (y), 26-week path | `regime_map_svg` charts.py:120, `_regime_trail` html.py:94 | `agg_module` rows for dims growth and commodities |
| Regime timeline ribbon | `regime_ribbon_svg` charts.py:217, `_regime_history` html.py:117 | `agg_regime.regime_label` |
| "Why this regime" bridge (base, scaler, headline) | `budget_bridge_svg` charts.py:390 | `agg_regime.params_json` |
| Contradiction cards with member strip on a shared 0 to 100 axis | `member_strip_svg` charts.py:300 | snapshot, `module_members` |
| Top movers table with 1w/1m/1q/1y change strip and 52-week sparkline | `horizon_strip_svg` charts.py:264 | snapshot score deltas, `fact_score` |
| Modules table: score pill, 26-week sparkline, tilt, confidence | `_module_score_history` html.py:81 | `agg_module.module_score` |
| Indicators table: level percentile strip, value changes, score pill, 52-week sparkline | `pctile_strip_svg` charts.py:342 | `fact_feature.pctile_156w`, `fact_score` |
| Score heatmap: 22 indicators grouped by module, last 52 weeks, newest right | `HEATMAP_WEEKS = 52` html.py:40, `_score_history` html.py:63, template line 803 | `fact_score` |

Facts that matter for the owner's complaint:

- Sparklines are scaled min to max per series (`_pts`, charts.py:65 to 81). Two sparklines cannot be compared by eye, and no sparkline has an axis.
- The aggregate windows ask for 26 weeks (`AGG_WEEKS = 26`, html.py:45), but only 11 weeks exist (next section). The 26-week module, stance and regime charts therefore show 11 points.
- [ipos/report/explorer.html](../../ipos/report/explorer.html) (296 lines) is a separate page loaded from CDNs (Tailwind, Chart.js, Google Fonts; lines 7 to 9). Its one chart is a bar chart of four fixed scenarios with numbers typed into the script (lines 228 to 262). It reads no warehouse data and shows nothing over time.
- [scripts/build_explorer.py](../../scripts/build_explorer.py) (307 lines) writes that same HTML string to `C:\GitDev\MasterOfArts\IPOS\ipos\report\explorer.html`, a path outside this repo (line 3). It does not touch DuckDB.

Tables (from [ipos/warehouse/migrations/001_init.sql](../../ipos/warehouse/migrations/001_init.sql)): `fact_weekly` (value per series per week), `fact_feature` (delta_1w, delta_4w, delta_12w, pctile_156w, z_104w, trend per series per week), `fact_score` (score 0 to 100, method, confidence, stale per series per week), `agg_module` (module score, confidence and tilt per module per week), `agg_regime` (risk budget, confidence, regime label, scaler per week).

## History available

Run read-only with `C:\GitDev\Investment\.venv\Scripts\python.exe -I`, `duckdb.connect(r"C:\GitDev\Investment\data\warehouse.duckdb", read_only=True)`. File date 2026-12-05; newest week 2026-12-04.

Query A, overall `fact_score`: `SELECT count(*), count(DISTINCT series_id), min(as_of_date), max(as_of_date), count(DISTINCT as_of_date) FROM fact_score` returns 27,354 rows, 22 series, 1970-01-02 to 2026-12-04, 2,971 distinct weeks. The audit's "~3,847 weeks" is no longer true.

Query B, weeks per series: `SELECT s.series_id, d.module_id, count(*), min(as_of_date), max(as_of_date) FROM fact_score s JOIN dim_series d USING(series_id) GROUP BY ALL ORDER BY 3`

| Weeks of score history | Series (module) | From |
|---|---|---|
| 240 (about 4.6 years) | DFF, NFCI (RatesLiquidity); DTWEXBGS (FX); HY_OAS, IG_OAS (Credit); ICSA, UMCSENT (Fundamentals); WALCL, WRESBAL (Liquidity) | 2022-05-06 |
| 1,201 | EURUSD (FX) | 2003-12-05 |
| 1,371 to 1,372 | COPPER, GOLD, WTI (Commodities) | 2000-08 to 2000-09 |
| 1,927 | DGS10 (RatesLiquidity); T10Y2Y, T10Y3M (GrowthRisk); VIXCLS (EquityRisk) | 1990-01-05 |
| 2,032 to 2,149 | DAX, RUT, NDX (EquityRisk) | 1985 to 1988 |
| 2,971 | SPX (EquityRisk); US10Y_STOOQ (RatesLiquidity) | 1970-01-02 |

Nine of the 22 series start only in 2022-05-06, so a chart with all 22 series on one axis has full coverage for 240 weeks (4.6 years), not longer. `fact_weekly` has the same shape (27,354 rows, 22 series, 1970-01-02 to 2026-12-04). `fact_feature` carries `pctile_156w`, `z_104w`, `trend` for all 27,354 score rows and the three deltas for about 27,090 to 27,332 (query: `SELECT feature_id, count(*), count(DISTINCT series_id) FROM fact_feature GROUP BY 1`).

Query C, per module in `agg_module`: `SELECT module_id, count(DISTINCT as_of_date), min(as_of_date), max(as_of_date), count(DISTINCT stance_dim) FROM agg_module GROUP BY 1`. All 8 modules (Commodities, Credit, EquityRisk, FX, Fundamentals, GrowthRisk, Liquidity, RatesLiquidity) return 11 weeks, 2026-07-17 to 2026-12-04, one stance dimension each (commodities, credit, equity, usd, fundamentals, growth, liquidity, duration).

Query D, `agg_regime`: `SELECT count(*), min(as_of_date), max(as_of_date) FROM agg_regime` returns 11 weeks, same dates. Labels: CHOPPY 10, UNCERTAIN 1.

Query E, members per module (enabled series in `dim_series`): EquityRisk 5, RatesLiquidity 4, Commodities 3, and 2 each for Credit, FX, Fundamentals, GrowthRisk, Liquidity. Total 22 of 22 enabled.

Consequence: indicator scores can be drawn back to at least 2022-05-06 for all 22 series. Module scores exist as stored data for 11 weeks only. The code to rebuild them is `ipos-replay` ([pyproject.toml](../../pyproject.toml) line 37, [ipos/replay.py](../../ipos/replay.py)); the report itself prints the instruction "Run `ipos-replay --weeks 26`" ([ipos/cli.py](../../ipos/cli.py) lines 192 to 195). Not run in this task (read-only).

## Gaps

Not yet visualized, with the evidence for each.

1. **Each of the 8 modules with its own direction over time.**
   - The modules table shows one 26-week sparkline per module (html.py template, "Modules" section), min-max scaled per row, so no module is comparable to another and no axis exists. Only 11 weeks exist in `agg_module`, so each sparkline has 11 points.
   - The stance table repeats the same one-line sparkline per dimension.
   - No chart shows GrowthRisk, RatesLiquidity, FX, Credit, EquityRisk, Liquidity, Fundamentals and Commodities together on one 0 to 100 axis, or as eight separate panels on the same axis. The 2026-07-29 audit explicitly rejected "small multiples of module history" because the heatmap covers it, but the heatmap shows indicators and not modules (rows are `series_id`, grouped under module labels).
   - No module has a direction marker (rising, flat, falling over 4, 12, 26 weeks). Only the single-week contribution bars and the one-week to one-year change strip (indicators only) exist.
   - No module-by-week heat strip, and no history longer than 11 weeks, until a replay or recomputation from `fact_score`.

2. **How the 22 indicators develop relative to each other.**
   - The only same-axis view is the 52-week score heatmap (22 rows by 52 columns). The audit itself calls it the weakest encoding, a "scanning aid" and "never a reading surface" (§1.1).
   - Indicator sparklines each have their own scale (`_pts`), so they cannot be compared.
   - History is cut to 52 weeks in the report while 240 to 2,971 weeks exist per series (Query B).
   - No lead and lag view, no divergence from the module or overall mean, no rolling correlation (Tier 2 item 16, deferred), no dispersion across modules, no contribution of each indicator to the module or headline change over time. Contribution bars cover modules for one week only.

3. **The overall headline composite over long time.** The risk budget and confidence have 11 weeks of history in `agg_regime` and a 26-week sparkline. The audit's Tier 2 item 11 (long-history level charts with recession shading) and item 12 (regime persistence) are deferred, not built.

4. **No method reference for combining the 22 series.** No earlier run studied how established composites weight and display their parts (NFCI, OFR, and similar). The audit used OFR only as a presentation example. This is what the new research prompt asks.

5. **No interactive or drill-down view.** The Streamlit explorer is unbuilt (Master Plan item 12). `explorer.html` is a static mock with typed-in scenario numbers, CDN dependencies and an output path outside the repo.

6. **Constraints any answer must respect** (from the earlier decisions): static or very light output, no traffic lights, a single grey level-percentile not painted as good or bad, inverted indicators handled explicitly (decisions 23 to 24 in the 2026-07-29 amendment).

## QMD note

Collections added for this inventory: `ipos-playbook` (04_playbook), `ipos-external-addons` (ExternalAddonsResearch), `ipos-new-pipeline-analysis` (07_NewPipelineAnalysis), `ipos-implementation-runs` (implementation-runs). `qmd status` showed 3,959 documents still waiting for vectors after the update, so `qmd query` on those and other new text is partly keyword-only until `qmd embed` runs.
