Attachments for the deep research prompt `00_PROMPT.md`. Read the prompt first.

| file | what it is | used for |
|---|---|---|
| 00_PROMPT.md | The research prompt. | All sections and questions 1-9 |
| 01_METHOD_EXPLAINED.md | How scores, risk budget, confidence and regime are computed and why. | "The system"; questions 2, 3 |
| data/indicators_catalog.csv | The 22 series with module, scoring method, weights and data state. | "The system"; questions 3, 7 |
| data/series_scores_weekly_260w.csv | Weekly 0-100 score and confidence per series, last 260 weeks. | Questions 1, 5, 7 |
| data/module_scores_weekly_260w_recomputed.csv | Module scores per week recomputed from series scores. | Questions 1, 4, 5 |
| data/base_risk_budget_weekly_recomputed.csv | The 8 module scores and the base risk budget per week. | Questions 1, 3, 4, 9 |
| data/regime_and_budget_stored_11w.csv | Stored regime label, scaler, final risk budget and confidence for the last 11 weeks. | "The system"; questions 7, 9 |
| data/snapshot_2026-12-04_sanitized.json | One full sample week of computed output without any portfolio content. | "The system"; questions 1, 7 |
| configs/registry.yaml | Definition of the 22 input series: source, frequency, scoring method, module, data state. | "The system"; questions 3, 7 |
| configs/weights.yaml | Weights used when combining series and modules. | Question 3 |
| configs/modules.yaml | Definition of the 8 modules and their member series. | "The system"; question 3 |
| configs/scoring_defaults.yaml | Default scoring parameters (windows, scaling). | Questions 3, 9 |
| configs/contradictions.yaml | Rules that flag where modules disagree. | Question 7 |
| configs/glossary.yaml | Plain definitions of the terms used in the system. | All sections |
| methods/scoring.py | Code that turns a series into a 0-100 score. | Question 3 |
| methods/transforms_run.py | Code that runs the transforms over all series. | "The system"; question 3 |
| methods/aggregate_modules.py | Code that averages series into module scores. | Questions 2, 3 |
| methods/aggregate_regime.py | Code that derives the regime label and risk scaler. | "The system"; question 7 |
| methods/report_charts.py | Code of the current inline-SVG charts. | Questions 1, 4, 6 |
| earlier-research/2026-07-29_dashboard_visualization_audit.md | Earlier research run ranking basic chart types. | Questions 1, 8 (do not repeat) |
| earlier-research/2026-07-19_stack_validation.md | Earlier screening of Quarto, Observable, Evidence.dev and marimo. | Question 6 (do not repeat) |
| earlier-research/C7_reporting_visualization.md | Plan for the reporting and visualization cluster. | Questions 4, 6 |
| earlier-research/dashboard-prior-research.md | Inventory of current charts, gaps and earlier findings. | "The system"; questions 1, 4, 5 |
| README_FILES.md | This index. | Navigation |

## Data caveats

- Nine series are marked PLACEHOLDER: their values are frozen stand-ins, to be replaced later.
- Module history before 2026-07 is recomputed, not stored.
