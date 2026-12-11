---
title: "Machine A trend page: what is favorable, what is not, which way is it moving"
as_of: 2026-12-11
tags: [machine-a, dashboard, trends]
---

# Trend page (`trends.html`)

**Command:** `.venv\Scripts\python.exe -I -m ipos.history.trends` writes `data/exports/machine-a/trends.html` (about 7 MB, inline SVG, no JavaScript, no network). Code: `ipos/history/trends.py`. Tests: `tests/test_history_trends.py`. Read-only on the warehouse; if a pipeline run holds the write lock the command retries for about a minute, then stops with a clear message.

## Audit of the 12-panel `dashboard.html` (2026-12-11, from `ipos/history/dashboard.py`)

- Can read: risk budget over time (P2), 8 module small multiples (P3), 22-series heat strip (P5), data trust (P7), week replay (P8), placeholder marks everywhere.
- Cannot read in 10 seconds: no explicit favorable or unfavorable word (only a light 40/60 ribbon "D3 default"); direction is a hover number, not a label; no sectors or industries; no list of what changed; stale data shows as a hatch or tag inside a panel; 8 MB with 12 panels.
- Dates and sources are present per panel. They are not on each tile.

## Sections, top to bottom

1. **Headline:** regime (since when, 4 and 13 weeks ago), usable risk budget = base x regime scaler, change versus 4 and 13 weeks with a computed reason (the two modules whose contribution moved most), count of favorable / neutral / unfavorable modules and sectors, live versus seed inputs.
2. **Macro forces:** one row per module (state, 4 and 13 week direction, sparkline of the full history, oldest input date, flags); click a row for its inputs (same format). Weakest and strongest live input named.
3. **Sectors and industries:** from the `sector-trends` tables (`v_sector_latest`, `sector_weekly`, `cluster_weekly`). State and direction are the stored ones of the sector rule (score -4..+4, favorable from +2); the page does not re-derive them. Direction columns show how the stored state changed 4 and 13 weeks ago. Sparkline = relative strength against the benchmark. Absent tables give "not built yet", never fake rows.
4. **Research pressure:** per sector cluster and index, count of current Machine C records by direction (`resolved.json` joined to `highlights.json`); expired records are left out; undated ones are counted and said so. Cluster rows show the price trend of the cluster beside the count.
5. **What changed this week:** regime change, state flips (modules, inputs, sectors), one-week moves of 3 points or more, budget move, then 4-week flips.
6. **Details** (anchor of every name): score chart with history and the bands, source, last observation date, ingest date, raw value chart (inputs), inputs of a module, sector facts and charts.

## Rules (also in the page legend)

- State of a 0-100 score: favorable at 60 and above, unfavorable at 40 and below, else neutral. This is the D3 default A, **proposed, not decided** (`decision-d3-bands.html`). The budget is judged against its own history (upper quarter, lower quarter), as D3 recommends. No red-amber-green (DD-02): blue and orange plus a word.
- Direction: score now minus score 4 / 13 weeks ago; improving at +6 / +12 points, worsening at -6 / -12 (about the median absolute move of module scores); budget +-3 / +-6. Improving always means more supportive.
- A module with only seed inputs shows "No live data" and its score as "seed"; no state is claimed on seed data.
- Stale input: build flag, seed lineage, or last observation older than 10 / 21 / 62 days (daily / weekly / monthly). Stale page: newest week more than 9 days old, or the warehouse holds raw data newer than the scored history.
- Live versus backfilled: weeks in `agg_regime` are live runs (dark solid line); other weeks come from `backfill_*` (revised data, grey line); seed data is dotted. Live-run module scores and budget replace the recomputed ones in their weeks. Without backfill tables the page falls back to `data/exports/machine-a/history/*.csv`.

## Missing or open

- D3 bands are not decided; thresholds are constants at the top of `trends.py`.
- Backfill history starts 2010; HY_OAS and IG_OAS only 2024-12 (FRED window), so Credit shows a short line. Module membership changes by week (`n_series`).
- Backfill rows are revised data, not what each week published; sectors have no live/backfill split (recomputed each run).
- Module key-series weights are not on the page (not stored in `backfill_series`).
- Research rows have no link to the macro series; index records show no trend state (only clusters do).
- Not wired into the weekly run; `docs/machine-a/README.md` has no pointer yet (another session has uncommitted edits there).
- Few live weeks are stored in `agg_*` so far; the dark live line is short until more weekly runs accumulate.
