---
title: "Dashboard v3 (W3) and start page (W2): what changed and why"
as_of: 2026-12-12
tags: [machine-a, dashboard, v3, start-page]
---

# Dashboard v3 and start page

Commands (repo root, `.venv\Scripts\python.exe -I`):
- `-m ipos.history.dashboard --out data/exports/versions/v3/dashboard.html` writes v3 and `plotly.min.js` next to it. Without `--out` it writes the live `data/exports/machine-a/dashboard.html`. `--plotly inline` embeds plotly.js again.
- `-m ipos.export.index_page` writes `data/exports/index.html`, `versions/v3/index.html`, `versions/index.html` (v2 and v3 side by side).
Code: `ipos/history/{trends,markers,dashboard}.py`, `ipos/export/index_page.py`. Tests: `tests/test_history_trends.py`, `tests/test_machine_a_dashboard.py`, `tests/test_index_page.py`. Shots: `docs/dashboard/v3-shots/` (v2 shots are the earlier P0 panel).

## Before and after, per item

| # | v2 | v3 | Rule |
|---|---|---|---|
| 1 Verdict | tiles only | one computed sentence above the tiles: macro areas favorable / neutral / unfavorable, usable budget vs its own history and 4-week move, regime age, number of state changes, data date | `trends.verdict_text` |
| 2 Bullet bar | state pill + number | bar = score now on 0 to 100, tick = 4 weeks ago, square = 13 weeks ago, background in three steps of one hue (40 / 60 cut points, D3 default, not decided) | `trends.bullet_svg` |
| 3 What changed | flat list, "moved from X to Y (score ...)" | grouped: state changes this week, crossings within 4 weeks, biggest moves (5 points and more), research alerts; each "Credit spreads (macro area): Neutral → Unfavorable (41 → 38), week of 2026-12-04", ▲ better / ▼ worse | `trends.what_changed`, `changes_html` |
| 4 Sector heat table | 4 type groups with history rows | rows under the 6 portfolio clusters (cluster header row, sector under every cluster it maps to), then "Not in a portfolio cluster" and "Market lines"; columns state (cell tinted on one diverging scale, always with the word), 4 and 13 week direction, RS percentile, RS line | `trends.sector_heat_html` |
| 5 Consensus chip | "N markers, mean" | one document is one voice. "1 source (title) · n markers · scores a to b" in grey, never "consensus"; 2 or more: dot strip, n sources, median, spread, split favorable / neutral / unfavorable; "aligned" highlights the row | `markers.chip_html` |
| 6 Rotation | none | 6 clusters: level (mean sector score, centre 0) against 4-week change, 6-week trail, quadrant words, ranking table; benchmark stated (S&P 500 for US lines, STOXX Europe 600 for EU lines). Position only, not a trade signal | `trends.rotation_html` |
| 7 Scorecard | outcome column "0 / 0 / n" | "3 scored: 3 right, 0 wrong; 91 pending (next scoreable on 2026-12-27); 158 not scoreable"; raw list of scored markers; hit rate only from n = 10 | `markers.scorecard_html` |
| 8 Holdings | none | every held name under its cluster (price-trend pill and direction) with the research chip matched on the name; banner "broker export of 2026-09-25, 78 days old" (warning above 14 days) | `trends.holdings_html` |
| Navigation | P-codes | sticky bar (Verdict, What changed, Macro areas, Sectors, Research, Holdings, Budget history, Area charts, Data trust, Start page); panel titles plain, ids in the tooltip; module and input names plain (RatesLiquidity → "Rates and liquidity conditions", VIXCLS → "CBOE VIX"), ids in the tooltip | `dashboard.NAV_LINKS`, `trends.MODULE_LABELS` |
| Footer | "Generated" | run stamp: generated time, newest market week, markers file time, trend panel source, link to the start page | |
| Size | 10.4 MB, plotly inline | 5.6 MB page + one shared `plotly.min.js` (4.8 MB) | `--plotly file` |

## Open

- The page is still far above 0.5 MB (the pane limit named in the review): P5, P11, P12, P9 embed their own data and P0 carries about 2.7 MB of inline SVG. Getting under 0.5 MB needs lazy loading of panels, a redesign.
- Plain names are applied in P0 and in the area-chart titles; other Plotly panels still show ids.
- Research "new / resolved this week" is not in the changes list (the markers file has no ingest date per week).
- Sector rows have no consensus split beyond the chip; holdings match on name tokens, not on ISIN.
