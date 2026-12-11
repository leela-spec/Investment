# RUN-04 pilot: one research item, from source to dashboard panel

Source: `Sources/The Elephant In The Room.md` (Michael Howell, "21. MÄRZ UM 19:37", year not stated). Run date 2026-12-10. Snapshot: `data/exports/snapshots/2026-12-04/snapshot.json`.

## Bottom line

1. The item yields 5 highlight records (2 for Machine A, 2 for Machine B, 1 watch-only); all 5 quotes verify verbatim, with correct line numbers.
2. On the dashboard, the two Machine A records show the author's view next to IPOS's own computed values: duration stance -0.4401, RatesLiquidity 28.0, T10Y2Y 0.22, DGS10 5.08, DFF 4.499 (STALE).
3. Today's code changes no number from these records; only an OPEN sector ACTION would move a tilt (x0.80), and none is filed.
4. Missing for a real panel: a market-implied rate probability (no futures or OIS feed), a next central-bank meeting date (FOMC list ends 2026-12-09), and an observation date per indicator.
5. The source is about 264 days old at ingest if the year is 2026 (inferred, not stated), and no expiry rule exists for null horizons. IPOS places no order; every proposed tilt is information and needs owner approval.

## Records

| id | type | entity | dir | receiver | quote (≤25 words) | line | confidence (source words) | expires_at |
|---|---|---|---|---|---|---|---|---|
| R1 | Rates-path view | Central banks, major markets | up | A | "Bond Markets Think Policy Makers Will Be Forced To Tighten" | 5 | Think / suggests | null (no horizon) |
| R2 | Growth / recession view | Global economy via curve and term premia | down | A | "bond investors expect policy makers to hike rates and potentially push economies towards recession." | 73 | suggests that | null (no horizon) |
| R3 | Sector / asset-class call | Risk assets (equities) | down | B | "expect more volatility and further downward price action." | 127 | expect | null (no horizon) |
| R4 | Sector / asset-class call | Bond duration, short-to-mid | relative | B | "Start to build cash; short-to-mid-duration bonds, and positions in utilities and consumer staples." | 152 | unchanged, reinforced | null (no horizon) |
| R5 | FX / commodity view | Gold and commodities | up | W | "gold and commodities look underpinned." | 152 | look underpinned | null (no horizon) |

Full fields (magnitude, horizon, condition, why_it_matters, source, dates) are in `highlights.json`. R2 carries the source's own number (25 bp narrowing of the US 10-2 spread since early February, line 73), which sits outside the quote.

## Verification

`verify_quotes.py` → `verify_result.json`: **5/5 verified** (exact substring after whitespace normalisation; computed start line equals `quote_line`; each ≤25 words). No record failed. I chose quote spans without markdown emphasis markers (`**`) so that the whitespace-only rule held; spans that cross bold markers (for example the "growth shock" and "25bp" phrases) were left out of quotes.

## Numbers the panel used

All values were read by `build_panel.py`; the log is in `panel_numbers.json`.

| Value | JSON key / file |
|---|---|
| Duration stance -0.4401 | `snapshot.overall.stance_vector.duration` |
| Equity stance +0.4231; growth stance +0.1500 | `snapshot.overall.stance_vector.equity` / `.growth` |
| RatesLiquidity score 27.9961, tilt -0.4401, confidence 64.2 | `snapshot.modules[RatesLiquidity]` |
| EquityRisk score 71.15; GrowthRisk score 57.5 | `snapshot.modules[EquityRisk / GrowthRisk].score` |
| DGS10 5.08, fresh (4w +0.22) | `snapshot.indicators[DGS10].value / .stale / .delta_4w` |
| T10Y2Y 0.22, fresh (4w -0.13, 12w -0.11) | `snapshot.indicators[T10Y2Y]` |
| DFF 4.499, **stale** (4w 0.0) | `snapshot.indicators[DFF]` |
| Regime CHOPPY, scaler 0.5, risk budget 26.924 | `snapshot.regime.label / .risk_scaler`; `snapshot.overall.risk_budget` |
| Macro confidence gate PASS 69.09; open ACTION count 2 | `snapshot.macro_portfolio_decision.gating.*` |
| EQ_vs_RATES contradiction fired 8 of 10 weeks | `snapshot.contradictions[EQ_vs_RATES]` |
| Snapshot as_of 2026-12-04; age 6 days | `snapshot.as_of`; computed |
| Last FOMC date 2026-12-09, passed 1 day ago; next: not available | `configs/calendar.yaml:38-39`; computed |
| Source age 264 days (year inferred) | computed from "21 March" + 2026 |
| Sector multiplier 0.80 | `RUN-02_machine_map.md` B2 row (line 107), read by regex |
| Market-implied hike probability, 2-year yield, recession probability, per-series observation date, next ECB/BoE/BoJ meeting | **not available** (needs fed funds futures or OIS feed; DGS2 series; survey feed; per-series date in the snapshot; extended calendar) |

Read-across (sign comparisons computed by code): the author's tightening view and short-duration preference have the same sign as the negative duration stance; the author's downward equity view has the opposite sign to the positive equity stance, which agrees with the existing EQ_vs_RATES contradiction. The curve flattened over 4 weeks, which matches the author's direction; the curve is not inverted. None of this is a forecast.

## What it would and would not do to the portfolio

- Would not: change any target, the risk budget (26.9), the regime (CHOPPY), the stance vector, or create any order.
- Would (proposed, owner-approved only): show a watch flag with live value and distance; show the source view next to the duration stance as a labelled scenario; add a disagreement line beside EQ_vs_RATES; any tilt capped and expiring (cap size not set).
- Existing code path that could move a number: an OPEN sector ACTION (x0.80); this pilot files none.

## Gaps

1. No market-implied rate probability; no futures or OIS source in the repo (`RUN-02_machine_map.md:154`).
2. Calendar has no FOMC date after 2026-12-09 and no ECB/BoE/BoJ/PBoC meetings (`configs/calendar.yaml:38-39`).
3. Snapshot indicators carry a stale flag but no observation date (`snapshot.json` `indicators[]`; no date key).
4. Source date has no year; ~264 days old if 2026; RUN-03 asks for a default expiry for null horizons but sets none (`RUN-03_best_practice.md:39`).
5. Watch Register panel is text only; no live value or distance (`RUN-02_machine_map.md:135`).
6. No rates or FX cluster for the sector multiplier (`RUN-02_machine_map.md:107`).

Also noted: the snapshot is 6 days old at ingest and DFF is flagged stale, so the "market data shows" column should not be read as live.

## Commands log

```
sed/cat reads of the source, RUN-03 lines 29-47 and 134-152, RUN-02 lines 117-178, snapshot.json structure, calendar.yaml
.venv/Scripts/python.exe -I C:\GitDev\Investment\...\RUN-04\verify_quotes.py   -> 5 / 5 verified
.venv/Scripts/python.exe -I C:\GitDev\Investment\...\RUN-04\build_panel.py     -> panel.html, panel_numbers.json (run twice: wording fixes)
grep checks on panel.html: no "http" (0 matches), no buy/sell wording; "ticket" appears once, in the line stating none are created
```

Files: `highlights.json`, `verify_quotes.py`, `verify_result.json`, `build_panel.py`, `panel.html`, `panel_numbers.json`, `RUN-04.md`. No git command run; nothing outside RUN-04/ written. Privacy: no holdings, ISINs, amounts, weights or tickets used. Layout at 375 px was not rendered in a browser; the CSS is a single column below 760 px with a scrollable table (not visually checked).
