---
type: DestinationMap
id: IPOS-MACHINE-C-DESTINATION-MAP
title: "Machine C destination map: where each kind of research must land, what exists, what the operator sees"
status: current
as_of: 2026-12-11
---

# Destination map (read-only analysis; no code changed)

**Bottom line:** Of 10 kinds of research content, **none reaches the operator from a document today**. Seven destinations exist as code; only the register panel, the sector tilt and the events panel render anything, and none reads a Machine C record. Stocks are the widest gap: the Markt-Bericht names 9 stocks and 5 indices with levels, stops and targets, but the test run stored 8 macro records and **excluded pages 19-29** (`R-MB.md`), the contract has **no slot** for an instrument, a level or a watchlist entry (`orchestration/machine-c-runs/CONTRACT.md:58-84`), and the join key between research and holdings (WKN) is read by no research code (`grep -rniE "wkn" ipos` hits only `email_adapter.py:65-69,227` and `pp_adapter.py`). Status words: **WORKS** (ran or read in code this session), **EXISTS** (container in code, nothing feeds it from research), **MISSING** (no code).

## 1. Kind x destination (W = works, E = exists not wired, M = missing)

| Kind (example, Markt-Bericht 2026-11-29) | B holdings/decision | Register | Chart lines | Alert universe + rules | Machine A | Report panel | Calendar |
|---|---|---|---|---|---|---|---|
| Macro view (Fed +25 bp 9 Dec, p4) | M | E (mail only) | - | - | E A4/A7 slots, helper missing | M `P_HIGHLIGHT` | W FOMC list, ends 2026-12-09 |
| Rates/inflation (10y 4,93; PCE 3,8; p3-4) | - | E | - | E TRACK wave 1 covers Yahoo class-a series only; DGS10/T10Y2Y rules are a later wave (`track.py:1-8`) | E A1 threshold unread; DGS2/PCE feeds M | M | - |
| Index view with levels (Nasdaq 100 26.000/27.500; DAX 24.550, 25.650-25.900; p14-16) | - | M | M (lines come only from TickView) | W for SPX, NDX, RUT, DAX via TRACK; Dow M | E A1 | M | - |
| Single stock setup (Rheinmetall 800 EUR resistance, Siemens Energy 123,90/137,76; p25-27) | E sector x0.80, 0 hits | W crude, mail trade box only | M | M (6 of 9 named stocks not in universe) | - | M | - |
| Sector call (Technology leads, p8) | E B2, English keyword + OPEN ACTION only | E | - | - | M no sector series | M | - |
| Commodity/FX/crypto (Bitcoin support 55-56k, p19) | E Commodities module | W crude (EUR/USD ACTION exists) | M | W GOLD, WTI, COPPER, EURUSD; Bitcoin M | E | M | - |
| Dated event (Nvidia hearing 1+3 Dec, Tesla AGM 3 Dec, funding 11 Dec; p12) | M gate B5 | - | - | - | E A9 | W events panel | E owner pastes dates; no earnings |
| Watchlist mention (Nebius new order, p29) | - | W crude | M | E owner edits YAML | - | E register panel | - |
| Research on a held stock (Nvidia, Nebius, Lumentum) | **M** | M | M | E `in_holdings` flag, no reader | - | M | - |

## 2. Destinations: needs, evidence, operator view

| Destination | Fields it needs from a record | Status and evidence | Operator sees today / would see |
|---|---|---|---|
| **B holdings and decisions** | instrument key (ISIN/WKN/ticker), headline, levels, source+page, expiry, direction | EXISTS at sector level only. `decision.py:147-161` loads only OPEN ACTION items; `:270-295` maps free text to a sector by keywords; `:352-356` multiplies the sector by 0.80; `action_matrix.py:194-198,249-277` carries `active_register_items` per holding and has **no per-instrument research field**. Probe (`.venv\Scripts\python.exe -I`, `compute_sector_tilts`, ISIN of Nvidia and Nebius held): topics `NEBIUS`, `NVIDIA`, `Nebius (WKN: A1JGSL)`, `BITCOIN`, `GOLD`, `Halbleiter`, `S&P 500` -> **0 sectors hit**; only `Technologie`, `SEMICONDUCTOR`, `TECHNOLOGY_AI` hit | Report "Action Matrix" table (`html.py:522-545`, md `report.py:92`): name, sector, current, target, action, stop policy, **notes = code template**. Would show a "Research" cell per holding (display only) |
| **Register** (`data/action_watch_register.json`) | topic, condition, reason, evidence ref; typed fields (direction, horizon, expiry, levels) absent | WORKS for text notes: `register.py:88-99` upsert, `schemas.py:59-71 WatchItem` (one float `target_threshold`, no expiry/direction/instrument key). Mail trade box creates ACTION `email_adapter.py:226-229` (label "Bitcoin (USD) (WKN: MH0085)") with the stop stored in `target_threshold` (`:258`). PDF never found: `ingest.py:105` accepts only json/yaml. `ingest.py:295` **replaces a stock name by its sector** for ACTION items | Report panel `html.py:747`, md `report.py:143`: 7 items today, 2 year-old trade ideas, 4 demo/test |
| **Chart lines** (`ipos/alerts/lines.py`) | symbol (in universe), level or two points, kind, label | MISSING for research. Lines are read **only** from TickView's SQLite, read-only (`lines.py:1-8`, spec R-LINES-02); `Line` has no research source (`models.py:46-62`). Pipeline itself works (685 tests per handover); the owner has drawn **0 real lines** and **no Telegram message has ever arrived** (`HANDOVER_CHART_ALERTS_CONTINUATION_2026-12-09.md` section 2, items 2 and 4) | Hourly Telegram digest: "line touched/crossed" (not live). `cli.py:186 week-report` |
| **Alert universe + rules** (`configs/alert_universe.yaml`) | Yahoo symbol, calendar (XNYS/XNAS/XETR), name, `in_holdings` | WORKS, owner-edited: `config.py:48-94` validates, `ops.py:89-97` reloads every run, `needs_owner_check: true` entries are skipped (`config.py:93`). Probe: 23 active, **3 skipped (NBIS, KPTI, NVO)**. Universe has NVDA, LITE, NBIS(skipped), ^GDAXI; **no** AMZN, TSLA, APP, ENR.DE, ADN1.DE, RHM.DE, ^GSPC, ^NDX, ^DJI, BTC-USD. Registry series SPX, NDX, RUT, DAX, GOLD, COPPER, WTI, VIX, EURUSD run the same rules via TRACK wave 1 (`indicator_universe.yaml:18-27`, `registry.yaml:201-328`) | Playbook rule events (MA200, trend, drawdown, 37 rules, `rules/catalogue.py:11-24`) per symbol in the digest. A named stock outside the file gets nothing |
| **Machine A indicators/slots** | series id, threshold, date, direction | Registry values WORK (Indicators table). A1 `target_threshold` has writers, **no reader** (`grep target_threshold ipos`); A7 helper missing (`contradictions.py:31 _ALLOWED_FUNCS`, 10 names, none reads records); no DGS2, PCE, Dow, Bitcoin, sector price series (`registry_120.yaml:291` candidate DGS2) | Indicators table only. Level distance lives only on the owner page (`AGG/aggregate.py resolve()`: S&P 7297.07 is 56.93 pts / 0.774 % below 7.354) |
| **Weekly report panels** | any record, typed | MISSING for records. `P_HIGHLIGHT` block: 0 hits in `ipos`, `tests`, `configs`. Register panel and Action Matrix are the only research-adjacent panels | see 3 |
| **Calendar** (`configs/calendar.yaml`) | name, category, date list | WORKS: `econ_calendar.py:37-38` (`dates` rule), `:42-70` window this+next week, panel `html.py:415-417`, md `report.py:170-172`. FOMC list ends 2026-12-09 (`calendar.yaml:35-38`). Nothing writes it from a record; no earnings/hearing entries | Events table, only for dates the owner typed |

## 3. Stocks: how a named stock becomes (a) watchlist, (b) chart alerts, (c) holding note, (d) universe instrument

Real inputs (Markt-Bericht, `extracted_text.txt`, pages): **Nvidia** (p22: levels 165 and 150 USD, average target 248, 1+3 Dec hearings), **Nebius** (p21: support 75,50, 52w low 73,52; p29: author closes certificate, new discount certificate cap 90 USD), **Lumentum** (p12: acquisition by Marvell, Marvell reports Tuesday), **Rheinmetall** (p27: 800 EUR resistance, Jefferies Buy target 1.100), **Siemens Energy** (p25: 123,90 and 137,76, double bottom 110,92/111,38), **Amazon** (p20: break above 275), **Tesla** (p23: target 419,47), **AppLovin** (p24: 200-day line at 399,21), **Adesso** (p26: Hold target 95). Held per `configs/portfolio_mapping.yaml:32-86`: Nvidia, Nebius, Lumentum; not held: the other six. Join key: Markt-Bericht "BASISWERT: 918422" equals the WKN column of the Smartbroker export row for NVIDIA Corp (`data/inbox/archive/portfolio_smartbroker.csv`), so a WKN join is possible; `pp_adapter.py:314` resolves ISIN > ticker > WKN > name.

| Step | Today | Needed |
|---|---|---|
| 0 Resolve name to instrument | MISSING. Text "NVIDIA (LONG) BASISWERT 918422" has no code path to ISIN `US67066G1040` or `NVDA` | `instrument` record fields: `wkn`, `isin?`, `yahoo_symbol?`, `name`; resolver over broker CSV WKN column + `portfolio_mapping.yaml` + `alert_universe.yaml`; unresolved list shown to the owner |
| (a) Watchlist entry | Crude: mail trade box only (`email_adapter.py`); the PDF yields one letterhead note (test run). Records could land in the register, but `WatchItem` has no instrument key, expiry or levels (`schemas.py:59-71`) | New record kind `instrument_view` (author, page, quote, levels, setup, expiry) displayed in a "Research candidates" panel; register not needed for v0 (typed fields blocked by owner decision 1 and by the one-owner rule for `register.py`) |
| (b) Chart-level alerts | MISSING. Symbol must be in the universe, then lines only from TickView | **Owner D1 (2026-12-11): IPOS draws the line.** New second line source: Machine C `levels` file (symbol, value, kind, label 'research', source+page, expiry) read by LINES next to TickView drawings; changes the R-LINES-02 / `lines.py:1-8` scope (spec edit first). Stop-gap until built: report block 'levels to draw in TickView' |
| (c) Note beside an existing holding | MISSING. 0 of 7 probe topics reach the stock row; the Nvidia row shows `HOLD` plus a code template | After step 0: 'Research' cell in the Action Matrix row (`html.py:522`, `report.py:92`): headline, levels, expiry, source+page. **Owner D3: research may also move weights**, so step 2 needs an instrument-level multiplier with caps and expiry; today's x0.80 (`decision.py:352-356`) is sector-wide and penalty-only, and a bullish idea would penalise its own sector. Ship display first |
| (d) Instrument in alert universe | EXISTS, manual. Owner edits YAML; NBIS skipped; 6 named stocks absent | Generate `proposed additions` (symbol guess, calendar, `needs_owner_check: true`) from unresolved records; the owner confirms by editing; reuses the existing skip rule (`config.py:93`) |

## 4. Ranked builds (operator value first)

| # | Build | Size | Needs | Operator sees |
|---|---|---|---|---|
| 1 | **Record loader + PDF-aware verifier + instrument fields** (S1; add `page`/`sha256` locator branch; add `instrument`, `levels`, `setup` fields and re-extract pages 19-29 of the Markt-Bericht) | M | nothing (`aggregate.py:270,327` crash on PDF locators) | nothing yet, but unblocks 2-8 |
| 2 | **Instrument resolver** WKN/ISIN/name to holding flag, Yahoo symbol, sector, universe status | S-M | 1 (fields); broker CSV, `portfolio_mapping.yaml`, `alert_universe.yaml` | "Unresolved names" list |
| 3 | **Research cell on holdings** in the Action Matrix (html and md), then **per-instrument weight effect** (owner D3) with caps, expiry and a policy for bullish views | M, then L | 1, 2; expiry (owner decision 1); Machine B policy OD-2 | Nvidia, Nebius, Lumentum rows carry the source view, levels, expiry; later a stated weight effect |
| 4 | **Research candidates panel** (named stocks not held: levels, author's stop/target, expiry, source words; `FEED MISSING` visible) = `P_HIGHLIGHT` stock half | M | 1, 2 | Rheinmetall, Siemens Energy, Amazon etc. appear in the weekly report |
| 5 | **Universe proposals** (stocks named in research, not in universe) and the NBIS/KPTI/NVO decision | S | 2; owner edit | "Add to alert universe?" list; chart rules start for confirmed symbols |
| 6 | **Research-level line source in LINES** (owner D1: IPOS draws it; spec edit of R-LINES-02 scope first); stop-gap: 'levels to draw in TickView' block (S) | L (S stop-gap) | 5 (symbol must be in universe); spec change | Hourly alert when price nears a research level, labelled 'research' |
| 7 | **Dated events proposals** (11 Dec funding, 1+3 Dec hearings, earnings) printed for the owner to paste into `calendar.yaml`; add category `earnings` | S | 1; owner dates (agent never invents) | Events panel lists them |
| 8 | **Index/commodity level distance** beside Indicators (SPX/NDX/RUT/DAX/GOLD/WTI/EURUSD; add Dow, Bitcoin) + A1 reader | M | 1; registry change set (shared with Machine A D1) | "S&P 500: 56.93 pts below source's 7.354 200-day line" |

Guard to land with 3: stop `ingest.py:295` turning a stock ACTION into a sector penalty; keep `OrderTicket` (`order_staging.py:45`) free of research (information-only rule); a research weight effect must show 'from research' in the rationale and never create a ticket.

## 5. Contract gaps found (CONTRACT.md sections 2-4)

- Record fields missing: `wkn`, `isin`, `yahoo_symbol`, `instrument_name`, `levels[]` (`kind` support/resistance/target/stop, `value`, `unit`, `timeframe`), `setup` (author's entry/stop/target, labelled as source words), `vehicle` (owner D2: author's certificate WKN, cap, entry, evaluation date, stored as source words beside the stock's levels), `held` (derived by code, never by the LLM).
- Slots missing: `W1` watchlist, `L1` chart level, `U1` universe proposal, `B-note` holding note, `E1` event proposal, `P_HOLDINGS_RESEARCH`, `P_CANDIDATES`.
- Rule conflict: `CONTRACT.md:96` forbids "no order, ticket or buy/sell instruction anywhere" and `:94` forbids holdings names; both blocked extracting pages 19-29. Owner ruling 2026-12-11 allows holdings and trade recommendations in the repo (`AGENTS.md`), so the contract needs a line: author's setup stays as attributed source words, never an IPOS instruction.

## 6. Owner decisions (answered in chat 2026-12-11; all three differ from the recommended default)

- **D1 Level alerts:** IPOS creates the line itself, labelled 'research' (not a draw-list). Consequence: LINES gets a second source; edit `line-source.md` R-LINES-02 scope and the 'TickView is the drawing tool only' ruling (chart-alerts handover HC-02) first.
- **D2 Which prices:** record the stock's levels and the author's certificate setup (cap, entry, WKN, evaluation date). Consequence: `vehicle` field; the certificate is never an IPOS ticket or instruction.
- **D3 Effect:** research may move Machine B weights. Consequence: needs an instrument-level rule with caps and expiry (owner decision 1) before any weight moves; display ships first (build 3).

## 7. Status update 2026-12-12: research on the report and the Machine B holdings view

Build 3 display half and build 4 (candidates panel) now run from the verified markers. **Display only: no weight, target, ticket or order reads a research note** (D3 stays open for the weight effect: it still needs the instrument-level rule with caps and expiry).

| Destination | Status | What the operator sees | Evidence (2026-12-12, snapshot 2026-12-11) |
|---|---|---|---|
| Weekly report, held instruments | **WORKS now** | Section "Research notes" in `data/exports/latest.html` and `report.md`: per holding the active notes (direction, score 0-100, claim_by, said_on, expiry, levels with basis, quote, page link), consensus and expired count | NVIDIA 8 notes, Nebius 7, Lumentum 1 (16 active, 4 expired hidden); checked in the built-in browser; html/md parity test |
| Weekly report, research candidates | **WORKS now** | Panel "Research candidates" grouped by source document: Rheinmetall 6, AppLovin 5, Siemens Energy 5, Tesla 5, adesso 5, Amazon 3, CrowdStrike, HPE, Microsoft 1 each (32 active, 1 expired hidden) | same page; panel says nothing changes in Machine B until the owner adds a name |
| Weekly report, Machine A modules | **WORKS now** | Per module: active notes, sources, consensus, strongest note, expired count (7 modules, 66 active notes) | same page |
| Action Matrix row | **WORKS now** | New "Research" cell per holding: note count, consensus, link to the newest note (NVIDIA: 8 notes, 62.5) | `report.md` Action Matrix row for `US67066G1040` |
| Machine B holdings view | **WORKS now** | `data/exports/verify_b/machine_b_holdings_research.html`: every action-matrix holding with action, current and target unchanged plus a research cell; holdings with notes first; Nebius and Lumentum listed separately because the stored snapshot has no action-matrix row for them | page opened in the built-in browser |
| Machine B decision weights | **MISSING by rule** | unchanged | tests assert target %, action and order of values are untouched |

Code: `ipos/export/research_block.py` (reads `research_markers.json` and each marker folder's `highlights.json` for levels; `python -m ipos.export.research_block --as-of YYYY-MM-DD` re-renders snapshot, md and html without the weekly pipeline), templates in `ipos/report/html.py` and `ipos/export/report.py`, page generator `ipos/portfolio/research_view.py`, tests `tests/test_research_block.py`. The weekly run attaches the block in `ipos/run.py`. Known limit: marker files for a later date than the report mark a stale-note banner; consensus numbers are taken from the markers file, not recomputed.
