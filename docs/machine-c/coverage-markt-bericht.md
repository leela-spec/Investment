---
type: Analysis
id: IPOS-MACHINE-C-COVERAGE-MARKT-BERICHT
title: "Markt-Bericht 2026-11-29: what the first extraction missed, and the shape a weekly extraction needs"
status: current
as_of: 2026-12-11
---

# Markt-Bericht 2026-11-29: coverage of the first pass vs v2

**Bottom line:** The first pass kept 8 records from 4 of 33 actionable sections. A full dissection finds 44 chunks, 33 of them actionable, and yields **127 records** (all quotes verified by `verify_pdf_quote`). 80 of the 127 (63 %) do not fit the 7 highlight types cleanly: levels on indices and stocks, the author's own trades, analyst targets, deal news, market calls, seasonality, sentiment. Recommendation: **one pipeline with a code router and four small per-kind extractors**, not one prompt (section 5). Records live in `data/private/machine-c/records/2026-11-29-markt-bericht-v2/` (git-ignored; `build_v2.py` there rebuilds everything and exits non-zero on any failed check).

## 1. Counts, first pass vs v2

| Measure | First pass | v2 |
|---|---|---|
| Records | 8 | 127 |
| Actionable chunks with at least one record | 4 of 33 (12 %) | 33 of 33 |
| Pages with at least one record | 4 of 33 (3, 4, 8, 12) | 28 of 33 (none: 1 TOC, 28, 30 image pages, 31 ads, 32 legal) |
| Body text of actionable chunks that had a record | 5.406 of 53.160 characters (10 %) | 100 % |
| Records by chunk kind | macro 7, event 1 | single stock 40, macro 27, index 25, sector 17, event 17, other 1 |
| Quotes verified (`verify_pdf_quote`, page and sha256) | 8 of 8 | 127 of 127 (aggregate: 153 of 153 with R1-R3) |
| Fit to the 7 types | 7 native, 1 forced (S&P 200-day level filed as `sector_call`) | 47 native, 69 nearest, 11 forced |
| Dated records expired before ingest (2026-12-11) | 1 of 2 (the other expires that day) | 14 of 18 (1 more expires that day) |

Body text: 67.076 characters after removing letterhead lines; every character sits in exactly one chunk (code asserts it). 13.916 characters (21 %) are dropped with a reason: TOC, legal text, ads, recap facts, one image page.

## 2. Coverage table (chunk ledger: `chunks.json`; recs = first pass → v2)

| Chunks | Pages | Kind | Recs | Routed to / dropped with reason |
|---|---|---|---|---|
| C01 cover, TOC | 1-2 | other | 0 → 0 | dropped: navigation |
| C02 weekly recap (closes, VIX, Bitcoin) | 2 | index | 0 → 0 | dropped: facts only; cross-check (S&P 7.297,49 vs snapshot SPX 7297.07) |
| C03 Nvidia: Huang back, brokers, credit watch | 2 | stock | 0 → 4 | P_WATCH, A8, B7 (Nvidia is held) |
| C04 Wednesday reversal (oil, AI financing) | 2-3 | macro | 0 → 2 | A3, A8, A4 |
| C05 US data (GDP, PCE, PMI) | 3-4 | macro | 2 → 4 | A3, A8, A10 |
| C06 Fed, yields, dollar, gold | 4 | macro | 3 → 7 | A3, A7, A2, A1 (GOLD, DGS10) |
| C07 "2026 is not 2018", VIX turn | 4-5 | macro | 0 → 4 | A3, A7, P_INDIC (VIXCLS) |
| C08 earnings season, forward P/E | 5-6 | sector | 0 → 3 | A4, B2, A8 |
| C09 headlines (CrowdStrike-Zscaler, Estonia) | 6 | sector | 0 → 3 | A4, P_WATCH, P_EVENTS |
| C10 sentiment (CNN, AAII) | 6-7 | macro | 0 → 3 | A8, A11, P_HIGHLIGHT |
| C11 author's weekly conclusion | 8 | macro | 2 → 5 | A4, A7, A1 (SPX 7.354) |
| C12 semiconductors vs the 1990s | 9-11 | sector | 0 → 8 | A4, B2, B7, A7 |
| C13-C15 week ahead: data, politics, corporate | 12-13 | event | 1 → 17 | A9, P_EVENTS (4 of 17 match the calendar) |
| C16 holiday shopping | 13 | sector | 0 → 3 | A4, P_WATCH |
| C17 outlook | 13 | macro | 0 → 2 | A7, A8 |
| C18 sector table | 14 | sector | 0 → 0 | dropped: performance facts, no forward claim, no sector series |
| C19-C23 five indices (NDX, RUT, SPX, Dow, DAX) | 14-16 | index | 0 → 18 | A1, P_INDIC, A8 (chart-line candidate) |
| C24, C26 seasonality, Santa rally, year-end | 17-18 | index | 0 → 7 | A8, A11 (seasonal prior) |
| C25 signature | 18 | other | 0 → 0 | dropped |
| C27-C35 nine open positions | 19-27 | stock | 0 → 34 | P_WATCH, A8, B7 |
| C36 closed positions | 28 | stock | 0 → 0 | dropped: one sentence "none closed" plus an image |
| C37 new order (Nebius swap) | 29 | stock | 0 → 2 | P_WATCH, A8 |
| C38 depot table | 30 | stock | 0 → 0 | dropped: image only, needs OCR or vision (this is the full position list) |
| C39 tips, broker links | 31 | advertising | 0 → 0 | dropped: referral ads |
| C40, C41, C43, C44 risk text, disclaimer, imprint | 32-33 | other | 0 → 0 | dropped: legal; C41 calls the format a "Werbemitteilung" |
| C42 § 34b disclosure | 33 | other | 0 → 1 | P_WATCH (author holds Microsoft long) |

## 3. Instruments found (57 names; code searches the chunk text)

- 7 indices (S&P 500, Nasdaq 100, Nasdaq Composite, Russell 2000, Dow Jones, DAX, VIX), Dollar-Index, Gold, Brent, Bitcoin, 45 stocks, SpaceX (private).
- 9 carry ids printed in the PDF (checked by code): Bitcoin (MH0085), Amazon (906866, VM44KE), Nebius (A1JGSL, VY6GL4, BE4X02, DE000BE4X024), Nvidia (918422, MN71YY, MN71Z2), Tesla (A1CX3T, SW9HZT), AppLovin (A2QR0K, FG4MJ3), Siemens Energy (ENER6Y, WB2C93), adesso (A0Z23Q, MR3FNR), Rheinmetall (703000, UM1L1X).
- Known to IPOS (`configs/portfolio_mapping.yaml`): Nvidia, Nebius, Broadcom, Micron, Palo Alto Networks, Lumentum, Bitcoin; Gold and Brent as commodity products. Unknown to IPOS: Amazon, Tesla, AppLovin, Siemens Energy, adesso, Rheinmetall, Microsoft, CrowdStrike and the rest.
- Snapshot has a price series for 6: SPX, NDX, RUT, DAX, VIXCLS, GOLD. No series for any single stock, Dow Jones, Nasdaq Composite, Dollar-Index, Brent.

## 4. Proposed new types (the 7 types fit 47 of 127 records)

| Type | n | Evidence (first record, chunk, page) | Why the 7 types fail |
|---|---|---|---|
| `chart_levels` | 29 | R-MB2-H66 NDX support zone 26.000, resistance 27.500 (C19, p14); R-MB2-H34 S&P 200-day 7.354 (C11, p8) | support, resistance, target, invalidation are numbers on one instrument; the first pass forced H6 into `sector_call` |
| `position_setup` | 12 | R-MB2-H92 Bitcoin turbo -78,91 %, no stop (C27, p19); R-MB2-H125 Nebius swap, cap 90 USD (C37, p29) | the author's own ticket; stop and target are certificate prices in EUR, not stock prices (`level_basis`) |
| `corporate_event` | 11 | R-MB2-H1 Huang back as CEO (C03, p2); R-MB2-H120 Rheinmetall cuts 2030 revenue target (C35, p27) | a fact about one company, not an idea; undated, so not `dated_risk_event` |
| `analyst_rating` | 8 | R-MB2-H2 three brokers upgrade Nvidia; H121 Jefferies Buy, target 1.100 for Rheinmetall (C35) | third-party view with a target; needs `claim_by` |
| `market_call` | 7 | R-MB2-H32 buy dips to early December if the indices regain broken levels (C11, p8); H39 Pies: cut risk if the Fed hikes (C12, p11) | broad-market direction with condition and invalidation; no sector cluster fits |
| `seasonality_stat` | 7 | R-MB2-H72 Russell: early January effect from mid-December (C20, p15) | base rate with a calendar window |
| `sentiment_reading` | 3 | R-MB2-H28 CNN Fear and Greed 25 (C10, p6) | gauge plus the author's contrarian reading |
| `valuation_reading` | 3 | R-MB2-H22 S&P forward P/E 17,1 vs 19,8 (C08, p6) | fundamental gauge, no IPOS module |

Added fields (documented in `EXTENSIONS.md`): `chunk_id`, `proposed_type`, `type_fit`, `claim_by`, `levels` (value parsed by code from text copied from the PDF), `instrument` (ids as printed), `level_basis`; landing `proposed_slot`: `A12 chart_line_candidate` (24 rows), `B10 watchlist_candidate` (19), `A13 seasonal_prior` (7), `P_SENTIMENT` (3), `P_VALUATION` (1). None exists in `CONTRACT.md` section 4 or in code.

## 5. Recommendation: one router, four per-kind extractors

The report's own structure decides it. 52 of 127 records (41 %) come from two **templated** groups: five index paragraphs (C19-C23: same moves each, support, resistance, target, trend state) and nine position pages (C27-C35: one commentary paragraph plus one product table with `Gekauft am ... Aktueller Stopp ... Gewinnziel`). Headings are stable (`ZUM <INDEX>:`, `<NAME> (LONG) | BASISWERT`, `DIE KOMMENDE WOCHE`), so **code routes** them and code can parse the product tables with a regex; the LLM is needed only to pick levels out of prose. The other 75 records come from judgement prose (macro, sector, week-ahead, news). One macro-only prompt capped at 8 claims is what produced the first result.

- **Stage 1, code:** chunker (heading anchors, page ledger, image-only pages flagged), router (heading rule to kind), quote gate.
- **Stage 2, four extractors with their own schema:** macro and sector prose; index levels; stock page (commentary plus table); dated events. Shared: record contract, `verify_pdf_quote`, number check against chunk text and snapshot.
- Not worth a separate extractor yet: seasonality, sentiment, valuation (13 records, same prose reader as macro).

## 6. One user story per kind

- **Macro:** Monday the operator opens the macro panel and reads "Chartzeit: Fed +25 bp on 9 Dec, almost certain (CME FedWatch); IPOS duration stance -0.44 points the same way" next to growth: "GDP 4,3 %, services PMI down to 54,7".
- **Index:** Monday the Indicators table shows SPX 7.297 beside the source's 200-day line 7.354 (SPX 0,77 % below it) and DAX 25.917, 17 points above the top of the source's 25.650-25.900 resistance zone, the first condition for the 26.400 target (R-MB2-H81); both from the 4 Dec snapshot, one close, no confirmation. NDX 26.000 shows as a chart-line candidate to draw.
- **Stock (held):** Monday the Watch Register shows Nebius: support 75,50 USD, death cross, "author swaps his certificate Monday, cap 90 USD, buys near 51,57 EUR", thesis "revenue +571 %", beside the TECHNOLOGY_AI action row.
- **Stock (not held):** Rheinmetall appears as a watchlist candidate: 800 EUR resistance, 2030 revenue target cut, Jefferies Buy 1.100. No order, no holding assumed.
- **Sector:** the Contradictions panel shows that Chartzeit says "buy dips" (p8) while its own cited strategist says "reduce risk when the Fed moves from pause to hikes" (p11), with a hike on 9 Dec.
- **Event:** Sunday evening the Events panel lists ISM 1 Dec (55,0 expected), payrolls 4 Dec (90.000), Huang hearings 1 and 3 Dec, 11 Dec funding deadline, 10 Jan truce end, 25 Jan tariff hearing; the calendar already holds 4 of 17.

## 7. Owner decisions (the build does not wait for them)

1. **Non-held names.** Rheinmetall, Tesla, AppLovin, adesso, Amazon and Siemens Energy are unknown to IPOS. Should a name from research alone appear on a "candidates" list on Monday, or only names the owner holds or already watches?
2. **The author's tickets.** The Nebius swap and the stops, targets and caps of the nine open positions are information about what the author did. Show them as "author's position" lines, or drop them? IPOS never trades either way.
3. **Timing.** The report is dated Sunday 29 Nov; ingest ran 12 days later, so 14 of 18 dated records had expired. Should Machine C run when the mail arrives, not weekly?

## 8. Evidence and gaps

- Code checks in `build_v2.py`: anchors found in order, page coverage, quote via `verify_pdf_quote`, every magnitude number, horizon, condition and level text found in the chunk (88 levels; 61 also inside the quote), instrument ids found in the PDF, weekday dates resolved by code (Friday 2026-12-04 matches snapshot event), `aggregate.py` 153 of 153 verified, 0 errors, 35 warnings (landings marked BUILD where the slot exists but this entry needs a new calendar row or series).
- Not covered: charts (128 images), pages 28 and 30 images, and the text cut off in C37 (the sentence on page 29 ends mid-word; table says valuation date 17.09.2026, text says 2027; recorded in R-MB2-H125).
- `trace_page.py` reports "loaded by the weekly run: 0": nothing from this document reaches the weekly report yet.
