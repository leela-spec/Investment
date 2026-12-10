scope: C01-C18; model: claude-sonnet-5-5 via Goose; date: 2026-12-09

# E1 verification V1 (claims C01-C18)

Access date for every source: 2026-12-09. Grounding marks: **[G]** grounded (source quoted or probe output), **[I]** inferred, **[O]** open.
TickView = `svopex/TickView` at `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` (raw files and tarball at that commit). yfinance = 1.8.0 (tag `1.8.0`, source tarball and PyPI). Probe scratch folder: `/tmp/ipos-verify-V1`. Probes ran on WSL Ubuntu, Python 3.12.14 via `uv`, host sqlite 3.46.1. No Docker state changed; no shared database touched.

## 1. Verdict counts

| Verdict | Count | Claim IDs |
|---|---|---|
| VERIFIED | 14 | C01, C02, C03, C05, C06, C07, C08, C10, C11, C13, C15, C16, C17, C18 |
| CONTRADICTED | 3 | C04, C09, C14 |
| UNVERIFIABLE | 1 | C12 |

## 2. CONTRADICTED claims

| Claim | What the source says | Quote (<=15 words) | URL / file | Spec ID that must change | One proposed alternative |
|---|---|---|---|---|---|
| C04 | TickView snaps anchors to a bar only inside the loaded data. Left of the first bar and right of the last bar, `logicalToTime` extrapolates by `stepSeconds` (calendar step), so a saved anchor can fall on a weekend or holiday. [G] | `candles[n - 1].time + (logical - (n - 1)) * s.stepSeconds` | `TickView@8056c2f:tickview/ui/static/lightweight_chart.js:2756-2757` (used by `snapPoint`, :2822-2848) | `line-evaluator.md` R-LINEEVAL-03, F-LINEEVAL-02, section 10 OPEN (line 166); `ASSUMPTIONS` A2 | For an anchor time beyond the last (or before the first) stored daily bar, LINEEVAL computes the index as `(n-1) + (anchor_time - last_bar_time)/86400`, the same inverse that TickView draws with (`timeToLogical`, :2738-2739). Skip with F-LINEEVAL-02 only for anchors inside the data range that are not a session. Source: same file. |
| C09 | `Ticker.history` returns bar-start tz-aware exchange-local stamps. The batched `download()` for `1h` converts every symbol to ONE tz, the most common among the tickers. XNYS symbols in a mixed US+XETR batch come back in the `Europe/Berlin` zone, not `America/New_York`. Bars stay tz-aware, so no instant is lost. [G] | "to the most common exchange timezone among the requested tickers" | `yfinance@1.8.0:yfinance/multi.py:121` and `reindex_dfs` :337-348 (`tz_convert(tz_mode)`) | `price-feed.md` R-PRICE-03, R-PRICE-09, section 3 (`ts_utc`, `session_date`) | After each batched `1h` download, PRICE converts every column's timestamps to UTC (`tz_convert("UTC")`) and derives `session_date` and bar start/end per symbol from the exchange calendar, never from the frame's wall-clock. Source: `multi.py:337-348`. |
| C14 | `exchange_calendars` 4.13.4 installs on 3.12 and exposes XNYS, XNAS (alias of XNYS), XETR with holidays, early closes, open/close. It has NO API for "last session of a calendar week" (only `weekmask`, `special_weekmasks`, `last_session`, `next_session`, `previous_session`). A grouping rule is needed. [G] | `requires-python = ">=3.10, <4"`; `def weekmask`, `def special_weekmasks` only | `exchange_calendars@4.13.4:pyproject.toml:15`, `exchange_calendar.py:561,575`; `calendar_utils.py:159` (`"XNAS": "XNYS"`) | `rule-evaluator.md` R-RULES-07 (and `operations.md` R-OPS-03 only if it relies on a week lookup) | Define the weekly bar as `sessions_in_range(start, end)` grouped by ISO week (`to_period("W-SUN")`), last session = group maximum. Probe: yields 2026-11-20, 2026-11-27, 2026-12-04. Source: probe P14 below. |

## 3. Full table

| ID | Verdict | Verification question (written before reading the spec) | Evidence (URL/file, version or commit, access date, quote <=15 words) | Failure cases found | Spec edit needed | Confidence |
|---|---|---|---|---|---|---|
| C01 | VERIFIED | Can a second container open a WAL database read-only from a `:ro` mount while the writer runs? | SQLite WAL doc https://www.sqlite.org/wal.html (read 2026-12-09): "The -shm and -wal files already exist and are readable." Probe P1: true read-only bind mount, writer running, `mode=ro`, same connection saw rows 9 then 16, write attempt gives `attempt to write a readonly database`. Docker `:ro`: https://docs.docker.com/engine/storage/volumes/ "mounted into the container as read-only". | **Writer down = reader fails.** When the last writer connection closes, SQLite deletes `-wal`/`-shm` (wal.html section 6). P2: with writer stopped, same ro mount gives `unable to open database file`. TickView stopped, restarted or crashed-then-cleaned makes LINES fail on a `:ro` mount. Spec has F-LINES-04 (probe of `tickview`) but not this read error. [G] Docker `:ro` equals the bind-mount ro semantics used in P1 [I]; two containers on one engine share one kernel, so the shm mmap works [I]. Needs `-shm`/`-wal` on the same mounted directory (mount the directory, not the file). | yes: `line-source.md` section 10 line 151 (record the stopped-writer failure; map `unable to open database file` to F-LINES-04, not F-LINES-02); optional fallback `immutable=1` only when TickView is stopped | high |
| C02 | VERIFIED | Which columns, kinds, point shape and `user_version` does the pinned `cache.py` create? | `TickView@8056c2f:tickview/logic/cache.py:44-51` CREATE TABLE `id, source, symbol, timeframe, kind, points`; `:169-177` ALTER adds `color, text, options, layout`; `:282` `PRAGMA user_version = 4` (highest). Kinds: `logic/alerts.py:59-65` `hline, hray, trend, ray, extended`. Points: `cache.py:494` comment "čas v sekundách UTC + cena" and `main_window.py:1927-1932` `{"time": int, "price": float}`. P6 on a fresh DB created by `main.py`: `user_version = 4`, columns `id, source, symbol, timeframe, kind, points, color, text, options, layout`. | `layout` arrives through ALTER, so older DB files lack it (spec R-LINES-03 already checks). The drawing table also holds other kinds (brush, rect, fib, sticker); `alerts.py` lists only the five line kinds as alert-capable. Replay drawings use `source` `replay-...` [G]. A later TickView commit may raise `user_version`; pin holds. | no | high |
| C03 | VERIFIED | Which strings land in `drawings.timeframe` and `drawings.source` for a daily Yahoo chart? | `providers/yahoo.py:96` `id = "yahoo"`; `providers/base.py:45` `"1D": DAY_MS`; save path `ui/main_window.py:2054` `cache.add_drawing(*pane.drawing_owner, timeframe, ...)` with `timeframe = pane.timeframe` (:1966) and `drawing_owner = (provider_id, symbol)` (`chart_pane.py:138-143`). | `timeframe` is the canonical key `1D`, uppercase D. Layout `1h`/`1W` keys differ in case (`1h` lower h). A chart on `1W` or `1M` stores `1W`/`1M`; LINES rule R-LINES-10 skips them [G]. | no | high |
| C04 | CONTRADICTED | Is every saved anchor time the UTC date of a real session bar? | In range: `lightweight_chart.js:2822-2848` `snapPoint` rounds to an existing candle index and returns `logicalToTime(s, index)`; daily candle times are UTC midnight of the local session date (`providers/yahoo.py:285-289` localizes naive daily index to UTC). Out of range: `:2756-2757` extrapolates by `stepSeconds` (see section 2). | Anchor right of the last bar or left of the first bar is a calendar-step time (weekend possible). Brush strokes use `pixelToPoint` without snap (:2788-2797) but brush is not one of the five kinds [G]. A session on which Yahoo returned no bar has no candle, so no anchor lands there; exchange_calendars would still list it [I]. Spec already lists the beyond-last-bar case as OPEN (`line-evaluator.md:166`); the claim and A2 still state it as universally false-proof. | yes: `line-evaluator.md` R-LINEEVAL-03, F-LINEEVAL-02; `ASSUMPTIONS` A2 | high |
| C05 | VERIFIED | Does TickView draw a sloped line in bar-index space, and does its own alert math use calendar seconds? | Render: `lightweight_chart.js:2735-2742` `timeToLogical` maps time to a logical bar index, linear between neighbouring candles; `:2767-2776` `timeToX` converts the index to x pixels; ray/extended drawn in pixel space (`:5828-5833` `extendToEdges`). So a line is straight in bar-index space. Alerts: `logic/alerts.py:138` `return p1 + (p2 - p1) * (time_s - t1) / (t2 - t1)` with seconds. | TickView's own alert math (calendar seconds) differs from the drawing after a weekend: the claim is right that IPOS must not copy it. Beyond the last bar the chart advances one index per `stepSeconds` day, so future days count as bars incl. weekends (see C04). | no | high |
| C06 | VERIFIED | Does the pinned requirements file install on python:3.12 (wheels only) and start headless on port 8095 using `TICKVIEW_DATA_DIR`? | `requirements.txt:4` `nicegui[native]>=4,<5`; `main.py:25-27` flags `--port` (default 8095), `--native`, `--open` are opt-in; `config.py:22` `TICKVIEW_DATA_DIR`. P4: `uv pip install --only-binary :all: -r requirements.txt` into a Python 3.12.14 venv succeeded (only `proxy-tools` is sdist-only, pure Python). P5: `python main.py --port 8095` with `TICKVIEW_DATA_DIR=/tmp/...` printed "NiceGUI ready to go on http://localhost:8095", `GET /` returned 200, DB created. Process ended after the 30 s timeout. | **Literal falsifier "pulls pywebview" is true** (pywebview 6.2.1 via the `native` extra); it is pure Python on Linux (deps `proxy_tools`, `bottle`, `typing_extensions`), pulls no Qt/GTK; the app runs headless. Docker image build itself not run (would create image state) [O]; the equivalent pip resolution ran on manylinux_2_28 wheels [I]. `yfinance>=0.2` and `nicegui<5` are open ranges: today they resolve to yfinance 1.8.0 and nicegui 4.1.0, and will drift at each rebuild. | yes (small): `line-source.md:155` and R-LINES-20 add a constraints file pinning transitive versions from `uv pip compile` | high |
| C07 | VERIFIED | What column layout does a batched `download()` return, and how does a failed symbol show? | `multi.py:80-90` signature, docstring "Group by 'ticker' or 'column' (default)"; code `:222-230` concatenates with `names=['Ticker','Price']` and swaps levels for `group_by='column'`. Failed symbol: `multi.py:399-402` `ctx.dfs[sym] = utils.empty_df()`; `utils.py:269-276` columns `Open..Volume` NaN. P7 (4 symbols incl. `ZZZZNOPE.DE`): columns MultiIndex names `['Price','Ticker']`, failed symbol present with all-NaN `Open, High, Low, Close, Adj Close, Volume`. | **Failure is signalled by all-NaN columns, not by `yfinance.shared._ERRORS`.** `_ERRORS = {}` is defined at `shared.py:26` and nothing in 1.8.0 writes to it (grep `_ERRORS` in the tarball: only the definition); P8 confirms `shared._ERRORS == {}` after a failed run. Error text goes only to the `yfinance` logger. `tickers = list(set(...))` loses input order. A frame with all symbols failed has zero rows (P8). 1h with `auto_adjust=False` keeps `Adj Close`. | yes: `price-feed.md` R-PRICE-08, F-PRICE-02, F-PRICE-03 (name the all-NaN column test, drop the `_ERRORS` option) | high |
| C08 | VERIFIED | On HTTP 429, does `download` raise, or return an empty frame, and where is the error? | `multi.py:399-402` catch-all `except Exception` in `_download_one` stores `empty_df()` and `ctx.errors[sym] = repr(e)`; `scrapers/history.py:303-304` `except YFRateLimitError: raise` (so the error reaches the catch-all); `multi.py:310-330` `_log_errors` writes to `logger.error` only. P8 (simulated `YFRateLimitError` on `YfData.get`): `download` RETURNED a DataFrame shape `(0, 12)`, no exception; logger text `['AAPL','SAP.DE']: YFRateLimitError('Too Many Requests...` | **`download()` never raises on 429.** It returns an empty or all-NaN frame; the only record is a log line (the per-call `ctx.errors` is discarded). 429, timeout and connection failure are indistinguishable in the frame: P8 timeout case logged "possibly delisted; no price data found". PRICE must capture the `yfinance` logger (or classify an all-empty frame as batch failure) to produce the F-PRICE-01 report. `multi.py:381-382` sets `YfConfig.network.hide_exceptions` while the library reads `YfConfig.debug.hide_exceptions` (`config.py:31-34`, `history.py:185`), so the intended "raise per symbol" switch is a no-op in 1.8.0 [G]. 429 is simulated, not provoked against Yahoo [G for code, I for live Yahoo]. `retries = 0` by default (`config.py:30`): no retry inside yfinance. | yes: `price-feed.md` F-PRICE-01 and section 10 line 134 (state: empty frame, error in log only; PRICE installs a log handler or treats a zero-row frame as failure) | high |
| C09 | CONTRADICTED | For `1h`, are bar timestamps the bar start in each symbol's own exchange-local tz, and is the last session bar partial? | See section 2 for the batched-tz result. Bar start: P4 `AAPL` `1h` 2026-12-08 stamps 09:30, 10:30 ... 15:30 America/New_York; `SAP.DE` 09:00 ... 17:00 Europe/Berlin. `history_metadata` regular session `09:00-17:30` Berlin. | **US `1h` bars start at :30** (09:30-10:30 ... last 15:30-16:00 = half bar). XETR last bar 17:00-17:30 = half bar. XETR 09:00 bar can carry volume 0 (P4: `Volume 0` at 09:00). The partial last bar has no flag, only its stamp [G]. During the session the newest bar is the forming bar (P1: AAPL 18:30 Berlin = 12:30 NY). Mixed-batch tz conversion: section 2. | yes: `price-feed.md` R-PRICE-09 (bar end = start + 1 h clipped to calendar close; UTC conversion after download) | high |
| C10 | VERIFIED | For `1d`, is the index the exchange-local midnight, so the date is the local session date? | `scrapers/history.py:511-513` `quotes.index = pd.to_datetime(quotes.index.date).tz_localize(tz_exchange, ambiguous=True, nonexistent='shift_forward')`; `multi.py:163` `ignore_tz = interval[-1] not in ('m', 'h')` then `tz_localize(None)` in `download` (:210-216). P2: `1d` frame index tz `None`, dtype `datetime64[s]`, dates 2026-12-04 .. 2026-12-09 equal to the local session dates for AAPL and SAP.DE. | `Ticker.history()` returns tz-aware local midnight; `download()` returns naive local midnight. Both carry the local date, not the UTC date. `fix_Yahoo_dst_issue` (`utils.py:904-914`) corrects 22:00/23:00 stamps to midnight. Today's `1d` row is the forming bar until the close (P2 shows 2026-12-09 during the session) [G]. | no | high |
| C11 | VERIFIED | What is the lookback limit of `1h`, and what happens beyond it? | `scrapers/history.py:241-242` `elif interval in ("1h", "60m"): start = end - 63072000  # 730 days`; `:891` `min_lookbacks ... "1h": timedelta(days=730)`. P2 live: 731 days back returned shape `(0, 6)` with log "The requested range must be within the last 730 days." (message from Yahoo); 700 and 729 days returned 27 rows. | Limit 730 days [G, yfinance comments + live probe; Yahoo publishes no document]. Beyond the limit the call returns an empty frame and logs; it does not raise. The `download` docstring line 89 says "Intraday data cannot extend last 60 days" (generic, inconsistent with the 730 days for `1h`); a 60-day belief would be wrong for `1h` [G]. 730 days far exceeds any outage PRICE recovers from. | no | medium-high |
| C12 | UNVERIFIABLE | Does removing exactly `_ * ` [` make any text acceptable to `sendMessage` with legacy `Markdown`? | Telegram Bot API https://core.telegram.org/bots/api#markdown-style (read 2026-12-09): "To escape characters '_', '*', '`', '[' outside of an entity, prepend the character '\'". Also "Entities must not be nested". | The docs name the same four characters but state no rule for when the API returns HTTP 400, and no "only/any other input" guarantee. A live test needs a bot token (not available; an invalid token returns 401 before parsing) [O]. Sources searched: core.telegram.org/bots/api (formatting options, `parse_mode`), `sendMessage`. Inference [I]: with the four characters removed no entity can form, so legacy Markdown has nothing to parse; supports but does not prove the claim. Other 400 cases: empty text after sanitising, text over the length limit. | no (keep the test T-DIGEST-06 as the proof; run it once against a test chat before build) | medium |
| C13 | VERIFIED | Does `INSERT ... ON CONFLICT DO NOTHING` report 0 rows for a duplicate through psycopg 3 and psycopg2? | PostgreSQL 16 https://www.postgresql.org/docs/16/sql-insert.html: "The count is the number of rows inserted or updated." psycopg 3 https://www.psycopg.org/psycopg3/docs/api/cursors.html: `executemany` rowcount "is the cumulative number of rows affected". P10 on a scratch PostgreSQL 16.2 (pgserver): psycopg 3.3.10 `execute` new row 1, duplicate 0; psycopg2 2.9.13 same. | `executemany` returns one summed `rowcount` (psycopg 3: 4 params with 1 duplicate and 1 repeat give 2; psycopg2: 1). Per-row counts are lost, but the batch total gives exact `(inserted, ignored = N - inserted)`. `RETURNING event_id` on an ignored row returns no row (P10) and is the per-row alternative. Server 16.2 in the probe, not 16.15 (same major) [G]. | no | high |
| C14 | CONTRADICTED | Does `exchange_calendars` install on 3.12 and give XNYS/XNAS/XETR with holidays, early closes, session times and a last-session-of-week lookup? | See section 2. PyPI https://pypi.org/project/exchange-calendars/ 4.13.4 `py3-none-any` wheel, `Requires: >=3.10,<4`. P14 (4.13.4, Python 3.12): XNYS and XNAS use `XNYSExchangeCalendar` (America/New_York, 09:30-16:00), XETR `XETRExchangeCalendar` (Europe/Berlin, 09:00-17:30), XETR holidays 2026-12-24/25/26/31, XNYS 2026-11-27 early close 13:00 ET, 17 XETR early closes. | No week API (section 2). Calendar bounds: `last_session` is 2027-12-09 (default end is about one year after import): a container running over a year without restart gets `DateOutOfBounds`; ensure restart or pass `end` [G probe]. XETR closes 2026-12-24 and 2026-12-31 (no session): hourly schedule at those dates needs the calendar, not a weekday rule. | yes: `rule-evaluator.md` R-RULES-07 (add weekly grouping rule); `operations.md` R-OPS-03 (calendar end bound) | high |
| C15 | VERIFIED | Does TA-Lib 0.7.1 install on python:3.12 without a compiler and expose RSI, ATR, STOCH, SMA? | PyPI https://pypi.org/project/TA-Lib/0.7.1/ (JSON read 2026-12-09): wheel `ta_lib-0.7.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.manylinux_2_28_x86_64.whl` (also aarch64 and musllinux). P12: `uv run --python 3.12 --with ta-lib==0.7.1` imports `talib 0.7.1`; `RSI`, `ATR`, `STOCH`, `SMA` present and return values. | Wheel needs glibc 2.28 or musl 1.2: fine for `python:3.12-slim` (Debian) and alpine; Debian bookworm glibc 2.36 [I]. Newer 0.8.4 also has cp312 wheels. The package name is `ta-lib`, import name `talib`. | no | high |
| C16 | VERIFIED | Does `postgres` resolve to the shared container on `shared-db-net`, and is the default project network isolated? | Live (P13): `docker inspect ki-basis-shared-postgres` shows on `shared-db-net` aliases `['ki-basis-shared-postgres', 'postgres']`; `docker network inspect shared-db-net` lists `ki-basis-shared-postgres 172.20.0.2/16` and `leela-op178-openproject`. `ki-basis-shared/compose.yaml:3` "external 'shared-db-net' by DNS name 'postgres:5432' — no host port published". Docker https://docs.docker.com/engine/network/drivers/bridge/: "providing isolation from containers that aren't connected to that bridge network." | The alias `postgres` exists because the service is named `postgres`; renaming the service loses it. `leela-op178-openproject` shares the same network, so `ipos-watch` reaches it too [G]. Port 5432 is not published to the host (`{"5432/tcp":null}`). Name resolution after a container restart relies on Docker's embedded DNS (docs: "Containers that attach to a custom network use Docker's embedded DNS server.") [G]. No client-side test run from a new container (would create a container) [O]. | no | high |
| C17 | VERIFIED | Is free yfinance data enough for hourly checks of 40-50 US and XETR symbols, with a delay under 90 minutes? | Yahoo help https://help.yahoo.com/kb/SLN2310.html (read 2026-12-09): "Deutsche Boerse XETRA .DE 15 min"; Nasdaq Stock Exchange "Real-time"; NYSE Indices "15 min". P11: 48 symbols (36 US/index, 12 XETR) batched: `1h` frame 77 rows in 1.8 s, `1d` frame 259 rows in 0.9 s, 0 all-NaN symbols; AAPL `regularMarketTime` lag 0.8 s. Both `1h` (US from 09:30, XETR from 09:00) and `1d` present. | Delay table is a published maximum per exchange, not an SLA [G]. NYSE equities are not itemised on the page; probe shows no lag for AAPL [G, one symbol]. One sample; "weeks without blocking" is C21 (out of scope). Yahoo can throttle without notice and yfinance is unofficial: terms say "Do not redistribute information" on the same page. yfinance README: "Yahoo! finance API is intended for personal use only." [G]. Early closes (XETR 12-24, 12-31 closed; XNYS 11-27 13:00) shorten the day: a stale bar on those days is expected, not a fault [G]. | no | medium |
| C18 | VERIFIED | Does the hourly chain complete well inside 60 minutes for 50 symbols, incl. retries? | P11: two batched downloads for 48 symbols took 1.8 s (`1h`) and 0.9 s (`1d`) on yfinance 1.8.0 with `threads=True`; thread count is `min(len(tickers), os.cpu_count() or 1)` (`multi.py:178-180`), `timeout=10` per request default (`multi.py:80`). Earlier F1 probe (5 symbols, 1.7 s) is consistent. Line/rule evaluation is in-process (T-LINEEVAL-07 requires < 2.0 s, not measured here). | Worst case, one CPU in the container: 50 sequential requests, each at most 10 s timeout = 500 s per download, 1000 s for both: still < 60 min, but with retries (R-OPS-04 `send_attempts`) two timeouts-in-a-row cases could approach 40 min [I]. Telegram sending adds seconds per message; limits not tested (C33 out of scope). `retries = 0` in yfinance, so retry budget is entirely PRICE's. Timeouts do not raise (C08): a hanging batch just returns empty after up to 10 s x symbols/threads [G]. Measured once, off market peak (18:37 CET Wednesday) [G]. | yes (small): `operations.md:225` can close the run-time item with a 20-minute run limit and the one-CPU worst case | medium |

## 4. New failure modes not covered by any spec

| # | Module / edge | Failure mode | Basis |
|---|---|---|---|
| N1 | LINES / E03 (also tickview, E13) | TickView stopped or restarted: the last writer closes and SQLite deletes `-wal`/`-shm`; the `:ro` reader then fails with `unable to open database file` although the file is fine. Map to F-LINES-04, not F-LINES-02. Needs a restart ordering rule (OPS start `tickview` before `ipos-watch` runs). | P2, wal.html section 6 [G] |
| N2 | PRICE / E01 | `download()` hides 429, timeout and delisting in the same empty/all-NaN frame; only the `yfinance` logger carries the reason. A rate-limit storm looks like "no new price". | P8 [G] |
| N3 | PRICE / E01 | Mixed-exchange `1h` batch: single most-common tz index (here Berlin) and NaN rows for the other exchanges' off-grid stamps (US `:30` vs XETR `:00`). A 48-symbol frame has 77 rows, most NaN per symbol; the NaN-row check F-PRICE-03 must treat off-session NaN as normal, not partial. | P1, P11 [G] |
| N4 | PRICE / E01 | US `1h` bars start at :30 and the last is a 30-minute bar; XETR 09:00 bar can have volume 0; index symbols return volume 0 (`^GDAXI` 0.0 in P1), not NaN. | P1, P4 [G] |
| N5 | PRICE / E01 | `download()` for ranges ending more than 30 minutes ago uses `cache_get` (an in-process LRU cache: `history.py:283-289`, `data.py` `cache_get`): a long-running process can return a stored response for an identical `(url, params)`. Safe only if each run asks for a new `start`/`period`. | source `history.py`, `data.py:~510` [G source, I impact] |
| N6 | OPS / DST | `1h` batch returns local-time stamps; at the DST change weeks (EU: last Sunday March/October; US: second Sunday March, first Sunday November) US and XETR offsets differ by 1 h for about 3 weeks. UTC conversion (see C09 fix) removes the risk; not specified anywhere. | tz facts [I] |
| N7 | OPS / calendar | `exchange_calendars` default end date is about one year after import (`last_session` 2027-12-09 in the probe). A process running longer than a year fails with out-of-bounds dates unless restarted. XETR is closed 2026-12-24, 2026-12-25, 2026-12-31. | P14 [G] |
| N8 | tickview image / E13 | TickView `requirements.txt` has open ranges (`yfinance>=0.2`, `nicegui[native]>=4,<5`, `pandas>=3,<4`, `pandas-ta>=0.4.71b0` a pre-release). Each image rebuild can change versions silently; the `tickview` image can carry a different yfinance than `ipos-watch`. | `requirements.txt:4-9`; P4 [G] |
| N9 | PRICE | yfinance 1.8.0 sets `YfConfig.network.hide_exceptions` in `download` but reads `YfConfig.debug.hide_exceptions`; any plan that relies on per-symbol exceptions from `download` does not get them. | `multi.py:381-382`, `config.py:31-34` [G] |
| N10 | LINEEVAL | Anchors beyond the last bar extend the line index by calendar days (weekends count as bars) in the chart. Documented as OPEN; the alternative in section 2 removes the ambiguity. | C04 [G] |

## 5. Version pins recommended

| Package | Version | Reason | Source |
|---|---|---|---|
| yfinance | 1.8.0 (1.7.0 also exists) | Probed here: batched 48-symbol `1h`/`1d`, failure behavior documented above. Both versions exist on PyPI; pick one in both images. | https://pypi.org/project/yfinance/ ; tag `1.8.0` |
| TA-Lib (`ta-lib`) | 0.7.1 | cp312 manylinux wheel exists and imports; 0.8.4 is newer with the same wheel set, optional. | https://pypi.org/project/TA-Lib/0.7.1/ |
| exchange_calendars | 4.13.4 | Installs on 3.12, wheel `py3-none-any`; XNYS/XNAS/XETR present. | https://pypi.org/project/exchange-calendars/4.13.4/ |
| nicegui (TickView image) | 4.1.0 via constraints file | Resolved by `>=4,<5` today; pin transitive set (80 packages) with `uv pip compile`. | P4; `requirements.txt:4` |
| psycopg | 3.3.10 (binary) or psycopg2-binary 2.9.13 | Both behaved the same for rowcount (P10); either has a cp312 wheel. | PyPI metadata, P10 |
| PostgreSQL | 16 (probe on 16.2) | `INSERT ... ON CONFLICT` behavior is the same on every 16.x [I]. | postgresql.org/docs/16 |
| TickView | commit `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` | Verified C02 to C06 at this commit only. | GitHub raw files at the commit |

## 6. Claims not reached

None of C01-C18 is unreached. Limits on evidence:
- C12: no bot token, so no live `sendMessage`; docs do not state rejection rules. Run T-DIGEST-06 against a test chat before build.
- C06: the Docker image build was not run (creating an image changes Docker state). The same install ran in a scratch Python 3.12 venv with wheels only.
- C08: HTTP 429 was simulated by patching `YfData.get`; Yahoo was not provoked into a real 429.
- C16: name resolution from a new client container was not run; alias and network membership read live with `docker inspect` / `docker network inspect`.
- C17, C18: single timing sample, not a week of runs (see C21 out of scope).

## Appendix: probe log (command, first 5 lines of output)

P1 `mkdir t1/w; python3 writer.py &` (WAL writer, inserts every 0.2 s) then `unshare -rm bash -c 'mount --bind w ro; mount -o remount,bind,ro ro; python3 reader (file:...?mode=ro)'`
```
tickview.db
tickview.db-shm
tickview.db-wal
mounted
touch: cannot touch '/tmp/ipos-verify-V1/t1/ro/x': Read-only file system
read1 (9, 9) | read2 same conn (16, 16) | read3 new conn (16, 16) | write attempt: attempt to write a readonly database
```
P2 `touch t1/stop` (writer closes), same read-only mount
```
tickview.db
ERR unable to open database file
```
P3 `curl https://www.sqlite.org/wal.html` (text search "Read-Only Databases")
```
Older versions of SQLite could not read a WAL-mode database that was read-only.
... beginning with SQLite version 3.22.0 (2018-01-22).
The -shm and -wal files already exist and are readable.
There is write permission on the directory containing the database ...
The database connection is opened using the immutable query parameter.
```
P4 `uv pip install --python v312/bin/python --only-binary :all: --no-binary proxy-tools -r tv/requirements.txt`
```
 + webencodings==0.6.1
 + websockets==17.4
 + wsproto==1.3.2
 + yarl==1.25.1
 + yfinance==1.8.0
```
(`uv pip compile` earlier: `nicegui==4.1.0`, `pywebview==6.2.1`, `pandas==3.1.2`, `pandas-ta==0.4.71b0`, `yfinance==1.8.0`, 80 packages.)

P5 `TICKVIEW_DATA_DIR=/tmp/ipos-verify-V1/tvdata timeout 30 v312/bin/python main.py --port 8095; curl http://127.0.0.1:8095/; ss -ltn | grep 8095; sqlite mode=ro pragma`
```
GET / -> 200
LISTEN 0 2048 0.0.0.0:8095 0.0.0.0:*
tickview.db  tickview.db-shm  tickview.db-wal
NiceGUI ready to go on http://localhost:8095, http://10.255.255.254:8095, ...
(4,) ['id', 'source', 'symbol', 'timeframe', 'kind', 'points', 'color', 'text', 'options', 'layout']
```
P6 `curl https://raw.githubusercontent.com/zauberzeug/nicegui/v4.1.0/nicegui/ui_run.py | grep host` (bind default)
```
host: str | None = None,
:param host: start server with this host (defaults to ``'127.0.0.1'`` in native mode, otherwise ``'0.0.0.0'``)
host = host or '0.0.0.0'
```
P7 `uv run --python 3.12 --with yfinance==1.8.0 python probe1.py` (4 symbols incl. failing)
```
1.8.0 | elapsed 1.77
['Price', 'Ticker'] 2 ['Adj Close','Close','High','Low','Open','Volume']
index tz Europe/Berlin (77, 24)
2026-12-09 15:30:00+01:00 AAPL 351.80 ... (US bars at :30; XETR at :00)
all-NaN cols: [('Adj Close','ZZZZNOPE.DE'), ('Close','ZZZZNOPE.DE'), ...]; volume ^GDAXI [0.0, 0.0, 0.0]
```
P8 `probe3.py` (patch `YfData.get` to raise `YFRateLimitError`, then `TimeoutError`)
```
RETURNED type DataFrame shape (0, 12) cols [('Adj Close','AAPL'), ('Adj Close','SAP.DE'), ...]
logged: 2 Failed downloads: ['AAPL','SAP.DE']: YFRateLimitError('Too Many Requests. Rate limited. Try after a while.')
shared._ERRORS: {}
TIMEOUT RETURNED shape (0, 12)
logged: $AAPL: possibly delisted; no price data found  (period=5d)
```
P9 `probe2.py` (1h lookback, 1d index)
```
$SAP.DE: 1h data not available for startTime=... The requested range must be within the last 730 days.
1d index tz None datetime64[s]; dates 2026-12-04 .. 2026-12-09
1h lookback 700 -> (27, 6) | 729 -> (27, 6) | 731 -> (0, 6) | 800 -> (0, 6)
```
P4b `probe4.py` (bar starts)
```
America/New_York
2026-12-08 09:30:00-05:00 ... 15:30:00-05:00 (7 bars)
SAP.DE 09:00 ... 17:00 (Volume 0 at 09:00)
regular: 2026-12-09 09:00 -> 17:30 Europe/Berlin
```
P10 `uv run --python 3.12 --with pgserver --with "psycopg[binary]" --with psycopg2-binary python pgprobe.py` (PostgreSQL 16.2, scratch server in /tmp)
```
p3 first rowcount 1
p3 dup rowcount 0
p3 executemany rowcount 2
returning ignored: [] 0
p2 dup rowcount 0 | p2 new rowcount 1 | p2 executemany rowcount 1 | psycopg 3.3.10 / psycopg2 2.9.13
```
P10b `pgv.py` advisory lock on same scratch server (C30 bonus, out of scope): `('16.2',)`, `b try while a holds: (False,)`, `b try after a dies: (True,)`.

P11 `uv run --python 3.12 --with yfinance==1.8.0 python probe5.py` (48 symbols, 36 US/index, 12 XETR/index)
```
48
1h elapsed 1.8s shape (77, 288) all-NaN symbols [] tz America/New_York
1d elapsed 0.9s shape (259, 288) all-NaN symbols [] tz None
AAPL regularMarketTime lag s: 0.84
```
P12 `uv run --python 3.12 --with ta-lib==0.7.1 --with numpy python ta.py`
```
0.7.1 [True, True, True, True]
39.404 2.1319 [26.19, 23.55] 95.473
```
P13 `docker version`, `docker network inspect shared-db-net`, `docker inspect ki-basis-shared-postgres` (read-only)
```
29.1.3
shared-db-net bridge {}
leela-op178-openproject 172.20.0.3/16
ki-basis-shared-postgres 172.20.0.2/16
shared-db-net aliases= ['ki-basis-shared-postgres', 'postgres'] dns= ['ki-basis-shared-postgres', 'postgres', '880bd681acc2']
```
P14 `uv run --python 3.12 --with exchange_calendars python xc.py`
```
4.13.4
XNYS XNYSExchangeCalendar America/New_York ... 09:30 / 16:00, last 2027-12-09
XETR XETRExchangeCalendar Europe/Berlin ... 09:00 / 17:30; holidays 2026-12-24,25,26,31
XNYS 2026-11-27 early close 18:00 UTC; C45 sessions Mon 12-07 .. Fri 12-11, Mon 12-14
week/last API: ['last_session','last_session_close','next_session','previous_session','special_weekmasks','weekmask']
```
P15 `curl https://help.yahoo.com/kb/SLN2310.html` (exchange delays): `Germany Deutsche Boerse XETRA .DE 15 min ICE Data Services`; `United States of America Nasdaq Stock Exchange N/A Real-time`; `NYSE Indices N/A 15 min`.
P16 `curl https://pypi.org/pypi/ta-lib/json`: version 0.8.4 latest; 0.7.1 files include `ta_lib-0.7.1-cp312-cp312-manylinux2014_x86_64...whl`; `exchange-calendars` 4.13.4 `<4,>=3.10`, wheel `py3-none-any`; `yfinance` 1.8.0 (and 1.7.0) listed.
P17 Telegram `curl https://core.telegram.org/bots/api` text search "Markdown style": "To escape characters '_', '*', '`', '[' outside of an entity, prepend the character '\'".
