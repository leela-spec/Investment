# C2 - TickView integration surface (svopex/TickView)

Read date: 2026-12-09. Method: `gh api repos/svopex/TickView/...` and raw file fetches, read only. Nothing cloned, installed or run.
Commit SHA read: `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` (main HEAD, committed 2026-12-07T21:33:06Z). Citation form `path:line@8056c2f` means that file at that SHA. Source excerpts with line numbers are saved in `sources/web-2026-12-09/tickview-code/` (files 00 to 06, cited below as `[src NN]`).
Comments in the code are Czech; statements below are my translation of what the code does, not quotes. Behavior statements come from reading code only (not from running it); anything not confirmed in code is marked UNVERIFIED.

## 1. Architecture

Single Python process (NiceGUI web server plus asyncio background services) with one SQLite file. No separate server/worker split.

| Module / file | Job | Evidence |
|---|---|---|
| `main.py` | Entry point. Args `--port` (default 8095), `--native`, `--open`. Builds `KlineCache`, `AlertEngine`, `ScannerService`, `ReminderService`; starts them in `app.on_startup`; `ui.run(...)` | main.py:19-27, 34-40, 42-54, 77 |
| `tickview/ui/main_window.py` (272 KB) | Single NiceGUI page `/`, all dialogs (alert dialog, settings, watchlists) | main_window.py:312 (`@ui.page("/")`); file size from tree listing [src 00] |
| `tickview/ui/static/lightweight_chart.js` (322 KB) + vendored Lightweight Charts 4.2.3 | Chart rendering and drawing tools in the browser | README.md:123-124; tree listing [src 00] |
| `tickview/providers/` (`base.py`, `yahoo.py`, `binance.py`, `alpaca.py`, `ibkr*.py`, `ctrader.py`) | Data sources behind `DataProvider`; Yahoo polls via yfinance | README.md:114-115; yahoo.py:93-102 |
| `tickview/logic/alerts.py` | Pure alert logic: conditions, triggers, `line_price`, `AlertTracker`, message rendering, webhook payload | logic/alerts.py:33-47, 112-138, 180-249 |
| `tickview/services/alerts.py` | `AlertEngine`: loads active alerts, one stream task per (source, symbol, timeframe), fires, notifies, writes log | services/alerts.py:56-143, 179-237, 374-415 |
| `tickview/services/notify.py` | Telegram `sendMessage` and webhook POST | notify.py:318-333, 354-359 |
| `tickview/logic/cache.py` (`KlineCache`) | SQLite storage: candles, drawings, alerts, alert_log, settings, watchlists, layouts, replay | cache.py:27-127, 190-217 |
| `tickview/config.py` | Paths and `config.yaml` (API keys, Telegram) | config.py:180-204, 270-276 |
| `tickview/services/scanner.py`, `reminders.py` | Indicator scanner and time reminders; they also write into alert_log (scanner via `alert_call` alerts, reminders with `alert_id` 0) | services/alerts.py:348-365, 433-459 |

Start command: `./run.sh [--port N --open]` (macOS/Linux) or `run-windows.bat` (Windows); manual: `python3 -m venv .venv`, activate, `pip install -r requirements.txt`, `python main.py` (README.md:56-62). `run.sh` ends with `exec .venv/bin/python main.py "$@"` (run.sh:132); `run-windows.bat` runs `main.py --open` without args, else passes args through (run-windows.bat:49-54). Server URL `http://localhost:8095` (README.md:62).

Dependencies (`requirements.txt`): `nicegui[native]>=4,<5` (line 4), `httpx>=0.27` (5), `websockets>=12` (6), `pandas>=3,<4` (7), `pandas-ta>=0.4.71b0` (8), `yfinance>=0.2` (9, unpinned upper bound), `ib_async>=2.1` (10), `pyyaml>=6` (11). All unrelated providers (IBKR, Alpaca, cTrader, Binance) are imported unconditionally via `PROVIDERS` (main.py:10, 62). The `[native]` extra pulls pywebview even for a headless server (requirements.txt:3-4).
Python: 3.12 or 3.13 only (`MIN_PYTHON=(3,12)`, `MAX_PYTHON_EXCLUSIVE=(3,14)`, tools/python_supported.py:18-19; reason pandas-ta/numba, requirements.txt:1).
Platform support: Windows via `run-windows.bat` (installs Python via winget or python.org installer if missing, run-windows.bat:80-99); macOS/Linux via `run.sh`, which downloads a standalone Python 3.13.18 (python-build-standalone from github.com/astral-sh, SHA256 check from the same release) into `.python/` if no 3.12/3.13 found (run.sh:15-17, 73-99). README states "runs locally on Windows, macOS and Linux" (README.md:4-5).
Docker: none. systemd: none. CI: none. Packaging (`pyproject.toml`, `setup.py`): none. Evidence: tree grep for `docker|systemd|.service|.github|pyproject|setup.|Makefile|compose` returned no match, and `gh api repos/svopex/TickView/contents/.github` returned 404 (sources 00_repo_meta.md "absence checks").

## 2. Storage

DB: SQLite, file `data/tickview.db` under the project root; folder overridable with env `TICKVIEW_DATA_DIR` (config.py:184-185; README.md:65-66). `data/` is gitignored (.gitignore:8). One shared `sqlite3` connection (`check_same_thread=False`), all operations serialized by an `asyncio.Lock` and run via `asyncio.to_thread` (cache.py:190-199, 202-215, 722-725). WAL enabled at init: `PRAGMA journal_mode=WAL`, `PRAGMA synchronous=NORMAL` (cache.py:213-214). Every write command commits immediately (`_execute_sync`, cache.py:800-803; `save_alert` cache.py:990).

Tables relevant here (cache.py:27-127 [src 02]):

`drawings` (cache.py:44-51, plus ALTERs 169-177)
- `id INTEGER PRIMARY KEY AUTOINCREMENT`, `source TEXT`, `symbol TEXT`, `timeframe TEXT` (timeframe where the drawing was created), `kind TEXT`, `points TEXT` (JSON), all NOT NULL.
- Added later by `ALTER TABLE`: `color TEXT`, `text TEXT`, `options TEXT` (JSON: width, style, visibility), `layout TEXT NOT NULL DEFAULT ''` (id of saved layout; replay drawings use `source` prefixed `replay-`) (cache.py:169-177, 486-489, 181-187).
- `points` JSON: list of `{"time": <seconds UTC>, "price": <float>}` (cache.py:494-495 comment; `add_drawing` writes `json.dumps(points)`, cache.py:560).
- Line kinds usable as alert targets: `hline`, `hray`, `trend`, `ray`, `extended` (logic/alerts.py:59-65).

`alerts` (cache.py:103-114)
- `id INTEGER PRIMARY KEY AUTOINCREMENT`, `source`, `symbol`, `timeframe` (TEXT NOT NULL), `spec TEXT NOT NULL` (JSON), `active INTEGER NOT NULL DEFAULT 1`, `status TEXT NOT NULL DEFAULT 'active'`, `created_at INTEGER NOT NULL` (ms UTC), `last_fired_at INTEGER` (ms UTC), `fire_count INTEGER NOT NULL DEFAULT 0`.
- `spec` JSON keys: `condition`, `target`, `trigger`, `expires_at`, `message`, `notify` (logic/alerts.py:525-535; cache.py:971). `target` for a line is `{"type":"drawing","id":<drawings.id>,"kind":<kind>}` (logic/alerts.py:473-478). Alert-to-line join is therefore `json_extract(alerts.spec,'$.target.id') = drawings.id` (SQLite JSON1; my inference, UNVERIFIED that the JSON1 build is present in the target Python's sqlite3, which is standard in CPython).
- `status` values: `active`, `paused`, `triggered`, `expired`, `error` (logic/alerts.py:50-56).

`alert_log` (fired alert history, cache.py:116-127)
- `id INTEGER PRIMARY KEY AUTOINCREMENT` (ids never reused), `alert_id INTEGER NOT NULL`, `fired_at INTEGER NOT NULL` (ms UTC), `source TEXT`, `symbol TEXT`, `timeframe TEXT`, `price REAL NOT NULL`, `message TEXT NOT NULL`, `delivery TEXT` (JSON list `[{"channel","ok","error"}]`), `seen INTEGER NOT NULL DEFAULT 0` (UI read flag).
- Written on every fire, with the timestamp of the fire (`fired_at`), symbol, timeframe, `price` = candle close at fire time (not the line level), rendered message (services/alerts.py:391-415; cache.py:1038-1060). No column for the drawing id or the line level; use `alert_id` and join to `alerts.spec`. The alert row survives in the log if deleted later ("log records remain", cache.py:1012), but then the join to `spec` is lost.
- Caveats (all code-derived): (a) the log row is written after notification delivery finishes (`_deliver`: `send_notifications` first, then `add_alert_log`, services/alerts.py:409-415), and Telegram/webhook have a 10 s timeout (notify.py:294), so the row may appear up to about 10 s late; a crash in between loses the row (the `alerts.last_fired_at`/`fire_count` update is written earlier, services/alerts.py:388-390 and cache.py:1007). (b) User "Clear log" runs `DELETE FROM alert_log` (cache.py:1112-1114; services/alerts.py:427-431). (c) Scanner/reminder entries also land here with `price` 0.0 and `alert_id` 0 for reminders (services/alerts.py:412-414, 446-459); filter `alert_id > 0` and `source = 'yahoo'`.

Schema churn signal: migrations are ad hoc `ALTER TABLE` plus `PRAGMA user_version` (currently up to 4, data cleanups) (cache.py:168-177, 250-282). `drawings.layout` was added on 2026-12-02 (commit a6d762d916, "Oddeluje kresby mezi ulozenymi rozlozenimi"; commit list in 00_repo_meta.md). An external reader should select explicit columns and check `PRAGMA table_info`.

Outside-process read safety: WAL mode is on (cache.py:213), so a second process can read while TickView writes; the DB is a plain file on the same host. The SQLite-level facts (readers do not block the writer in WAL; a read-only connection still needs access to the `-wal` and `-shm` files; do not place the DB on a network share) are general SQLite behavior and were not verified in this repo or on this machine. TickView has no busy-timeout setting or its own lock file (grep of `cache.py` for `busy_timeout` found nothing, [src 02] shows PRAGMAs 213-214 only). Writers in TickView are short single-statement commits, so reader contention is unlikely but unmeasured (UNVERIFIED).

## 3. Alert engine

Conditions (logic/alerts.py:33-39): `crossing`, `crossing_up`, `crossing_down`, `greater` (Greater Than), `less` (Less Than). Targets: fixed price (`value`), drawing line, indicator signal (logic/alerts.py:11-13, 455-485). No "approach within X%", no proximity/distance condition (grep over `logic/alerts.py` found none; read in full).

Crossing test (logic/alerts.py:141-177): sign of (price - level) before and after; `crossed_up = before < 0 <= after`, `crossed_down = before > 0 >= after`. Exact touch (difference 0) counts as a cross. First observation (`previous is None`) never crosses (165-166). Level for the previous price uses the previous level (moving line handled, 167).

Trigger modes (logic/alerts.py:42-47, 214-249): `once` (alert deactivates after firing), `per_bar`, `per_bar_close`, `per_minute` (60 s throttle). Default for a new alert from the UI: condition `crossing`, trigger `once`, expiry now + 30 days, Telegram on only if Telegram is configured (main_window.py:3238-3245; `DEFAULT_EXPIRATION_MS = 30 * 86_400_000`, logic/alerts.py:104).

Polling and symbol handling:
- `AlertEngine._sync_watchers` creates one asyncio task per distinct (source, symbol, timeframe) among active alerts (services/alerts.py:153-159, 179-207). No batching.
- Each task iterates `provider.stream(symbol, timeframe)`; Yahoo implements it as polling: `POLL_SECONDS_INTRADAY = 15.0`, `POLL_SECONDS_DAILY = 60.0` (base.py:67-68, 280-282; yahoo.py:349-379). For timeframe `1D`, each poll runs `yf.download(symbol, interval="1d", period="5d", auto_adjust=False, progress=False)` in a thread (yahoo.py:302-334, 360-370). So 40-50 symbols on 1D is 40-50 independent Yahoo requests per minute, steady state, 24/7. Arithmetic from those constants, not measured.
- No market-hours gating in the engine (services/alerts.py read in full).
- Yahoo `1D` live candle: the last (partial) daily bar's close is the last traded/delayed price; provider declares data delay about 30 minutes safety margin (`data_delay_ms = 30 * 60_000`, yahoo.py:99-102; README says about 15 min, README.md:83).

Line price formula (logic/alerts.py:112-138):
- `hline`/`hray`: constant `points[0].price`.
- `trend`/`ray`/`extended`: `p1 + (p2 - p1) * (time_s - t1) / (t2 - t1)` with `(t1,p1)=points[0]`, `(t2,p2)=points[1]`, times in UTC seconds; no clamping to the segment, so every sloped kind is extrapolated as an infinite line in both directions (docstring 115-117). `None` if `t1 == t2` or fewer than 2 points.
- Time basis is calendar seconds, not bar index. Evaluation time: in normal triggers `level_at(now_ms / 1000)`, wall clock at poll time (logic/alerts.py:216); for `per_bar_close` it is `bar_time + step_ms`, i.e. the end of the bar (238), which for a daily bar is the next 00:00 UTC.
- The chart draws the same line differently: the browser converts a drawing time to a logical bar index (linear between adjacent bars, one step per timeframe beyond the data) and draws in index space (lightweight_chart.js:2727-2761 [src 06]). Anchor points are snapped to existing bars (`snapPoint`, lightweight_chart.js:2822-2843, `time: logicalToTime(s, index)` with `index = Math.round(logical)`). Result: the visual line is linear in bar index (weekends/holidays take 1 step), the alert level is linear in calendar seconds (weekend takes 2 days). Illustration (arithmetic): anchors Mon 2026-12-07 and Mon 2026-12-14 are 5 bars but 7 days apart; on Fri 2026-12-11 (4 bars after the first anchor) the visual line is at 4/5 = 80 % of the move, the alert line is at 4/7 = 57 %. The two agree only at the anchors and for horizontal lines. This confirms the A1 note. For future points beyond the last bar the chart uses `stepSeconds` (one day per bar on 1D, lightweight_chart.js:2739, 2757), so beyond the data the two bases also differ across weekends.

Expiry: default 30 days after creation (main_window.py:3242; logic/alerts.py:104). Disable: the alert dialog has a checkbox "Bez expirace (open-ended)" which stores `expires_at = None` (main_window.py:5033, 3276-3277, 3298-3315); `is_expired` returns false when `expires_at` is None (logic/alerts.py:344-347). Expiry is checked every 30 s and on each candle (services/alerts.py:50, 225-227, 302-309); expired alerts become `active=0, status='expired'` (services/alerts.py:325-328).

Re-arm behavior:
- `once`: after firing the alert is deactivated, `status='triggered'` (services/alerts.py:385-388). Re-arm needs a UI action: edit and save re-activates (`active=1,status='active'`, cache.py:983-986), or bulk "restart_inactive" (cache.py:1023). No automatic re-arm.
- `per_bar`: at most once per bar for that alert; for `crossing` it still needs a new sign change (logic/alerts.py:225-226, 165-177).
- Tracker state (previous price/level) lives in memory only (services/alerts.py:77-81, 127-136). After a restart `previous_price` is `None`, so a cross that happened while the process was down is not reported, and the first poll after start only seeds the previous price (logic/alerts.py:165-166; first poll yields only the last candle, base.py:123-124).
- Missing drawing: if the drawing id no longer exists when a candle arrives, the alert is set `status='error'` (services/alerts.py:231-234). The engine caches the drawing after first load until the UI calls `drawing_changed` (services/alerts.py:296-300, 173-175), so an external edit of the `drawings` table is not seen until restart or alert reload (`reload()` clears the cache, 137). UNVERIFIED which UI actions call `drawing_changed`.

## 4. Notification

Telegram path: `AlertEngine._fire_rendered` -> `_deliver` -> `send_notifications` -> `send_telegram` (services/alerts.py:374-415, 489-517; notify.py:318-333). HTTP POST `https://api.telegram.org/bot<token>/sendMessage` with JSON `{"chat_id", "text" (cut to 4096), "disable_web_page_preview": true}`, timeout 10 s (notify.py:291-294, 327-331). No retry, no parse_mode, no rate limit handling; failure only recorded in `alert_log.delivery` (services/alerts.py:511-516).
Message template: `"{prefix}{message}\n{symbol} · {timeframe}"` plus `" · {price:g}"` if a price exists; prefix `"⏰ "` (services/alerts.py:489-504). `{message}` is the alert's own message, default `"<symbol>, <tf> <Condition> <line kind>"` (e.g. "AAPL, 1D Crossing trend line", logic/alerts.py:368-382), with placeholders `{{ticker}}`, `{{exchange}}`, `{{interval}}`, `{{close}}`, `{{time}}` (UTC ISO), `{{signal}}`, `{{message}}` rendered at fire time (logic/alerts.py:385-418). Max message length 1000 chars (logic/alerts.py:102).
Config keys: `config.yaml` section `telegram: {bot_token, chat_id}` at the project root (config.example.yaml:32-34; notify.py:297-300; config.py:188). `config.yaml` is gitignored (.gitignore:13) and written with mode 0600 on creation (config.py:270-276). The file is re-read from disk on every send (notify.py:299, services/alerts.py:500). Telegram can also be set in the UI (Settings, main_window.py:2622, 4882).
To stop TickView itself from sending Telegram: leave the `telegram` section empty (then the default alert gets `notify.telegram=false`, main_window.py:3244) or untick Telegram per alert. If an alert has Telegram on but config is empty, only a "not configured" delivery error is logged (services/alerts.py:499-508).

Webhook: yes, per alert (field `notify.webhook`, set in the alert dialog; no global webhook) (logic/alerts.py:99, 436-452). Delivery: HTTP POST of the rendered alert message (not a structured event) to the URL; if the message parses as a JSON object or array it is sent as `application/json; charset=utf-8`, otherwise `text/plain; charset=utf-8`; timeout 10 s; status >= 400 is an error (logic/alerts.py:421-433; notify.py:354-359). Only the placeholders listed above are available (logic/alerts.py:401-418): no alert id, no drawing id, no line level. A JSON message template could carry `{"ticker":"{{ticker}}","close":{{close}},"time":"{{time}}","interval":"{{interval}}"}` (my construction; `{{close}}` is an empty string if no price, which would break the JSON; UNVERIFIED in runtime). Webhook URL must match `^https?://[^\s/]+\S*$` (logic/alerts.py:445). No retry, no signature, no auth header.

## 5. Data

yfinance usage: `yf.download(symbol, interval=..., auto_adjust=False, progress=False, [period | start,end])` inside `asyncio.to_thread` (yahoo.py:302-334). Polling: `period="5d"` for daily, `"1d"` intraday, `"1mo"` weekly, `"2y"` monthly timeframes (yahoo.py:353-363). Timeframes 1W, 1M and others are composed from 1D bars; hourly from 15m (yahoo.py:113-134). Search/describe via `yf.Search` (yahoo.py:223-226, 251-253). `yfinance>=0.2` is not upper-bounded (requirements.txt:9).
`.DE` tickers: no special download code; the symbol is passed through unchanged (symbols are upper-cased in `split_symbol`, base.py:454-457). `.DE` is mapped to timezone `Europe/Berlin` and currency `EUR` by suffix (yahoo.py:50, 69, 211-216, 194-209). Daily bars: naive index timestamps are localized to UTC, so a daily bar's `open_time` is 00:00 UTC of the trading date (yahoo.py:286-289) [reasoning from the code; no live data checked]. Intraday index is tz-aware and converted to UTC (yahoo.py:289).
Rate limiting/backoff: the Yahoo provider has no `RateLimiter`. `RateLimiter` (min interval plus exponential backoff after 429) is used by Binance, Alpaca, cTrader and IBKR only (base.py:353-409; `grep` hits in binance.py:81,103-118, alpaca.py:81,120-134, ctrader.py:318, ibkr.py:292). For Yahoo the only protections are the fixed poll interval and the `TICKER_TTL_S = 60.0` throttle for watchlist prices (yahoo.py:89-90, 147-149). A comment says background requests (alerts/scanner) yield to chart requests (base.py:338-350), but that logic sits in `RateLimiter`, which Yahoo does not use, so it does not apply to Yahoo (derived from the grep; UNVERIFIED at runtime).
Stale/missing data:
- An exception from the fetch yields one `StreamStatus(connected=False)` (once per outage) and the loop retries at the next poll interval, no backoff growth (base.py:81-102, 303-335).
- The alert engine ignores `StreamStatus` entirely (services/alerts.py:190-192): no alert, log entry or Telegram message on a data outage, and no staleness check on the candle time.
- An empty frame becomes an empty candle list (yahoo.py:272-273), which produces no fresh candle (base.py:121-130), so a silently empty Yahoo response is indistinguishable from "no new price". Whether yfinance raises or returns an empty frame on 429/delisting is UNVERIFIED (not read).
- Price spike filter: `clip_spikes` trims suspicious wicks on the last candles (yahoo.py:336-339, 373-376; base.py:247-277); it clips highs/lows, not closes. Crossing is evaluated on `candle.close` (logic/alerts.py:219), so it is not affected, but any consumer using high/low from the cache should know it is filtered.

## 6. Security and ops

- Authentication on the web UI: none found. Searches over `main.py` and `tickview/**/*.py` for `storage_secret|basic_auth|login|password|middleware|CORS|@app.get|@app.post|api/` returned only password-type input fields for secrets (main_window.py:4882, 4917-4935), provider API paths (binance.py) and the single route `@ui.page("/")` (main_window.py:312). The only other served path is static files (main.py:73). No `/api` or webhook-receiving route exists, so TickView cannot receive data from IPOS over HTTP.
- Bind address/port: `ui.run(title=..., port=args.port, reload=False, native=args.native, show=args.open)` with no `host` (main.py:77) and no `--host` CLI option (main.py:21-27). NiceGUI documents the default host as `127.0.0.1` in native mode, otherwise `0.0.0.0` (nicegui `ui_run.py:91, 238, 249`, fetched from `zauberzeug/nicegui` main on 2026-12-09, latest release tag v4.1.0; the installed 4.x version may differ, UNVERIFIED). Consequence if that holds: the unauthenticated UI (including Settings with the Telegram token and the ability to edit/delete alerts and drawings) listens on all interfaces. Mitigation needs a firewall, a reverse proxy with auth, or a small patch to pass `host=`.
- CORS: no CORS configuration in the code (grep above). Not further verified for NiceGUI defaults.
- Secrets: `config.yaml` (gitignored, 0600 on creation) for Telegram token and Alpaca/cTrader/IBKR keys; never in the DB (docstring notify.py:1-5; config.py:270-276). The settings UI writes them back to `config.yaml` (main_window.py:2622-2644).
- Logging: stdlib `logging` loggers per module; no handler configuration in the repo (grep for `basicConfig|FileHandler|setLevel` found nothing). Fired alerts are not logged via `logging`; the audit record is the `alert_log` table. Only errors/warnings use the logger (services/alerts.py:205, 277, 313).
- Outbound calls: Python code references only Telegram API (notify.py:16), Binance, Alpaca, cTrader, CFTC (`publicreporting.cftc.gov`), IBKR local socket, and yfinance (Yahoo); plus help links that are only literal URL strings in dialogs (main_window.py:4879-4930, about_dialog.py:18-26). No analytics/telemetry endpoint found in `main.py` or `tickview/**/*.py` (grep for `https?://` in .py files). The vendored/static JS and CSS I fetched (`lightweight_chart.js`, `style.css`, `color_picker.js`, `chart_snapshot.js`) contain no external URLs. NiceGUI itself and yfinance were not audited for telemetry or font/CDN fetches (UNVERIFIED). `run.sh` fetches a Python build from github.com on first run if no suitable Python exists (run.sh:15-17, 79-82).
- Write path from TickView to brokers: none (README.md:41-42, "does not send orders").
- License: Apache-2.0 (GitHub API `license.spdx_id`, `LICENSE` file 11,358 bytes; README.md:146-150). Vendored Lightweight Charts is Apache-2.0 (README.md:149-150).

## 7. Integration recommendation

Goal: hourly grouped Telegram digest of fired line alerts, plus an IPOS rule evaluator using daily prices, without forking TickView.

Options compared:

| Option | Pros | Cons |
|---|---|---|
| A. Read `alert_log` (and `alerts`, `drawings`) read-only from the IPOS digest job | No TickView patch; full history incl. timestamps, symbol, price, message, delivery; monotonic `id` cursor (AUTOINCREMENT, cache.py:117) for "new since last digest"; works while TickView runs (WAL); same file also holds the line anchors | Schema is private and changing weekly (ALTER migrations, `layout` column added 2026-12-02); log rows are not stable (user can clear the log, cache.py:1112); no drawing id/level in the log (join via `alerts.spec`); rows can appear up to about 10 s late; need same-host file access (fine for the Windows build and the Kubuntu build; not across machines) |
| B. Per-alert webhook to an IPOS endpoint | Push, near real time, documented in code (notify.py:354-359) | URL must be typed in each alert (no global default); payload is only the rendered message with limited placeholders, no alert/drawing id; no retry; IPOS would need a listener; JSON template with `{{close}}` can break on empty price |
| C. Log tail | None | TickView writes no fire log through `logging` (see section 6); not viable |
| D. Small patch (e.g. extra insert into a digest table or global webhook) | Clean contract | Creates a fork to maintain against a repo with about 6 commits per day on average; owner wants to avoid forking |

Recommendation: option A. Concretely: (1) Keep TickView's own Telegram off (empty `telegram:` section, section 4) so the hourly IPOS digest is the only Telegram sender. (2) IPOS opens `data/tickview.db` read-only (`sqlite3.connect("file:...?mode=ro", uri=True)`; confirm on both OSes, UNVERIFIED) and every hour runs `SELECT id, alert_id, fired_at, source, symbol, timeframe, price, message FROM alert_log WHERE id > :cursor AND alert_id > 0 AND source = 'yahoo' ORDER BY id`, groups by symbol/line, sends one message, stores the cursor in IPOS state. Do not write to the `seen` column (it drives the UI badge, cache.py:1104-1110). (3) Resolve the line via `alerts.spec` `$.target.id` to `drawings`. (4) Guard against schema drift: pin the tested commit SHA, check `PRAGMA table_info` for the expected columns at startup, fail loudly with a Telegram/health warning if they differ. (5) For "approached" (not fired) events, TickView has no condition; compute them in IPOS (below).

Can IPOS read the stored line definitions to evaluate lines itself? Yes. `drawings.points` is a JSON array of `{"time": seconds UTC, "price": float}`; `kind` in {hline, hray, trend, ray, extended}; two anchors for sloped lines are `points[0]` and `points[1]` in stored order (not sorted by time), `source`/`symbol` identify the instrument (e.g. `yahoo`, `SAP.DE`) (cache.py:44-51, 491-517, 672-688; logic/alerts.py:112-138). Filter `source NOT LIKE 'replay-%'` (cache.py:181-187, 662-663) and take all layouts (`layout` column), since the same symbol can have separate drawings per saved layout (commit a6d762d916). Anchors are snapped to real bar open times (lightweight_chart.js:2822-2843), so IPOS can map anchor timestamps to its own trading-day index exactly and evaluate lines linear in bar index (what the owner sees), instead of in calendar seconds. A drawing in TickView is not the same as an alert: a line only fires if an alert references it; IPOS should evaluate all drawings, or only those with an alert row, by owner choice.

## 8. Risks

- Maturity: repo created 2026-11-15; 134 commits by 2026-12-07 (GitHub commits endpoint `rel=last` page 134 with `per_page=1`); burst days 19, 32, 13, 20 commits (00_repo_meta.md); 4 stars, 0 issues, 0 releases, 0 tags; version 0.9.1 (tickview/__init__.py:3). Single contributor (`gh api .../contributors`: one login, 117 contributions; all commit authors shown are the same person).
- Churn: commit rule requires a version bump for every user-visible change (CLAUDE.md:110-117) so expect continuous change; most recent commits are UI/drawing features, not alert fixes (commit list in 00_repo_meta.md).
- AI-assisted: `CLAUDE.md` with project instructions is in the repo root (CLAUDE.md:1-26). `llms.txt` and an IndexNow key file are also present (tree listing). I cannot establish the proportion of generated code (UNVERIFIED).
- Tests: `tests/` has 10 test files (about 211 KB in total by tree sizes), `python -m unittest` (README.md:63); `tests/test_alerts.py` has 17 test functions covering conditions, `line_price`, trackers, alert engine fire/expire/bulk/log (test names read, tests not run). No CI config in the repo (section 1), so test status at HEAD is unknown.
- Behavioral risks for our use: (1) calendar-second line math differs from the visual bar-index line (section 3), so TickView alerts can fire at levels that differ from what the owner sees on sloped lines; (2) in-memory tracker state loses crossings during downtime (section 3); (3) Yahoo polled per symbol with no throttle or outage alarm, silent data gaps (section 5); (4) unauthenticated UI probably bound to all interfaces (section 6); (5) private DB schema, no migration contract (section 2).
- Dependency risk: `pandas>=3,<4` plus `pandas-ta` (beta pin `>=0.4.71b0`) restricts Python to 3.12-3.13 (requirements.txt:1, 7-8); Kubuntu default Python may not match, then `run.sh` downloads its own (run.sh:73-99).
- Not done: no run, no live Yahoo test, no `.DE` end-to-end test, no read of `scanner.py`/`reminders.py` beyond how they touch `alert_log`, no read of the NiceGUI/yfinance versions that would be installed.

## Integration points for IPOS

| Interface | Direction | Format | Stability risk |
|---|---|---|---|
| `data/tickview.db` table `alert_log` (read-only SQLite, WAL) | TickView -> IPOS digest | Rows: id, alert_id, fired_at (ms UTC), source, symbol, timeframe, price (close at fire), message, delivery JSON, seen | Medium: private schema, ALTER-based migrations, user can clear the log; mitigate with column check at start and cursor on `id` |
| `data/tickview.db` tables `alerts` + `drawings` (read-only) | TickView -> IPOS evaluator | `alerts.spec` JSON (condition, target.id, trigger, expires_at, notify); `drawings.points` JSON `[{time (s UTC), price}]`, `kind` | Medium-high: `layout` column added 2026-12-02; JSON keys can change; check `PRAGMA table_info` and `user_version` |
| Per-alert webhook URL (`spec.notify.webhook`) | TickView -> IPOS HTTP endpoint | POST body = rendered message; JSON only if the template is valid JSON; no id fields, no retry | Medium: manual per-alert setup, no auth/signature, payload limited to 7 placeholders |
| Telegram `sendMessage` (TickView-side) | TickView -> Telegram | `text` string; one message per fire | Low risk but must be disabled to keep the hourly digest the only sender (empty `telegram:` section) |
| `config.yaml` (`telegram`, others) | Admin -> TickView | YAML at project root, 0600 | Low; keep out of IPOS repo |
| Yahoo (yfinance) 1D polling | TickView -> Yahoo | `yf.download(period=5d, interval=1d)` per symbol per 60 s, unthrottled | Medium-high at 40-50 symbols; shares the Yahoo IP quota with any IPOS Yahoo use |
| Web UI `http://<host>:8095` | Owner -> TickView | NiceGUI page, no auth, no API | High if bound to 0.0.0.0 on the server (firewall or reverse proxy required); UI is the only way to create/re-arm alerts |
| Process start (`run.sh` / `run-windows.bat` / `python main.py --port N`) | Operator -> TickView | CLI args `--port`, `--native`, `--open` | Medium: no systemd unit or Docker file; Linux move needs a hand-written service and Python 3.12/3.13 |
