# RUN-06 - operator-view checks

Date: 2026-12-09. Files changed: `configs/alert_universe.yaml` (Part A flags), this report. Nothing else.

## Part A - Yahoo ticker check (yfinance 1.8.0, one batch script)

Mapping name = comment at the cited `configs/portfolio_mapping.yaml` line. Verdict `CONFIRMED` = longName names the same company AND exchange fits the calendar. Currency was USD (XNAS/XNYS) or EUR (XETR), quoteType EQUITY for all 23.

| Symbol | Calendar | Yahoo longName | Exchange | Verdict |
|---|---|---|---|---|
| AMD | XNAS | Advanced Micro Devices, Inc. | NMS | CONFIRMED |
| MU | XNAS | Micron Technology, Inc. | NMS | CONFIRMED |
| PANW | XNAS | Palo Alto Networks, Inc. | NMS | CONFIRMED |
| SOFI | XNAS | SoFi Technologies, Inc. | NMS | CONFIRMED |
| PLUG | XNAS | Plug Power Inc. | NCM | CONFIRMED |
| TEM | XNAS | Tempus AI, Inc. | NMS | CONFIRMED |
| KC | XNAS | Kingsoft Cloud Holdings Limited | NMS | CONFIRMED |
| CMPS | XNAS | COMPASS Pathways plc | NMS | CONFIRMED |
| IREN | XNAS | IREN Limited | NMS | CONFIRMED |
| LITE | XNAS | Lumentum Holdings Inc. | NMS | CONFIRMED |
| NBIS | XNAS | None (shortName "Nebius Group N.V.") | NMS | STAYS FLAGGED: longName empty, rule needs longName |
| KPTI | XNAS | Karyopharm Therapeutics Inc. | NMS | CONFIRMED |
| BE | XNYS | Bloom Energy Corporation | NYQ | CONFIRMED |
| PBR | XNYS | Petróleo Brasileiro S.A. - Petrobras | NYQ | CONFIRMED |
| KNTK | XNYS | Kinetik Holdings Inc. | NYQ | CONFIRMED |
| NVO | XNYS | Novo Nordisk A/S | NYQ | STAYS FLAGGED: Yahoo line is the US ADR, holding is the Danish share DK0062498333 |
| BMNR | XNYS | Bitmine Immersion Technologies, Inc. | NYQ | CONFIRMED |
| ALV.DE | XETR | Allianz SE | GER | CONFIRMED |
| MUV2.DE | XETR | Münchener Rückversicherungs-Gesellschaft Aktiengesellschaft in München | GER | CONFIRMED |
| MUX.DE | XETR | Mutares SE & Co. KGaA | GER | CONFIRMED |
| KTA.DE | XETR | Knaus Tabbert AG | GER | CONFIRMED |
| DR0.DE | XETR | Deutsche Rohstoff AG | GER | CONFIRMED |
| 4GLD.DE | XETR | Xetra-Gold | GER | CONFIRMED |

Result: 21 of 23 confirmed and set to `needs_owner_check: false` (check: `grep -c "needs_owner_check: false" configs/alert_universe.yaml` = 21; YAML parses; `load_universe()` with the new file mounted read-only into ipos-watch loads 24 entries and skips only `NBIS, NVO`). NBIS and NVO keep `true` with a reason comment. No entry added or removed. KPTI and BMNR keep their old explanatory comments; Yahoo names KPTI as Karyopharm Therapeutics on NMS and BMNR as Bitmine on NYQ (calendar XNYS fits).

Note: the ipos-watch image bakes `configs/alert_universe.yaml` at build time (`Dockerfile` line 28). The running image still holds the old file (its run-once printed "23 entries skipped"). The new flags take effect after the owner rebuilds the image; this run did not rebuild (Docker change not authorised).

## Part B - test lines in TickView

### Method
- TickView at `/app/tickview/logic/cache.py`; `KlineCache.add_drawing(source, symbol, timeframe, kind, points, color=None, text=None, options=None, layout="")` and `delete_drawing(source, symbol, drawing_id)`. Drawings called through `KlineCache('/data/tickview.db')` inside container `ipos-alerts-tickview-1`; no raw SQL writes.
- `layout` = `5eb68f34b538` (the active saved layout "Výchozí", read with TickView's own `get_setting`/`active_saved_layout`). Layout `""` is for replay drawings and would not show in the browser.
- Prices from the IPOS DB (`bars`, interval `1d`), complete bars only (NVDA 2026-12-09 bar is `complete=False`: US session still open at run time, so NVDA "latest close" = 2026-12-08). Window = last 30 complete sessions. Points are the DB low rounded to 4 decimals; time = `ts_utc` of the session bar (00:00 UTC) in seconds.
- Common: source `yahoo`, timeframe `1D`, color `red`, text `IPOS TEST - delete when done`.

### Drawings added (TickView drawing ids)

| id | Symbol | Kind | Points (time UTC s -> price) |
|---|---|---|---|
| 1 | NVDA | hline | 1796601600 (2026-12-07) -> 128.5614 (= 129.86 x 0.99, close of 2026-12-08) |
| 2 | NVDA | trend | 1795132800 (2026-11-20) -> 124.5; 1796601600 (2026-12-07) -> 126.54 |
| 3 | SAP.DE | hline | 1795392000 (2026-11-23) -> 191.2878 (= 193.22 x 0.99, close of 2026-12-09) |
| 4 | SAP.DE | trend | 1795132800 (2026-11-20) -> 181.64; 1795392000 (2026-11-23) -> 181.16 |
| 5 | ^GDAXI | hline | 1795564800 (2026-11-25) -> 25715.5072 (= 25975.26 x 0.99, close of 2026-12-09) |
| 6 | ^GDAXI | trend | 1795132800 (2026-11-20) -> 24801.2207; 1795564800 (2026-11-25) -> 24698.2207 |

The hline's single time value is an arbitrary anchor (the second trend anchor date of the symbol); a flat all-sessions line ignores time.

### check-lines
First call right after adding the drawings printed `no active lines`: the LINES step copies TickView drawings into the IPOS `lines` table only in `run-once`/`serve`. After `run-once` (step 5) the call gives:

```
line 1 NVDA hline: value 128.5614 on 2026-12-09, state APPROACHING (ABOVE)
line 2 NVDA trend: value 126.9480 on 2026-12-09, state APPROACHING (ABOVE)
line 3 SAP.DE hline: value 191.2878 on 2026-12-09, state APPROACHING (ABOVE)
line 4 SAP.DE trend: value 175.4000 on 2026-12-09, state CLEAR_ABOVE
line 5 ^GDAXI hline: value 25715.5072 on 2026-12-09, state APPROACHING (ABOVE)
line 6 ^GDAXI trend: value 24354.8874 on 2026-12-09, state CLEAR_ABOVE
```

6 active lines. run-once output: `[PRICE] OK rows=30 updated=3 failed=0` / `[LINES] OK lines=6 skipped=0 removed=0` / `[LINEEVAL] OK evaluated=6 seeded=6 transitions=0 skipped=0 events_inserted=0`.

### Independent comparison (trend lines)
My own calculation: sessions counted with `exchange_calendars` (`len(sessions_in_range(anchor1, d)) - 1`), value = p1 + (p2 - p1) x n(d) / n(p2), calendars XNAS (NVDA) and XETR (SAP.DE, ^GDAXI). "Pipeline" = `lineeval.line_value` for the same date; the 2026-12-09 pipeline value also equals the check-lines output above. 2026-12-07 is a Monday, so it follows a weekend.

| Symbol | Session | Day | Sessions from p1 / span | Mine | Pipeline | abs diff | Result |
|---|---|---|---|---|---|---|---|
| NVDA | 2026-12-07 | Mon | 10 / 10 | 126.5400 | 126.5400 | 0.0000 | OK |
| NVDA | 2026-12-08 | Tue | 11 / 10 | 126.7440 | 126.7440 | 0.0000 | OK |
| NVDA | 2026-12-09 | Wed | 12 / 10 | 126.9480 | 126.9480 | 0.0000 | OK |
| SAP.DE | 2026-12-07 | Mon | 11 / 1 | 176.3600 | 176.3600 | 0.0000 | OK |
| SAP.DE | 2026-12-08 | Tue | 12 / 1 | 175.8800 | 175.8800 | 0.0000 | OK |
| SAP.DE | 2026-12-09 | Wed | 13 / 1 | 175.4000 | 175.4000 | 0.0000 | OK |
| ^GDAXI | 2026-12-07 | Mon | 11 / 3 | 24423.5540 | 24423.5540 | 0.0000 | OK |
| ^GDAXI | 2026-12-08 | Tue | 12 / 3 | 24389.2207 | 24389.2207 | 0.0000 | OK |
| ^GDAXI | 2026-12-09 | Wed | 13 / 3 | 24354.8874 | 24354.8874 | 0.0000 | OK |

9 of 9 within 0.01. The NVDA span of 10 sessions between 2026-11-20 and 2026-12-07 skips the US Thanksgiving holiday (2026-11-26), so the session index differs from a weekday count; the pipeline matches the calendar count. hline values equal 99% of the cited close (128.5614, 191.2878, 25715.5072).

### run-once, digest-once
`digest-once`: `DIGEST_DRY_RUN_UNCHANGED ... events=1 file=/app-data/alert-digests/2026-12-09T18-30-38Z.md`, `status=DRY_RUN events=1 parts_sent=0/1`. No line event exists: the six lines were seeded (`seeded=6 transitions=0`), no state changed, so no new digest file was written. The only unsent event is an earlier SYSTEM heartbeat (from before the lines existed). Newest dry-run digest file (unchanged, written 18:30 UTC):

```
DRY_RUN: not sent (TELEGRAM_BOT_TOKEN is empty); 1 events stay unsent and go out with the first real send.

IPOS alerts 2026-12-09 19:30 Berlin | 1 events

SYSTEM (1)
- heartbeat: 3 symbols, 0 active lines, 0 stale, last run none (19:30)

Information only. IPOS places no orders.
```

### Test drawings stay in place
Open http://localhost:8095 and look at NVDA, SAP.DE, ^GDAXI on source Yahoo (red lines, text "IPOS TEST - delete when done"). Residual: a stray `/tmp/test_lines.json` (the six price points, no secrets) remains inside the tickview container; the file is not removable by the container user and disappears on container recreate.

### Delete command (TickView's own `delete_drawing`)
```
docker exec -i ipos-alerts-tickview-1 python -c "
import asyncio
from tickview.logic.cache import KlineCache
async def m():
    c=KlineCache('/data/tickview.db'); await c.init()
    for sym,ids in (('NVDA',(1,2)),('SAP.DE',(3,4)),('^GDAXI',(5,6))):
        for i in ids: await c.delete_drawing('yahoo',sym,i)
    print({s:[(d['id'],d['text']) for d in await c.load_drawings('yahoo',s,'5eb68f34b538')] for s in ('NVDA','SAP.DE','^GDAXI')})
asyncio.run(m())
"
```
Expected print: three empty lists. The command was syntax-checked, not executed. Afterwards `cd deploy/chart-alerts && docker compose run --rm ipos-watch python -m ipos.alerts.cli run-once` marks the six IPOS lines as removed.
