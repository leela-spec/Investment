---
title: "Machine A dashboard: P0 trend panel, state words and research markers"
as_of: 2026-12-12
tags: [machine-a, dashboard, trends, research-markers]
---

# Dashboard P0 (trend panel) and research markers

The dashboard stays the base: `.venv\Scripts\python.exe -I -m ipos.history.dashboard` writes `data/exports/machine-a/dashboard.html` (about 12 MB, one file, takes about 80 s). Owner feedback 2026-12-11: easier to read, do not overcorrect. So there is **no separate page**; P1 to P12 are unchanged except P3 titles. Code: `ipos/history/trends.py` (panel), `ipos/history/markers.py` (markers), `ipos/history/dashboard.py` (wiring). Tests: `tests/test_history_trends.py`. Screenshots: `docs/machine-a/screenshots/`.

## Before and after, per panel

| Panel | Before | After | Why easier |
|---|---|---|---|
| P0 (new, top) | none | Headline (regime, usable budget, change vs 4 and 13 weeks with computed reason, counts), one row per module (state word, 4 and 13 week direction, full-history line, last obs date, flags), sectors, industries and clusters, "Where research is", "What changed this week", legend, details | The answer to "what is favorable, what is not, which way" in one place, with date and source behind every row (`after-p0-top.jpg`) |
| P1 | cells with numbers | unchanged | P0 carries the words; P1 stays the number strip |
| P2 | budget and contributions | unchanged | |
| P3 | 8 line charts, "4w / 12w" arrows | titles add the state in words ("Favorable 69", "No live data"; replay updates it); research markers on each chart; click opens the record (`after-p3-markers.jpg`, `before-p3.jpg`) | The line no longer has to be compared to the grey 40 to 60 band by eye; research is on the same chart |
| P4, P5, P7 to P12 | unchanged | unchanged | not hard to read for the owner's question; kept |
| P6 | research lane: ids, class, status (sparse, `before-p6.jpg`) | unchanged; research now lives in P0 and P3 | the lane has 3 e-mails and 7 items; markers carry 190 dated claims |

## P0 rules (also in its legend)

- State of a 0-100 score: Favorable at 60 and above, Unfavorable at 40 and below, else Neutral (D3 default A, **proposed, not decided**). The budget is judged against its own history (upper and lower quarter). No red-amber-green: blue, grey, brown plus a word.
- Direction = score now minus score 4 or 13 weeks ago: improving at +6 / +12 or more, worsening at -6 / -12, else stable (budget +-3 / +-6).
- A module whose inputs are all seed data shows "No live data" and no state. Stale: build flag, or last observation older than 10 / 21 / 62 days (daily / weekly / monthly); stale page after 9 days; a banner when the warehouse holds newer raw data than the scored history.
- History: weeks of `agg_regime` are live runs (dark line); other weeks come from `backfill_*` (revised data, grey line, since 2010); seed data is dotted. Live-run values replace recomputed ones in their weeks. Without backfill tables the panel reads `history/*.csv`.
- Sectors, industries and the 6 portfolio clusters: state and direction as stored by `ipos.sectors` (score -4..+4, favorable from +2; clusters from +1); the panel does not re-derive them. 4 and 13 week columns show how the stored state changed; the line is relative strength (clusters: mean sector score).

## Research markers

Source: `data/private/machine-c/research_markers.json` (`python -I -m ipos.research.markers`, schema 1.0); the panel reads only that file. Missing file: "No research markers yet", nothing drawn.

- A marker is a coloured circle with its 0-100 value (100 favorable) at its chart date; hollow = date is the ingest date; faint = expired; ring = outcome (solid thick = right, dashed = wrong). Hover: claim, source, date, expiry, quote, outcome. Click: the trace page of the record, else the PDF at its page.
- Per row a chip: "N markers · S sources · mean M". Two or more independent sources aligned favorable or unfavorable highlight the row ("3 sources aligned unfavorable") and lead "What changed". One source is dimmed, never highlighted. Today no target has 2 sources, so no row is highlighted (the 146 records come from few documents).
- Places: P0 rows (dots on the line), P0 details (circles with numbers, last 52 weeks larger, table of claims), P3 charts. Not yet: P5, P11 (index explorer).
- "Where research is": target, markers, consensus, right / wrong / pending. Stock targets have no chart, so no link.

## Missing or open

- D3 bands are not decided; thresholds are constants at the top of `trends.py`.
- Credit history starts 2024-12 (FRED window). Backfill rows are revised data, not what each week published.
- Markers on P5 and P11 charts; marker value does not enter any score (information only).
- The dashboard's other panels force horizontal scroll on a phone (before and after); P0 has its own phone layout.
- Not wired into the weekly run; the README index has no pointer (another session has uncommitted edits there).
