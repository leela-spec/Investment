# AGG: routes R1, R2, R3 on one page

## Bottom line

- 18 records from 3 sources, 90 landings into 21 slots; the page is `research_flow.html`.
- 16 records land somewhere today, but 7 of those land only as a note or label (slots A8, P_WATCH, B3, B7, B9); 9 reach a working check or panel.
- 17 records need something built; 2 have no working landing. Landings: 38 EXISTS, 3 UNUSED, 49 BUILD.
- 8 records are already expired on 2026-12-10 (R2-H3, R2-H5, R3-H1, R3-H2, R3-H3, R3-H4, R3-H5, R3-H6); 10 carry no expiry date; 0 are active with a date. The owner must set a default expiry before any landing may affect a number.
- The policy-rate path has 4 different directions across the 3 sources (up 1, neutral 1, down 2, relative 1); the calendar has no FOMC date after 2026-12-09. Top missing feed: Market-implied rate path (fed funds futures / OIS / SOFR / 2-year yield) (4 records).

## Counts

| Count | Value |
|---|---|
| Records per route | R1 5, R2 7, R3 6 |
| Records per highlight type | rates_path 7, inflation 0, growth_recession 1, sector_call 4, single_name_idea 2, dated_risk_event 1, fx_commodity 3 |
| Landings per slot | A1 3, A2 4, A3 12, A4 3, A6 1, A7 7, A8 9, A9 3, A10 9, A11 1, B2 3, B3 1, B5 1, B7 1, B8 1, P_CONTRA 3, P_DECISION 1, P_EVENTS 1, P_HIGHLIGHT 11, P_INDIC 3, P_WATCH 12 |
| Landings per consumer | MachineA 45, MachineB 7, Report 31, Owner 0, Scorecard 7 |
| Landings per status | EXISTS 38, UNUSED 3, BUILD 49 |
| Landings per machine group and status | Machine A: EXISTS 14, UNUSED 3, BUILD 35; Machine B: EXISTS 5, UNUSED 0, BUILD 2; Report: EXISTS 19, UNUSED 0, BUILD 12 |
| Expiry at ingest | EXPIRED 8, NO DATE 10, ACTIVE 0 |
| Distinct owner decisions | 20 on 28 landings |

Source of every count: `aggregate.json` key `counts`.

## Verification and contract check

- Quotes verified: 18/18 (whitespace-normalised exact match; markdown: quote starts on the locator line; transcript: quote inside the named segment and t_start equal; max 30 words).
- Verification failures: none.
- Contract validation: 0 errors (field presence, enums, slot IDs, record/landing pairing, ISO dates, 30-word cap).
- Warning: R1-H3/P_CONTRA: landing BUILD but contract slot status is 'EXISTS'
- Warning: R3-H2/A9: landing BUILD but contract slot status is 'EXISTS'
- Route discrepancy: GOLD series IS in the snapshot (value 3783.3, stale False); route R1 says no gold series is wired. Only the real-yield series is absent.

## Ranked missing list (de-duplicated across routes)

| # | Missing | Records | Slot IDs |
|---|---|---|---|
| 1 | Market-implied rate path (fed funds futures / OIS / SOFR / 2-year yield) | 4: R1-H1, R2-H3, R3-H1, R3-H3 | A2, P_HIGHLIGHT |
| 2 | Price history at the source date or resolve date | 3: R1-H3, R3-H4, R3-H5 | A10 |
| 3 | Horizon in the source (source gives none; owner default needed) | 3: R1-H1, R1-H2, R1-H3 | A10 |
| 4 | Single-name / instrument price series (registry holds indices and macro only) | 2: R2-H6, R3-H6 | A10, B2 |
| 5 | Fresh policy rate (DFF is flagged stale) | 2: R2-H3, R3-H1 | A10, A2 |
| 6 | Semiconductor price or crowding series | 1: R2-H4 | B2, P_HIGHLIGHT |
| 7 | US 30-year yield series (DGS30) | 1: R2-H2 | A1, P_HIGHLIGHT |
| 8 | Earnings-date feed (calendar holds macro dates only) | 1: R2-H5 | A9 |
| 9 | ECB policy rate / euro-area short yield | 1: R3-H3 | A2 |
| 10 | Gold price / real-yield baseline | 1: R1-H5 | P_HIGHLIGHT |
| 11 | Next central-bank meeting date (calendar ends at the last FOMC entry) | 1: R1-H1 | P_HIGHLIGHT |
| 12 | Date of a named policy event the source does not date (chair nomination) | 1: R3-H2 | A9 |
| 13 | Per-series observation date (snapshot carries a stale flag only) | 1: R1-H2 | P_INDIC |
| 14 | Owner-approved ACTION filing in the register | 1: R1-H5 | B2 |

Slots to build, ranked by records:

| Slot | Records |
|---|---|
| A3 | 12: R1-H1, R1-H2, R1-H3, R1-H4, R1-H5, R2-H1, R2-H2, R2-H3, R2-H4, R2-H6, R3-H1, R3-H2 |
| P_HIGHLIGHT | 11: R1-H1, R1-H2, R1-H4, R1-H5, R2-H1, R2-H2, R2-H3, R2-H4, R2-H5, R3-H1, R3-H2 |
| A10 | 9: R1-H1, R1-H2, R1-H3, R2-H3, R2-H6, R3-H1, R3-H4, R3-H5, R3-H6 |
| A7 | 5: R1-H2, R1-H3, R3-H1, R3-H3, R3-H4 |
| A2 | 4: R1-H1, R2-H3, R3-H1, R3-H3 |
| A4 | 3: R1-H1, R1-H4, R3-H2 |
| A6 | 1: R1-H2 |
| A9 | 1: R3-H2 |
| B5 | 1: R2-H5 |
| B8 | 1: R2-H6 |
| P_CONTRA | 1: R1-H3 |

## Commands log

```
cat CONTRACT.md; cat R1..R3/highlights.json landing.json; tail R1..R3/R<n>.md; read RUN-04/build_panel.py, verify_quotes.py
python3 -c (read-only) on snapshot.json: keys of indicators, modules, overall, regime, events, macro_portfolio_decision.gating
python3 aggregate.py            # exit 0; wrote aggregate.json, printed the counts
python3 build_page.py           # wrote research_flow.html and AGG.md from aggregate.json
```
Interpreter: system `python3` (standard library only); the repo `.venv` was not touched. No git command, no write outside `runs-out/AGG/`.
