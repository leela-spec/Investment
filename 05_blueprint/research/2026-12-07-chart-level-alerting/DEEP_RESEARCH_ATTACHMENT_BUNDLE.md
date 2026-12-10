# Attachment bundle: IPOS chart-alert pipeline specs (generated, do not edit)
Files in order. Each section starts with its repository path.


=============== FILE: 05_blueprint/research/2026-12-07-chart-level-alerting/findings/E0_claims_for_verification.md ===============

---
okf_version: "0.2"
type: Register
id: IPOS-ALERT-CLAIMS-001
title: "Chart alerts: falsifiable claims for the external verification run"
description: "Falsifiable claims about external behavior that the chart-alert spec bundle depends on, with falsifier and primary source class, for the Gemini Deep Research run."
tags: [ipos, chart-alerts, verification, claims, register]
status: draft
as_of: 2026-12-09
---

# Claims for the external verification run

**Bottom line:** 54 claims (18 P0, 27 P1, 9 P2) cover every `VERIFY` line in the seven module specs (35 lines, merged to 29 claims), every external-behavior assumption behind edges E01 to E21, and three end-to-end claims (C17, C18, C41). A claim marked refuted or unconfirmed by primary sources blocks the build step named in its spec reference.

## Reading rules

- **Priority.** P0: if false, the first vertical slice cannot run or silently loses alerts. P1: if false, a module runs but degrades or leaks. P2: verify before the first real week.
- **Spec ref.** `file:line` points at the `VERIFY` line in section 10 or at the requirement ID the claim supports. Specs: [specs/chart-alerts/](../../../specs/chart-alerts/index.md).
- **Evidence rule.** A confirmation MUST name the primary source (file and line at a pinned version, or a documentation URL with the date read). A forum post or a secondary summary does not confirm a claim.
- **Not external.** Edges E04, E05, E06, E09, E12 (the scheduler call itself), E15, E17, E18, E19 and E20 are in-process calls, file reads or SQL statements inside IPOS. E21 (HTTP probe of `tickview`) is external and carries C54. They carry no external-behavior claim beyond the claims below.

## Claims

| Claim ID | Priority | Claim | Module/Edge | Spec ref | Falsifier | Primary source class |
|---|---|---|---|---|---|---|
| C01 | P0 | A SQLite database in WAL mode, written by the `tickview` container, can be read by the `ipos-watch` container through a read-only volume mount (`:ro`) and a `file:...?mode=ro` URI, without error and without a stale view, while TickView keeps writing. | LINES, E03 | `line-source.md:151`, `operations.md:217`; R-LINES-02, R-LINES-23, T-LINES-06 | Opening fails (`unable to open database file`, `attempt to write a readonly database`) because `-shm` cannot be created on a read-only mount, or the reader never sees committed rows. | SQLite docs (WAL, read-only databases, `?mode=ro`, `immutable`); Docker docs (volumes, `:ro`) |
| C02 | P0 | At commit `8056c2f193ebdfdf64c2223ac44e1ebc7756013a`, the `drawings` table has the columns `id, source, symbol, timeframe, kind, points, layout`; `kind` takes `hline, hray, trend, ray, extended`; `points` is a JSON list of `{time (UTC seconds), price}`; `PRAGMA user_version` is at most 4. | LINES, E03 | `line-source.md` section 2, section 8; R-LINES-03, R-LINES-04, R-LINES-06 | The pinned commit's `cache.py` creates or migrates different column names, kinds, point shapes or a higher `user_version`. | TickView repo at commit 8056c2f193ebdfdf64c2223ac44e1ebc7756013a (`cache.py`, `logic/alerts.py`) |
| C03 | P0 | TickView stores the literal `1D` in `drawings.timeframe` for a drawing made on the daily chart, and the literal `yahoo` in `drawings.source` for the Yahoo provider. | LINES, E03 | `line-source.md:152`; R-LINES-05, R-LINES-10, `daily_timeframe_value` | Another literal (`1d`, `D`, `daily`) is stored, so LINES skips every sloped line as a wrong timeframe. | TickView repo at 8056c2f (`providers/yahoo.py`, `providers/base.py`, `cache.py`) |
| C04 | P0 | TickView snaps a drawing's anchor points to the time of an existing chart bar, so each anchor of a drawing made on a daily chart is the UTC date of a real exchange session. | LINES to LINEEVAL, E04 | ASSUMPTIONS A2; R-LINEEVAL-03, F-LINEEVAL-02; `line-source.md` section 2 | The saved `points[].time` can be a non-session day or an interpolated time, so LINEEVAL skips lines with F-LINEEVAL-02. | TickView repo at 8056c2f (`lightweight_chart.js` `snapPoint`, drawing save path) |
| C05 | P0 | TickView draws a sloped line in bar-index space (equal step per bar, weekends and holidays collapsed), so the trading-day index formula of LINEEVAL reproduces the line the owner sees, and TickView's own alert math (calendar seconds) is the one that differs. | LINEEVAL, E04 | `line-evaluator.md` section 3 worked example; R-LINEEVAL-02; T-LINEEVAL-01; ASSUMPTIONS A2, D11 | The chart renders sloped lines in calendar-time space, so the IPOS value differs from the drawn line on a post-weekend date. | TickView repo at 8056c2f (`lightweight_chart.js`, `logic/alerts.py:112-138`) |
| C06 | P0 | The `tickview` image builds from the pinned commit on a `python:3.12` base without GUI libraries, starts with `python main.py --port 8095` (no `--native`, no `--open`), reads its data directory from `TICKVIEW_DATA_DIR`, and serves the UI inside the container. | tickview, E13 | `line-source.md:155`, `operations.md:219`; R-LINES-20, R-LINES-21, R-LINES-23 | `pip install -r requirements.txt` fails or pulls `pywebview`/GUI libraries, the flag or env name does not exist, or the app exits headless. | TickView repo at 8056c2f (`requirements.txt`, `main.py`, config loader); NiceGUI docs; Docker docs (Python images) |
| C07 | P0 | A single batched `yfinance.download(tickers=[...], interval="1d" or "1h", auto_adjust=False)` for 40 to 50 symbols returns one frame whose column layout (MultiIndex order, `group_by`) is documented, and a symbol that fails appears as all-NaN columns or in `yfinance.shared._ERRORS` (state which). | PRICE, E01 | `price-feed.md:135`; R-PRICE-03, R-PRICE-08, F-PRICE-02, F-PRICE-03 | The layout differs from the one PRICE splits, or a failed symbol is silently absent with no error signal. | yfinance repo source at the pinned version (`multi.py`, `shared.py`); yfinance docs |
| C08 | P0 | When Yahoo answers HTTP 429 (rate limited), `yfinance.download` at the pinned version raises an exception, or returns an empty frame with a recorded error (state which). | PRICE, E01 | `price-feed.md:134`; F-PRICE-01, R-PRICE-08 | The call returns a normal-looking frame with stale or partial data and no error, which PRICE cannot tell from "no new price". | yfinance repo source at the pinned version (`base.py`, `utils.py`, `exceptions.py`); yfinance issue tracker |
| C09 | P0 | For `interval="1h"` on `XETR` (`.DE`), `XNYS` and `XNAS` symbols, `yfinance` returns bar timestamps at the bar start in exchange-local time (tz-aware), and the last bar of a session is a partial bar (for example 17:00 to 17:30 on XETR) that is flagged only by its timestamp. | PRICE, E01 | `price-feed.md:138`; R-PRICE-09, R-LINEEVAL-04, R-LINEEVAL-05, T-PRICE-03 | Timestamps are bar end, UTC-naive, or the partial last bar is absent or merged, so `complete` and the touch/cross windows are wrong. | yfinance repo source (`scrapers/history.py`); Yahoo chart API behavior documented in the yfinance docs; exchange_calendars docs (session open/close) |
| C10 | P0 | For `1d` bars of `.DE` and US symbols, `yfinance` indexes each daily bar at exchange-local midnight (tz-aware or naive), so the session date is the local date of the index and not the UTC date. | PRICE, E01 | R-PRICE-10, T-PRICE-04; `price-feed.md` section 3 `session_date` | The index is already UTC midnight, or the local date and the session date differ on some bars (for example around DST changes). | yfinance repo source (`scrapers/history.py`); exchange_calendars docs |
| C11 | P0 | `yfinance` serves `interval="1h"` only for a bounded lookback (state the limit in days), and a request beyond it returns an error or an empty frame. | PRICE, E01 | `price-feed.md:136`; R-PRICE-06 | The limit is shorter than the longest outage PRICE must recover from, or the call silently returns less data than requested. | yfinance docs and repo source (`PERIOD`/interval validation); Yahoo chart API limits as documented by yfinance |
| C12 | P0 | Telegram legacy `Markdown` parse mode rejects a `sendMessage` text only when `_`, `*`, `` ` `` or `[` is unmatched or unescaped, and replacing exactly these four characters with a space leaves a text that the API accepts for any other UTF-8 input (including German umlauts). | DIGEST, E11 | `digest-sender.md:152`; R-DIGEST-11, F-DIGEST-03, T-DIGEST-06 | Another character (for example a backslash, or `]` or `(` after a `[`) can still cause HTTP 400, or four characters are not enough, or a non-ASCII character is rejected. | Telegram Bot API docs (formatting options, `parse_mode` Markdown) |
| C13 | P0 | On PostgreSQL 16, `INSERT ... ON CONFLICT (event_id) DO NOTHING` reports 0 affected rows for an ignored duplicate through the chosen Python driver (`psycopg` 3 or `psycopg2`), so `(inserted, ignored)` counts are exact. | EVENTS, E07, E08, E09 | `event-store.md:143`; R-EVENTS-02, R-EVENTS-03, T-EVENTS-01 | `rowcount` is -1 or 1 for an ignored row, or the driver batches `executemany` so per-row counts are lost. | PostgreSQL 16 docs (INSERT, ON CONFLICT); psycopg docs |
| C14 | P0 | `exchange_calendars` installs on Python 3.12 and exposes `XNYS`, `XNAS` and `XETR` with holidays, early closes, session open and close times, and a lookup for the last session of a calendar week. | OPS, LINEEVAL, RULES | `line-evaluator.md:160`, `operations.md:213`, `rule-evaluator.md:151`; R-OPS-03, R-LINEEVAL-03, R-RULES-07 | A code is missing, a wheel is not available for 3.12, or no API gives the last session of a week (then a resample rule is needed). | exchange_calendars docs and repo (`pyproject.toml`, calendar classes); PyPI metadata |
| C15 | P0 | TA-Lib 0.7.1 installs on a `python:3.12` Docker image (wheel or C library build), and `talib` exposes `RSI`, `ATR`, `STOCH`, `SMA` as `TechnicalEngine` uses them. | RULES, LINEEVAL | `line-evaluator.md:161`, `rule-evaluator.md:150`; R-RULES-03, R-LINEEVAL-11 | No wheel exists for 3.12 and the C library build fails on the slim base. | TA-Lib Python repo and PyPI metadata (wheels, build docs); Docker docs |
| C16 | P0 | A Compose service attached to the external network `shared-db-net` resolves the hostname `postgres` to the shared Postgres container on port 5432 (by service name or network alias), and a service on the project default network only cannot reach it. | OPS, E02 | R-OPS-13, `operations.md` section 8 (Networks), T-OPS-07; ASSUMPTIONS A9 | `postgres` does not resolve (the container name is `ki-basis-shared-postgres` with no alias), or the default network can reach Postgres. | Docker docs (Compose networks, `external: true`, embedded DNS); live `ki-basis` compose files |
| C17 | P0 | Free Yahoo data through `yfinance` is sufficient for hourly checks of US and XETRA symbols: it returns usable `1h` and `1d` bars for 40 to 50 symbols each hour in market hours, with a delay small enough for the `max_age_1h` limit below 90 minutes. | PRICE, E01 (end to end) | ASSUMPTIONS A3, F1; R-PRICE-03; `price-feed.md` section 3 (Max age) | Primary sources show typical delays above the limit, blocking of hourly multi-symbol polling, or no `1h` data for XETR. | yfinance repo source and issue tracker; Yahoo exchange delay table; documented rate behavior |
| C18 | P0 | The hourly chain (two batched downloads for 50 symbols, line and rule evaluation, digest) completes well inside the 60-minute slot, including the retry budget, for 50 symbols. | OPS, PRICE, DIGEST (end to end) | `operations.md:225` (run time limit OPEN); R-OPS-04, `send_attempts`, T-LINEEVAL-07 | Documented or reported download times and rate limits imply a run longer than the slot, so runs overlap and F-OPS-03 fires every hour. | yfinance repo source (threads, timeouts); Telegram Bot API limits; measured F1 probe (5 symbols in 1.7 s, 5m) |
| C19 | P1 | With `auto_adjust=False`, `yfinance` `Close` is split-adjusted and not dividend-adjusted, and a later split restates the full history. | PRICE, E01 | `price-feed.md:133`; R-PRICE-04, R-PRICE-11, F-PRICE-06 | `Close` is dividend-adjusted, or split restatement is not applied retroactively. | yfinance docs and repo source (`auto_adjust`, `repair`); Yahoo chart API semantics |
| C20 | P1 | At the pinned `yfinance` version, passing a custom `requests.Session` breaks or degrades downloads (the library uses its own session type), so omitting it is correct. | PRICE, E01 | R-PRICE-03 ([DB7], [RPT L8]) | A custom session is supported and needed for retries or proxy. | yfinance repo source at the pinned version; release notes |
| C21 | P1 | Yahoo tolerates hourly polling of 40 to 50 symbols plus TickView's chart polling (15 s intraday, 60 s daily per open chart) from one IP for weeks without blocking. | PRICE, E01, tickview | `price-feed.md:137`; ASSUMPTIONS A3; `line-source.md` section 9 | Documented or widely reported throttling below this load, or TickView polling uses the same quota unbounded. | yfinance issue tracker and source; TickView repo at 8056c2f (`providers/yahoo.py` poll constants) |
| C22 | P1 | Yahoo's delay for XETR and for NYSE/Nasdaq data is no more than 20 minutes (XETR observed 20 minutes behind), and `data_delay_allowance` can be set from the published delay. | PRICE, E01 | `price-feed.md` section 8; ASSUMPTIONS F1; R-LINEEVAL-06 | A published delay is larger, or the delay varies by instrument. | Yahoo Finance exchange delay documentation; yfinance docs |
| C23 | P1 | A `1d` bar marked complete by the exchange calendar after the close is final: the next download returns the same OHLCV for that session (no later revision beyond restatement for corporate actions). | PRICE, RULES | `rule-evaluator.md:152`; R-RULES-02, R-RULES-08, R-PRICE-09 | Yahoo revises the last daily OHLCV after the close (late prints), so RULES evaluates a bar that later changes. | yfinance issue tracker and source; exchange data-vendor notes |
| C24 | P1 | TickView draws and evaluates `hray` as a horizontal ray that extends to the right of its anchor only (not leftward); TickView's alert math uses the constant `points[0].price`. | LINES | `line-source.md:153`; extension table in section 3 (`FLAT_FROM_P1`) | `hray` is drawn or evaluated on the full width, or leftward, so `FLAT_FROM_P1` differs from the owner's expectation. | TickView repo at 8056c2f (`logic/alerts.py:59-65,112-138`, drawing tools in the JS) |
| C25 | P1 | TickView writes a drawing to SQLite when the owner finishes or edits it (not only on page close), so a change is visible to a read at the next hourly run. | LINES, E14 | DB15 (D0), ASSUMPTIONS D3; `line-source.md` E14 row | Edits are held in the browser until another action, so changed lines are missed for hours. | TickView repo at 8056c2f (drawing save path, `cache.py` writers) |
| C26 | P1 | With an empty `telegram` config section and zero active alerts, TickView sends no Telegram message and starts no alert stream task. | tickview | `line-source.md`; R-LINES-24, R-LINES-25 | A default token or a startup task still sends messages or polls Yahoo per symbol. | TickView repo at 8056c2f (`services/alerts.py`, `notify` code, config loader) |
| C27 | P1 | NiceGUI at the pinned version binds all interfaces by default in non-native mode, so the Compose publish rule (`127.0.0.1:8095:8095`) is the only protection. | tickview, E13 | `line-source.md:154`; R-LINES-22, T-LINES-07 | NiceGUI binds loopback by default (publish is then moot), or `main.py` sets another host. | NiceGUI docs and source at the version in TickView's `requirements.txt` |
| C28 | P1 | A container port published as `127.0.0.1:8095:8095` by the WSL2 Docker engine is reachable from the Windows browser at `http://127.0.0.1:8095`. | tickview, E13 | `line-source.md:157`, `operations.md:216`; R-LINES-22 | Windows cannot reach it with loopback (WSL NAT needs `0.0.0.0` or mirrored networking), so the owner cannot draw. | Microsoft WSL docs (networking, localhost forwarding, mirrored mode); Docker docs (published ports) |
| C29 | P1 | The SQLite `?mode=ro` URI and `busy_timeout` behave as the spec assumes on Linux (container) and on Windows (dev tests): read-only open, wait on a writer lock, no write attempt. | LINES, E03 | `line-source.md:158`; R-LINES-02, `sqlite_busy_timeout` | `mode=ro` on a WAL file under a writer still blocks or errors beyond the timeout. | SQLite docs (URI filenames, busy handling, WAL locking); Python `sqlite3` docs |
| C30 | P1 | A Postgres session-level advisory lock is released when its connection dies (container crash or network loss), so a crashed run cannot hold the run lock forever. | OPS | `operations.md:214`; R-OPS-04, F-OPS-03 | The lock outlives the connection (pooler in transaction mode, or server keeps the session), so every later slot is `SKIPPED`. | PostgreSQL 16 docs (advisory locks, session behavior) |
| C31 | P1 | Docker containers with `restart: unless-stopped` start again after a Windows reboot or `wsl --shutdown` once the WSL2 distro starts, with the documented keep-alive in place. | OPS | `operations.md:215`; INV-06 | Containers stay stopped until manual start, so the service and the heartbeat are absent after a reboot. | Docker docs (restart policies, daemon start); Microsoft WSL docs (systemd, lifecycle) |
| C32 | P1 | Telegram's `sendMessage` limit is 4,096 characters, so a 3,900-character split (house bound `max_chars`) leaves margin; state the unit (characters after entity parsing, or UTF-16 code units). | DIGEST, E11 | `digest-sender.md:151`; R-DIGEST-03, T-DIGEST-03 | The limit is below 3,900 characters, or the unit counts more than one unit per character (for example umlauts), so a 3,900-character part is rejected. | Telegram Bot API docs (`sendMessage`) |
| C33 | P1 | Telegram answers HTTP 429 with a `retry_after` value, and a private chat tolerates about one message per second and bursts of several without a ban. | DIGEST, E11 | `digest-sender.md:153`; R-DIGEST-07, `send_attempts`, `retry_wait_s` | The documented limits make split digests (several parts per trigger) hit 429. | Telegram Bot API docs (FAQ: broadcasting limits, `ResponseParameters`) |
| C34 | P1 | A `requests` exception text (for example from a `ConnectionError` or `HTTPError` raised in `send_telegram_message`) can contain the request URL with the bot token. | DIGEST | `digest-sender.md:154`; R-DIGEST-10, T-DIGEST-08 | The token never appears in these texts at the pinned `requests` version, so the redaction rule is unnecessary (harmless) or the token appears elsewhere. | `requests` and `urllib3` source at the pinned versions |
| C35 | P1 | A `python:3.12` slim-based image contains the IANA time zone database (or `tzdata` is installable) so `zoneinfo.ZoneInfo("Europe/Berlin")` works. | DIGEST, OPS | `digest-sender.md:155`; R-OPS-10, `display_timezone` | `ZoneInfoNotFoundError` in the image without an extra package. | Python docs (`zoneinfo`, `tzdata`); Docker official Python image docs |
| C36 | P1 | A Telegram bot can send to a private chat only after the owner has started that chat with it, and the numeric chat id is obtainable from the Bot API after the first message. | DIGEST, E11, E16 | `operations.md` section 5 step 3; critical path O1, O3 | The bot cannot message first or the id is not retrievable the way the setup states. | Telegram Bot API docs (`getUpdates`, bot FAQ) |
| C37 | P1 | A `send_telegram_message` return without exception means Telegram accepted the message: HTTP 2xx and `ok: true`; no accepted message is later dropped without error. | DIGEST, E11 | R-DIGEST-05, F-DIGEST-04 | A 2xx `ok: true` reply can still mean "not delivered", so `mark_sent` after it loses an alert. | Telegram Bot API docs (response format, delivery semantics) |
| C38 | P1 | A `BEFORE UPDATE` trigger on `events` fires for the database owner role `priv_ipos_alerts_app`, and that role may create tables, partial indexes and triggers in its own database. | EVENTS | `event-store.md:144`; R-EVENTS-08, R-EVENTS-14, T-EVENTS-05 | The owner role bypasses or cannot create the trigger, so the immutability rule is not enforced. | PostgreSQL 16 docs (CREATE TRIGGER, privileges, ownership) |
| C39 | P1 | The role and database creation statements in `operations.md` section 5 step 2 (`CREATE ROLE ... CONNECTION LIMIT`, `CREATE DATABASE ... OWNER`, `REVOKE CONNECT ... FROM PUBLIC`, `GRANT CONNECT`) are valid on PostgreSQL 16.15 and leave the app role able to connect and create tables. | OPS, E02 | `operations.md` section 5 (owner setup); R-OPS-11(a) | A statement fails or the role cannot create tables in `public`. | PostgreSQL 16 docs (CREATE ROLE, CREATE DATABASE, GRANT, REVOKE) |
| C40 | P1 | APScheduler (or the chosen library) at the pinned version runs a minute-05 hourly cron job and a daily 18:00 `Europe/Berlin` job with correct DST handling, with one worker and no overlap (`max_instances=1`) inside a container. | OPS, E12 | `operations.md:212`; R-OPS-01, R-OPS-03, R-OPS-10 | A job overlaps itself, drifts across DST, or a missed run is replayed in a burst after a pause. | APScheduler docs (cron trigger, `timezone`, `max_instances`, `misfire_grace_time`, `coalesce`) |
| C41 | P1 | The Compose project `ipos-alerts` (two services, external network `shared-db-net`, named volume, env file) moves unchanged from WSL2 to a Kubuntu Docker engine once the network and the shared Postgres exist. | OPS (end to end) | ASSUMPTIONS A4; `operations.md` section 9; INV-06 | A feature used (volume path, `${VAR:?}` syntax, `127.0.0.1` publish, line endings, host networking) behaves differently on Linux-native Docker. | Docker docs (Compose file reference, networks, volumes, differences between Docker Desktop/WSL2 and native Linux engine) |
| C42 | P1 | Compose supports the constructs the spec uses: top-level `name:`, `external: true` network, `env_file`, `${VAR:?required}`, `restart: unless-stopped`, a healthcheck, and a named volume mounted `:ro` in one service. | OPS | R-OPS-13, T-OPS-07, R-LINES-26; `operations.md` section 8 | A construct is unsupported at the installed Compose version or behaves differently. | Docker Compose file reference and release notes |
| C43 | P1 | A file-level archive of the live `tickview-data` volume (throwaway container tar) while TickView writes yields a restorable SQLite database (or the WAL and shm files must be captured together). | OPS | `operations.md:218`; R-OPS-14, F-OPS-08, T-OPS-09 | The restored database is corrupt or loses recent drawings, so the backup is false assurance. | SQLite docs (backup, WAL checkpoint, "How to corrupt"); Docker docs (volume backup) |
| C44 | P1 | TA-Lib `RSI`, `ATR` and `STOCH(14,3,3)` use the standard Wilder smoothing and slow-stochastic definitions the playbook text assumes, so `RSI14 > 70` and `K > 80` mean what the playbook means. | RULES | R-RULES-03; rule catalogue (`RULE-RSI-WEEKLY`, `RULE-STOCH-ZONE`) | TA-Lib's definition differs from the playbook's indicator definition for the same threshold. | TA-Lib function documentation and C source; playbook text (`TECH_OSCILLATORS.md`) |
| C45 | P2 | `XNYS` has a session on every weekday from 2026-12-07 to 2026-12-14. | LINEEVAL | `line-evaluator.md:162`; T-LINEEVAL-01 | A closure falls in that range, so the worked example (5 sessions apart) is wrong. | exchange_calendars docs and calendar data for `XNYS` |
| C46 | P2 | `GET /` on the TickView container returns HTTP 200 and is a suitable healthcheck path. | tickview | `line-source.md:156`; R-LINES-26 | `/` redirects or errors (NiceGUI `@ui.page("/")` only), so the healthcheck fails a healthy container. | TickView repo at 8056c2f (`main.py`, page routes); NiceGUI docs |
| C47 | P2 | `yfinance` 1.7.0 (probe version) and 1.8.0 (report version) both exist, and the batched `download` API used by PRICE is the same in both. | PRICE | `price-feed.md:139` (version pin); ASSUMPTIONS F1 | 1.8.0 does not exist or changes the frame layout or error behavior. | PyPI release history; yfinance repo changelog |
| C48 | P2 | Yahoo Finance terms permit automated personal-use downloads of this volume (40 to 50 symbols, hourly) through `yfinance` for a private, non-redistributed digest. | PRICE, E01 | `price-feed.md`; INV-06; ASSUMPTIONS D8 | The terms prohibit automated retrieval for any use, or `yfinance` documents personal-use only with a stricter scope. | Yahoo Terms of Service; yfinance legal disclaimer |
| C49 | P2 | An index symbol such as `^GDAXI` returns volume 0 (not NaN) in `1d` and `1h` frames, so the NaN-row check in F-PRICE-03 does not reject index bars. | PRICE | `price-feed.md` section 3 (`volume`); F-PRICE-03 | Volume is NaN for indexes, so valid index rows are dropped as partial. | yfinance repo source and issue tracker; F1 probe output (`probe.py`, to be re-run and stored) |
| C50 | P2 | The DDL in `event-store.md` section 3 is valid on PostgreSQL 16: `CHECK (event_id ~ '^[0-9a-f]{64}$')`, `CHECK (text !~ E'[\\r\\n]')`, the XOR-style `CHECK ((family = 'SYSTEM') = (symbol IS NULL))`, a partial index, and `jsonb` default `'{}'`. | EVENTS | `event-store.md` section 3; R-EVENTS-14 | A constraint is rejected at table creation or the regex escape does not match line breaks. | PostgreSQL 16 docs (regular expressions, CHECK constraints, partial indexes) |
| C51 | P2 | A named volume `tickview-data` in a project named `ipos-alerts` is created as `ipos-alerts_tickview-data`, which the backup command uses. | OPS | `operations.md` section 8 (Backups) | The volume name differs (another prefix or `COMPOSE_PROJECT_NAME` rule). | Docker Compose docs (project name and resource naming) |
| C52 | P2 | `systemd=true` in WSL2 gives a working host timer for the backup job in the Ubuntu distro. | OPS | `operations.md` section 9 (Backup job) | Timers do not run when no terminal is open, or `systemd=true` is unsupported on the installed WSL version. | Microsoft WSL docs (systemd support); systemd docs (timers) |
| C53 | P2 | The Postgres driver chosen for the image (`psycopg` 3 or `psycopg2-binary`) has a wheel for Python 3.12 on the base image, supports one transaction across state and event writes, and supports session advisory locks. | OPS, EVENTS | `price-feed.md:141` (driver OPEN); R-EVENTS-05, R-LINEEVAL-07, R-OPS-04 | No 3.12 wheel, or the driver's autocommit or pool mode defeats the single-transaction or lock rule. | psycopg docs and PyPI metadata |
| C54 | P1 | An HTTP GET to `http://tickview:8095/` from the `ipos-watch` container over the compose project network returns HTTP 200 while the NiceGUI app runs and fails (connection refused or timeout) when it is down, and the request starts no chart subscription and no Yahoo polling in TickView. | tickview, E21 | `line-source.md` F-LINES-04, section 5 step 1; R-LINES-26 | The probe cannot tell a running UI from a hung one, a GET of `/` starts Yahoo polling (load on the shared IP quota, C21), or the service name `tickview` does not resolve from `ipos-watch`. | NiceGUI docs (page request handling, client connect); TickView repo at 8056c2f (`main.py`, page routes); Docker docs (Compose networks, service-name DNS) |

## Owner decisions pending

These items need the owner, not a source. They are excluded from the claims above.

- **Rule timebase and lines:** MA50/MA200 on daily or weekly bars (`rule-evaluator.md:153`); stochastic zone on %K or %D (`:154`); completed weeks only for weekly rules (`:155`); MA200 "2 weekly closes" confirmation (`:156`).
- **Missing playbook thresholds (rules not built):** stochastic crossover distance (`:157`), MA contraction slope and range (`:158`), volume breakout baseline and ratio (`:159`), impulse versus correction volume ratio (`:160`), swing-low and swing-high pivot rule (`:161`). Position-based rules (trailing stops, CRV) and the liquidity gate stay excluded (`:162`, `:163`).
- **Line extension semantics per kind:** `trend` and `ray` beyond the right anchor (`line-source.md:159`); alert on an anchor beyond the last bar (`line-source.md:161`, `line-evaluator.md:166`); warning on active TickView alerts (`line-source.md:160`).
- **Line states:** percent versus ATR unit basis (`line-evaluator.md:163`); bounce event after `TOUCHED` (`:164`); retest from the far side (`:165`); silent reseed after an edit (`:167`).
- **Staleness and corporate actions:** `max_age_1h`, `max_age_1d`, `data_delay_allowance`, `restate_tolerance`, `retry_policy` values (`price-feed.md` section 8, `operations.md:221`); behavior after a split (`price-feed.md:140`; `rule-evaluator.md:164`).
- **Delivery:** `parse_mode` code change versus sanitizing (`digest-sender.md:158`); flood guard (`:159`); quarantine of a rejected part (`:160`); `SYSTEM` first order confirmation (`:156`).
- **Operations:** backup frequency, retention and failure signal (`operations.md:222`); compose and Dockerfile repo location (`:223`); healthcheck, run limit, resource limits, `CONNECTION LIMIT` (`:225`); `SYSTEM` dedupe after a `FRESH` on the same day (`:226`); "sovereign and local" wording versus the server (`:227`); migration tool and `digest_id` foreign key (`event-store.md:145`, `:147`).

## Failure guard

[P0] A claim without a named primary source and a stated observation MUST stay unconfirmed. Treat "could not find" as unconfirmed, never as confirmed.


=============== FILE: 05_blueprint/specs/chart-alerts/index.md ===============

---
okf_version: "0.2"
title: "IPOS chart-line and symbol-rule alerts: spec bundle"
description: "Module specs, interaction map and runtime flows for the hourly alert pipeline: price download, drawn lines, line and rule evaluation, event store, Telegram digest, operations."
tags: [ipos, spec, chart-alerts, index]
---

# Chart-line and symbol-rule alerts

**Bottom line:** Each hour in market hours, IPOS downloads prices for the watch universe and checks the owner's drawn lines and the per-symbol playbook rules. It writes each state change once to the event store and sends one grouped Telegram message. IPOS never places an order (`AGENTS.md`, No Automated Trading).

## Bundle-wide invariants

- **INV-01** [P0] IPOS MUST NOT place, route or stage any order. Every output is information for the owner.
- **INV-02** [P0] Every module MUST make a failure visible to the owner (a `SYSTEM` event or the missing heartbeat). A silent empty result is a defect.
- **INV-03** [P0] Each data object has one owner module. Its fields are defined only in that module's output contract. Other specs link to it.
- **INV-04** [P0] Charts are normal (linear) price charts. A line is a horizontal level or a straight line through two (trading day, price) points.
- **INV-05** [P1] All timestamps are stored in UTC. Market sessions come from the exchange calendar, not from fixed clock times.
- **INV-06** [P1] The pipeline runs as containers in the shared Docker environment (WSL2 now, Kubuntu later). It uses the shared Postgres and adds no database container.

## Members

| File | Module ID | Job |
|---|---|---|
| [INTERACTIONS.md](INTERACTIONS.md) | - | Data objects, owners, edges E01-E21 |
| [FLOWS.md](FLOWS.md) | - | Runtime scenarios S1-S4 |
| [price-feed.md](price-feed.md) | PRICE | Download and store bars for the watch universe |
| [line-source.md](line-source.md) | LINES | Run TickView as the drawing tool; read drawn lines |
| [line-evaluator.md](line-evaluator.md) | LINEEVAL | Line value per trading day; approach, touch, cross states |
| [rule-evaluator.md](rule-evaluator.md) | RULES | Per-symbol playbook conditions on daily bars |
| [event-store.md](event-store.md) | EVENTS | One shared event record; dedupe; delivery status |
| [digest-sender.md](digest-sender.md) | DIGEST | Hourly grouped Telegram message |
| [operations.md](operations.md) | OPS | Schedule, market calendar, stale detection, heartbeat, deployment |
| [LEDGER.md](LEDGER.md) | - | Measured state per module (the specs hold no state) |

## Decisions and plan

- Owner decisions, facts and open assumptions: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md).
- Build order: [CRITICAL_PATH_CHART_ALERTS.md](../../research/2026-12-07-chart-level-alerting/CRITICAL_PATH_CHART_ALERTS.md).
- Research behind the specs: [findings/](../../research/2026-12-07-chart-level-alerting/findings/) (A1, A2, B1, B2, C1, C2, C3).

## Failure guard

[P0] A spec in this bundle MUST NOT restate a field list owned by another module. Copies drift and make two truths; link the owner instead.


=============== FILE: 05_blueprint/specs/chart-alerts/INTERACTIONS.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-INTERACTIONS-001
title: "Chart alerts: data objects and interaction map"
description: "Owners of every data object and every edge between modules, stores and external services, with payload, transport, frequency and failure mode."
tags: [ipos, spec, chart-alerts, interactions]
status: draft
version: "0.1.0"
as_of: 2026-12-09
---

# Data objects and interaction map

**Bottom line:** Eight modules and stores exchange eight data objects over 21 edges. Each object has exactly one owner, and every edge names how it fails.

## 1. Data objects and owners [P0]

| Object | Owner (defines fields) | Stored in | Consumers |
|---|---|---|---|
| `UniverseEntry` | PRICE | `configs/alert_universe.yaml` (Git) | PRICE, LINES, RULES |
| `Bar` | PRICE | Postgres `priv_ipos_alerts`, table `bars` | LINEEVAL, RULES, OPS |
| `Line` | LINES | Read from TickView SQLite `drawings`; snapshot in Postgres `lines` | LINEEVAL |
| `LineState` | LINEEVAL | Postgres `line_state` | LINEEVAL |
| `RuleState` | RULES | Postgres `rule_state` | RULES |
| `Event` | EVENTS | Postgres `events` | DIGEST, OPS |
| `Digest` | DIGEST | Postgres `digests` | OPS |
| `RunRecord` | OPS | Postgres `runs` | OPS, DIGEST |

## 2. Map [P0]

```mermaid
flowchart LR
  OWN([Owner]) -->|E13 draw lines| TV[TickView UI]
  TV -->|E14 drawings| TVDB[(TickView SQLite)]
  CFG[(alert_universe.yaml)] -->|E15 universe| PRICE[PRICE]
  YF{{Yahoo Finance}} -->|E01 OHLCV| PRICE
  PRICE -->|E02 Bar| PG[(Postgres priv_ipos_alerts)]
  TVDB -->|E03 drawings read-only| LINES[LINES]
  LINES -->|E04 Line| LINEEVAL[LINEEVAL]
  PG -->|E05 Bar| LINEEVAL
  PG -->|E06 Bar daily| RULES[RULES]
  LINEEVAL -->|E07 Event CHART_LINE| EVENTS[EVENTS]
  RULES -->|E08 Event SYMBOL_RULE| EVENTS
  OPS[OPS] -->|E09 Event SYSTEM| EVENTS
  EVENTS -->|E10 unsent Event| DIGEST[DIGEST]
  DIGEST -->|E11 sendMessage| TG{{Telegram Bot API}}
  TG -->|E16 message| OWN
  OPS -->|E12 run trigger| PRICE
  OPS -->|E12 run trigger| LINES
  OPS -->|E12 run trigger| LINEEVAL
  OPS -->|E12 run trigger| RULES
  OPS -->|E12 run trigger| DIGEST
  PRICE -->|E17 step result| OPS
  LINES -->|E17 step result| OPS
  LINEEVAL -->|E17 step result| OPS
  RULES -->|E17 step result| OPS
  DIGEST -->|E17 step result| OPS
  DIGEST -->|E18 mark_sent digest_id| EVENTS
  EVENTS -->|E19 oldest unsent age| OPS
  PG -->|E20 bar and line freshness| OPS
  LINES -->|E21 HTTP probe| TV
```

## 3. Edges [P0]

| Edge | From | To | Payload | Transport | Frequency | Failure mode |
|---|---|---|---|---|---|---|
| E01 | Yahoo Finance | PRICE | OHLCV per symbol, intervals `1d` and `1h` | HTTPS via `yfinance` batched download | Hourly in session | 429, empty or partial frame: F-PRICE-01..03 |
| E02 | PRICE | Postgres | `Bar` rows | SQL upsert | Hourly | DB down: F-PRICE-04, run fails loud |
| E03 | TickView SQLite | LINES | `drawings` rows | Read-only file mount, SQLite read | Hourly | File locked, schema changed: F-LINES-01..02 |
| E04 | LINES | LINEEVAL | `Line` list | In-process call | Hourly | A line active last run is absent now (one line or all lines of a symbol): F-LINES-03 |
| E05 | Postgres | LINEEVAL | `Bar` 1h since last run plus `Bar` 1d, 300+ sessions (ATR14) | SQL read | Hourly | Bars older than max age: F-LINEEVAL-01 |
| E06 | Postgres | RULES | `Bar` daily, 300+ sessions | SQL read | Once per session close per exchange | Warm-up too short: F-RULES-01 |
| E07 | LINEEVAL | EVENTS | `Event` family `CHART_LINE` | SQL insert with dedupe key | Per run | Duplicate key: ignored and counted |
| E08 | RULES | EVENTS | `Event` family `SYMBOL_RULE` | SQL insert with dedupe key | Per session close | Duplicate key: ignored and counted |
| E09 | OPS | EVENTS | `Event` family `SYSTEM` | SQL insert | On fault | Insert fails: logged to container stdout; heartbeat absent |
| E10 | EVENTS | DIGEST | `Event` rows with `digest_id IS NULL` | SQL read | Hourly | None pending: no message sent |
| E11 | DIGEST | Telegram Bot API | `sendMessage` text | HTTPS POST | Hourly, max 1 message (split if over 3,900 characters) | Non-2xx or timeout: F-DIGEST-01, events stay unsent |
| E12 | OPS | PRICE, LINES, LINEEVAL, RULES, DIGEST | Run trigger with run id | In-process scheduler | Hourly; daily heartbeat | Missed run: F-OPS-02 |
| E13 | Owner | TickView UI | Drawn lines | Browser, `127.0.0.1:8095` | Weekly | UI down: F-LINES-04 |
| E14 | TickView UI | TickView SQLite | `drawings` rows | TickView internal | On save | Outside IPOS control |
| E15 | Git config | PRICE | `UniverseEntry` list | File read | Each run | Invalid YAML: F-PRICE-05, run fails loud |
| E16 | Telegram | Owner | Digest message | Telegram app | Hourly when events exist | Outside IPOS control |
| E17 | PRICE, LINES, LINEEVAL, RULES, DIGEST | OPS | Step result: step name, status (`OK`, `DEGRADED`, `FAILED`), counts, failure IDs | In-process return value | Per run step | Missing result or exception: OPS records the step `FAILED` (F-OPS-09) |
| E18 | DIGEST | EVENTS | `mark_sent`: SQL update of `digest_id` | SQL update | Per send, after 2xx | Update fails after 2xx: F-DIGEST-04, events stay unsent |
| E19 | EVENTS | OPS | Oldest unsent event age | SQL read | Hourly | Age over `unsent_alarm_age`: F-EVENTS-04; Postgres unreachable: F-EVENTS-01 |
| E20 | Postgres | OPS | Newest bar and line freshness | SQL read | Hourly | Postgres unreachable: F-OPS-06; bars older than max age: F-OPS-01 |
| E21 | LINES | `tickview` | HTTP probe of the UI port (host address `127.0.0.1:8095`; `tickview:8095` from inside `ipos-watch`) | HTTP GET | Hourly | No answer: F-LINES-04 |

## Failure guard

[P0] Every edge MUST have a named failure mode that ends in an owner-visible signal. An edge whose failure produces nothing is a defect in this map.


=============== FILE: 05_blueprint/specs/chart-alerts/FLOWS.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-FLOWS-001
title: "Chart alerts: runtime flows"
description: "Four runtime scenarios of the hourly alert pipeline: normal run, stale or missing prices, Telegram failure, missed run or heartbeat."
tags: [ipos, spec, chart-alerts, flows]
status: draft
version: "0.1.0"
as_of: 2026-12-09
---

# Runtime flows

**Bottom line:** Four scenarios cover every path. Each branch ends in exactly one terminal state: `SENT`, `SUPPRESSED`, `DEGRADED`, `SKIPPED` or `HEARTBEAT-MISS`.

## Conventions [P0]

- **FL-01** [P0] Participants are module names from [index.md](index.md). Each message carries its edge ID from [INTERACTIONS.md](INTERACTIONS.md).
- **FL-02** [P0] A solid arrow `->>` is normal data. A dotted arrow `-->>` is a failure, stale or suppressed return.
- **FL-03** [P0] Each `alt` header names a failure-mode ID owned by a module spec, except a normal-path branch that carries the comment `%% normal path, no failure ID`.
- **FL-04** [P0] Stale means older than the producer's declared max age. The consumer MUST mark it stale and MUST NOT drop it silently.

| Terminal state | Meaning | Owner sees |
|---|---|---|
| `SENT` | Digest delivered (2xx) | Telegram message |
| `SUPPRESSED` | Nothing new after dedupe | Nothing (correct) |
| `DEGRADED` | Digest sent with a stale or partial marker | Telegram message with a SYSTEM line |
| `SKIPPED` | Run did not evaluate; logged | SYSTEM line in the next digest |
| `HEARTBEAT-MISS` | No heartbeat at 18:00 Europe/Berlin | Missing daily message |

## S1 Hourly run, normal [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant PRICE
  participant LINES
  participant LINEEVAL
  participant RULES
  participant EVENTS
  participant DIGEST
  OPS->>PRICE: E12 run (session open per calendar)
  PRICE->>PRICE: E15 read universe
  PRICE->>PRICE: E01+E02 bars stored (1d, 1h)
  PRICE->>OPS: E17 step result
  OPS->>OPS: stale check (E20 bar freshness), stale set to LINEEVAL and RULES
  OPS->>LINES: E12 run
  LINES->>OPS: E17 step result
  OPS->>LINEEVAL: E12 run
  LINES->>LINEEVAL: E03+E04 lines
  LINEEVAL->>EVENTS: E05 bars in, E07 CHART_LINE events (state changes only)
  LINEEVAL->>OPS: E17 step result
  opt exchange session closed since last RULES run
    OPS->>RULES: E12 run
    RULES->>EVENTS: E06 daily bars in, E08 SYMBOL_RULE events
    RULES->>OPS: E17 step result
  end
  OPS->>DIGEST: E12 run
  DIGEST->>EVENTS: E10 read unsent events
  alt no unsent events
    %% normal path, no failure ID
    DIGEST-->>OPS: E17 step result, SUPPRESSED
  else events pending
    DIGEST->>DIGEST: E11 sendMessage
    DIGEST->>EVENTS: E18 mark_sent on 2xx
    DIGEST->>OPS: E17 step result, SENT
  end
```

## S2 Prices stale or missing [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant PRICE
  participant LINEEVAL
  participant EVENTS
  participant DIGEST
  OPS->>PRICE: E12 run
  alt F-PRICE-01 rate limited / F-PRICE-02 empty frame
    PRICE-->>OPS: E17 failure IDs, no new bars
    OPS-->>EVENTS: E09 SYSTEM event
    OPS-->>LINEEVAL: affected symbols flagged stale, before evaluation
    LINEEVAL-->>EVENTS: no market events for stale symbols
    DIGEST->>DIGEST: E11 send with SYSTEM line
    DIGEST-->>OPS: DEGRADED
  else F-PRICE-03 partial frame
    PRICE->>PRICE: E02 bars stored for returned symbols
    PRICE-->>OPS: E17 missing symbols
    OPS-->>EVENTS: E09 SYSTEM event listing missing symbols
    DIGEST-->>OPS: DEGRADED
  end
```

## S3 Telegram send fails [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant DIGEST
  participant EVENTS
  OPS->>DIGEST: E12 run
  DIGEST->>EVENTS: E10 read unsent events
  alt F-DIGEST-01 non-2xx or timeout
    DIGEST-->>EVENTS: digest_id stays NULL
    DIGEST-->>OPS: SKIPPED (events carried to next hour)
  else 2xx
    DIGEST->>EVENTS: E18 mark_sent
    DIGEST->>OPS: SENT
  end
```

## S4 Missed run or heartbeat [P0]

```mermaid
sequenceDiagram
  autonumber
  participant OPS
  participant EVENTS
  participant DIGEST
  OPS->>OPS: start-up, read last RunRecord
  alt F-OPS-02 gap larger than one scheduled run
    OPS-->>EVENTS: E09 SYSTEM event "runs missed since <time>"
  end
  OPS->>OPS: 18:00 Europe/Berlin heartbeat job
  alt F-OPS-04 service down at 18:00
    OPS-->>OPS: HEARTBEAT-MISS (owner notices the missing daily message)
  else running
    OPS->>EVENTS: E09 SYSTEM heartbeat event
    OPS->>DIGEST: E12 run, heartbeat sent even with no other events
  end
```

## Failure guard

[P0] A run MUST end in exactly one terminal state recorded in its `RunRecord`. A run with no terminal state is treated as a crash and reported at the next start-up (S4).


=============== FILE: 05_blueprint/specs/chart-alerts/price-feed.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-PRICE-001
title: "PRICE: price download and bar store"
description: "Reads the watch universe and Yahoo Finance OHLCV through yfinance, writes daily and hourly bars to Postgres table bars."
tags: [ipos, spec, chart-alerts, price]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-OPS-001]
---

# PRICE: price download and bar store

**Bottom line:** PRICE reads `configs/alert_universe.yaml` and downloads `1d` and `1h` bars for the whole universe in one batched yfinance call per interval. It upserts `Bar` rows into `bars` and never fabricates a missing bar. It places no order and stores no holdings data.

## 1. Requirements [P0]

- **R-PRICE-01** [P0] When OPS triggers a run (E12), PRICE MUST load and validate `configs/alert_universe.yaml` before any download (E15).
- **R-PRICE-02** [P0] If an entry fails validation or the file is not valid YAML, then PRICE MUST abort the run with F-PRICE-05 and MUST NOT download a partial universe.
- **R-PRICE-03** [P0] PRICE MUST download each interval with one batched `yfinance` call covering all universe symbols, and MUST NOT pass a custom `requests.Session` ([DB7], [RPT L8]).
- **R-PRICE-04** [P0] PRICE MUST request `auto_adjust=False`, so stored prices use the same basis as the TickView charts where the owner draws lines ([C2 §5]: TickView uses `auto_adjust=False`).
- **R-PRICE-05** [P0] PRICE MUST keep at least 300 daily sessions per symbol (MA200 and weekly RSI warm-up, [DB7]) and MUST backfill a symbol that has fewer.
- **R-PRICE-06** [P0] PRICE MUST fetch `1h` bars for the span since the last stored `1h` bar of each symbol, so a missed run does not lose intraday high/low.
- **R-PRICE-07** [P0] PRICE MUST upsert on key `(symbol, interval, ts_utc)` and MUST NOT create a second row for the same key.
- **R-PRICE-08** [P0] If a downloaded frame lacks a symbol or a bar, then PRICE MUST keep that symbol's stored bars, MUST NOT forward-fill, interpolate or invent a bar, and MUST report the symbol to OPS (F-PRICE-03).
- **R-PRICE-09** [P0] PRICE MUST write `complete = false` for a bar that the exchange calendar shows as still forming, and MUST overwrite it on the next run.
- **R-PRICE-10** [P0] PRICE MUST store `ts_utc` in UTC. For `1d` bars it MUST be 00:00 UTC of the session date, the TickView convention ([C2 §5]).
- **R-PRICE-11** [P1] When a re-downloaded overlap differs from stored bars beyond `restate_tolerance`, PRICE MUST overwrite with the new values and report the symbol as restated (F-PRICE-06).
- **R-PRICE-12** [P1] PRICE MUST return, in process to OPS, the lists of symbols updated, failed, restated and short of history, plus the row count. PRICE MUST NOT write `runs`; OPS owns `RunRecord`.
- **R-PRICE-13** [P1] PRICE MUST NOT write `in_holdings`, position, cash or order data into `bars`.
- **R-PRICE-14** [P2] PRICE MUST skip the intraday fetch for an exchange that is closed and past its post-close window, using the exchange calendar.

## 2. Input contract [P0]

`UniverseEntry` is owned here. One entry per watched instrument; 40-50 entries ([DB8]).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `symbol` | str | Yahoo ticker | `alert_universe.yaml` | `SAP.DE` |
| `calendar` | str | exchange_calendars code: `XNYS`, `XNAS`, `XETR` | `alert_universe.yaml` | `XETR` |
| `name` | str | display name | `alert_universe.yaml` | `SAP` |
| `in_holdings` | bool | flag only, no amounts | `alert_universe.yaml` | `true` |

External input per symbol and interval: Open, High, Low, Close, Volume from `yfinance` (E01). Frame layout for a multi-ticker call: VERIFY (section 10).

## 3. Output contract [P0]

`Bar` is owned here. Table `bars`, Postgres `priv_ipos_alerts` ([DB6]). Key: `(symbol, interval, ts_utc)`. Idempotent: yes (upsert). Prices are linear (INV-04).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `symbol` | text | Yahoo ticker | `UniverseEntry.symbol` | `SAP.DE` |
| `interval` | text | `1d` or `1h` | request interval | `1h` |
| `ts_utc` | timestamptz | UTC bar start | yfinance index to UTC; `1d`: 00:00 UTC of session date | `2026-12-09 08:00+00` |
| `session_date` | date | exchange-local session date | exchange calendar | `2026-12-09` |
| `open`, `high`, `low`, `close` | numeric | listing currency, unadjusted | yfinance, `auto_adjust=False` | sample missing |
| `volume` | bigint | shares (index: may be 0) | yfinance | sample missing |
| `complete` | boolean | bar closed per calendar | R-PRICE-09 | `true` |
| `fetched_at` | timestamptz | UTC | download time | sample missing |
| `source` | text | fixed `yfinance` | constant | `yfinance` |

Max age (consumed by OPS and LINEEVAL):

| Interval | Staleness rule | Max age constant |
|---|---|---|
| `1h` | `lag = end(expected newest bar) - end(newest stored complete bar)`, clamped at 0; stale when `lag > max_age_1h` | `max_age_1h`: to verify |
| `1d` | same rule on daily bars after the session close | `max_age_1d`: to verify |

`expected newest bar` is the last bar the calendar shows complete at `now_utc - data_delay_allowance`. Constraint: `max_age_1h` MUST be below 90 minutes ([RPT §8.2] test 7 treats a 90-minute lag in open `XETR` hours as stale).

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-PRICE-01 | HTTP 429, timeout or exception from yfinance | exception, or all-empty frame (raise vs empty on 429: VERIFY) | retry per `retry_policy`; keep stored bars; report all symbols failed | SYSTEM event from OPS once bars exceed max age; missing heartbeat |
| F-PRICE-02 | Empty frame for a symbol | zero rows for the symbol in the session window | keep stored bars; report symbol failed | SYSTEM event (stale) |
| F-PRICE-03 | Partial frame: missing symbol, NaN OHLC row, or non-monotonic `ts_utc` | per-symbol row and NaN checks | write valid rows only; report symbol partial | SYSTEM event if stale |
| F-PRICE-04 | Postgres unreachable | driver error on upsert | abort run; no partial commit per symbol | run fails loud; heartbeat absent |
| F-PRICE-05 | Universe YAML invalid | parse or field validation error | abort run before download | run fails loud; SYSTEM event if DB reachable |
| F-PRICE-06 | History restated (split or adjustment) | overlap differs beyond `restate_tolerance` | overwrite; report symbol restated; LINEEVAL emits no CHART_LINE event for it this run | SYSTEM event; owner must redraw lines (section 10) |
| F-PRICE-07 | Fewer than 300 daily sessions after backfill | row count per symbol | flag symbol short; RULES skips it | SYSTEM event |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `load_universe` | YAML | `UniverseEntry` list | F-PRICE-05 |
| 2 | `plan_window` | entries, stored `bars`, calendar | per-symbol `start` for `1d` and `1h` | none |
| 3 | `download_batch` | symbols, interval, `start`, `auto_adjust=False` | frame | F-PRICE-01, F-PRICE-02 |
| 4 | `split_and_clean` | frame | per-symbol rows without NaN | F-PRICE-03 |
| 5 | `check_restatement` | new rows, stored overlap | restated symbol list | F-PRICE-06 |
| 6 | `flag_complete` | rows, calendar, `now_utc` | `complete`, `session_date` | none |
| 7 | `upsert_bars` | rows | `bars` | F-PRICE-04 |
| 8 | `report_to_ops` | lists, counts | in-process result | F-PRICE-07 |

## 6. Interfaces [P1]

Edges owned: E01, E02, E15. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Run trigger E12 comes from OPS ([operations.md](operations.md)). `Bar` consumers: LINEEVAL (E05), RULES (E06), OPS.

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real price sample is stored in the repo; every fixture is `sample missing` until a probe saves one.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-PRICE-01 | R-PRICE-03, R-PRICE-07 | sample missing (batched `1d` frame, NVDA, SPY, SAP.DE, SIE.DE, ^GDAXI) | run twice on the same frame | row count equals distinct `(symbol, interval, ts_utc)`; second run adds 0 rows | frame with a duplicated timestamp still yields one row per key |
| T-PRICE-02 | R-PRICE-08 | sample missing (frame without SAP.DE) | run | SAP.DE rows unchanged; SAP.DE in the failed list; no filled bar | frame with all symbols present reports an empty failed list |
| T-PRICE-03 | R-PRICE-09 | sample missing (`1h` frame mid-session) | run, then rerun after close | forming bar stored `complete=false`, then overwritten `complete=true` | bar after session end is never `false` |
| T-PRICE-04 | R-PRICE-10 | sample missing (`SAP.DE` and `NVDA` `1d` frames) | run | each daily `ts_utc` is 00:00 UTC of its `session_date` | an intraday timestamp is not rewritten to midnight |
| T-PRICE-05 | R-PRICE-11 | sample missing (stored bars, then frame scaled by a split factor) | run | symbol in the restated list; stored rows replaced | identical overlap yields an empty restated list |
| T-PRICE-06 | R-PRICE-02 | `alert_universe.yaml` with `calendar: XXXX` | run | run aborts; zero downloads | valid file downloads |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `max_age_1h`, `max_age_1d` | to verify | duration | PRICE |
| `data_delay_allowance` | to verify (F1 observed XETR 20 min behind, [ASM F1]) | duration | PRICE |
| `restate_tolerance` | to verify | relative price difference | PRICE |
| `retry_policy` | to verify | attempts and wait | PRICE |
| `min_daily_sessions` | 300 | sessions | [DB7] |
| `redownload_sessions` (overlap window) | to verify | sessions | PRICE |
| Universe size | 40-50 | entries | [DB8] |

## 9. Platform notes [P2]

Runs inside `ipos-watch` (Python 3.12 container, [DB5]). Postgres at `postgres:5432` on `shared-db-net`, password from an env file outside Git ([C3 §2]). The Windows venv holds yfinance 1.7.0 and no Postgres driver ([C3 §6]); the container image installs one. The older `ipos/etl/yahoo.py` calls the raw Yahoo chart endpoint with `requests`; PRICE does not reuse it, because DB7 fixes `yfinance`.

## 10. Open items [P3]

- VERIFY: `yfinance` with `auto_adjust=False` returns split-adjusted and not dividend-adjusted `Close` ([RPT L8] states "daily bars split-adjusted", not checked).
- VERIFY: on HTTP 429 `yfinance.download` raises or returns an empty frame ([C2 §5] marks this unverified).
- VERIFY: frame column layout and per-symbol failure reporting of a multi-ticker `yfinance.download` at the pinned `yfinance` version.
- VERIFY: maximum lookback of `interval="1h"`; needed after an outage longer than the limit.
- VERIFY: Yahoo tolerates hourly polling of 40-50 symbols plus TickView chart polling from the same IP ([ASM A3]; [C2 integration table]).
- VERIFY: `1h` bar timestamps and the last partial bar of a session on `XETR`, `XNYS`, `XNAS`.
- OPEN: `yfinance` version to pin (probe used 1.7.0, [ASM F1]; [RPT L8] names 1.8.0). Owner: owner.
- OPEN: after a split the stored lines keep old prices; persistent suppression until redraw is not specified. Owner: owner.
- OPEN: Postgres driver choice. Owner: OPS.

## Traceability

[DB7], [DB8], [DB6], [DB5]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). [RPT]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md` under `research/2026-12-07-chart-level-alerting/`.

## Failure guard

[P0] PRICE MUST NOT let a missing, empty or stale download look like "no new price". A symbol without fresh bars MUST reach OPS as failed, so the stale rule produces a visible SYSTEM event.


=============== FILE: 05_blueprint/specs/chart-alerts/line-source.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-LINES-001
title: "LINES: TickView drawing tool and line reader"
description: "Runs TickView as the owner's drawing tool, reads its SQLite drawings read-only, and writes Line records to Postgres table lines."
tags: [ipos, spec, chart-alerts, lines, tickview]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-LINEEVAL-001]
---

# LINES: TickView drawing tool and line reader

**Bottom line:** The owner draws lines in the `tickview` service. LINES reads the `drawings` table read-only each run, validates the schema against the pinned TickView commit, and hands `Line` records to LINEEVAL. LINES never writes to TickView and never uses TickView alerts.

## 1. Requirements [P0]

- **R-LINES-01** [P0] When OPS triggers a run (E12), LINES MUST read all line drawings from the TickView SQLite file (E03) and write the `Line` snapshot to `lines`.
- **R-LINES-02** [P0] LINES MUST open the file read-only with a `file:` URI and `mode=ro`, MUST NOT write to it, and MUST NOT use `immutable=1` because TickView keeps writing.
- **R-LINES-03** [P0] At start-up and at the start of every run, LINES MUST run `PRAGMA table_info(drawings)` and MUST abort the read with F-LINES-02 if a required column is missing.
- **R-LINES-04** [P0] LINES MUST select explicit columns and MUST NOT use `SELECT *` ([C2 §2]: ALTER-based migrations, `layout` added 2026-12-02).
- **R-LINES-05** [P0] LINES MUST read drawings of all saved layouts, MUST exclude `source` values starting with `replay-`, and MUST accept only `source = 'yahoo'` ([C2 §2], [C2 §7]).
- **R-LINES-06** [P0] LINES MUST accept only kinds `hline`, `hray`, `trend`, `ray`, `extended` ([C2 §2]) and MUST report every other kind as skipped (F-LINES-06).
- **R-LINES-07** [P0] LINES MUST skip and report a drawing that is unusable: symbol not in the universe, `points` not valid JSON, fewer points than the kind needs, non-finite price, or equal anchor times on a sloped kind (F-LINES-06).
- **R-LINES-08** [P0] If a line was active in the previous snapshot and is absent now, then LINES MUST set `removed_at`, MUST report one removal per symbol (F-LINES-03) and MUST NOT silently drop it. This rule does not apply when the whole read is empty (R-LINES-09).
- **R-LINES-09** [P0] If the whole read returns zero rows while the previous snapshot had active lines, then LINES MUST keep the previous snapshot unchanged (F-LINES-05).
- **R-LINES-10** [P1] LINES MUST accept `hline` from any `timeframe` and MUST accept every other kind only from `timeframe` = `daily_timeframe_value`; other combinations are skipped (F-LINES-06).
- **R-LINES-11** [P1] LINES MUST close the SQLite connection at the end of every run and MUST run the read as one short transaction.
- **R-LINES-12** [P1] LINES MUST NOT read or write the TickView tables `alerts` and `alert_log`; TickView alerts are unused.
- **R-LINES-13** [P0] LINES MUST NOT attach order, holdings or broker data to a `Line`.

### `tickview` service requirements [P0]

- **R-LINES-20** [P0] The `tickview` image MUST be built from TickView commit `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` on a Python 3.12 base ([DB4]; TickView supports Python 3.12 and 3.13 only, [C2 §1]). TickView ships no Dockerfile, so the repo MUST carry one.
- **R-LINES-21** [P0] The service MUST start with `python main.py --port 8095` and MUST NOT use `--native` or `--open` ([C2 §1]).
- **R-LINES-22** [P0] Compose MUST publish only `127.0.0.1:8095:8095`. TickView has no authentication and no `--host` option, so loopback is the only protection ([C2 §6]).
- **R-LINES-23** [P0] `TICKVIEW_DATA_DIR` MUST point to a named volume mounted read-write in `tickview` and read-only in `ipos-watch` ([DB5]; env name [C2 §2]).
- **R-LINES-24** [P0] The `tickview` container MUST have no `config.yaml` `telegram` section and no Telegram token, so TickView sends no message ([C2 §4]).
- **R-LINES-25** [P0] The owner MUST NOT create alerts in TickView. The alert engine stays idle with zero active alerts ([C2 §3]: one stream task per active alert).
- **R-LINES-26** [P1] The service MUST use `restart: unless-stopped` and a healthcheck on the UI port ([C3 §1] convention). The service MUST NOT be pinned to `latest`.
- **R-LINES-27** [P1] A TickView version change MUST update `tickview_commit` and the expected schema in section 8 in the same change.

## 2. Input contract [P0]

Source: TickView SQLite `drawings` ([C2 §2], [SRC02]).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `id` | integer | AUTOINCREMENT key | `drawings.id` | sample missing |
| `source` | text | provider name | `drawings.source` | `yahoo` |
| `symbol` | text | upper-case Yahoo ticker | `drawings.symbol` | `SAP.DE` |
| `timeframe` | text | chart timeframe at creation | `drawings.timeframe` | `1D` (literal: VERIFY) |
| `kind` | text | line kind | `drawings.kind` | `trend` |
| `points` | text (JSON) | `[{"time": UTC seconds, "price": float}]` | `drawings.points` | sample missing |
| `layout` | text | saved layout id | `drawings.layout` | sample missing |
| `color`, `text` | text, nullable | UI color, label | `drawings.color`, `drawings.text` | sample missing |

Anchors are snapped to existing chart bars by TickView ([C2 §3], [SRC06] `snapPoint`).

## 3. Output contract [P0]

`Line` is owned here. Table `lines`. Key: `line_id`. Idempotent: yes (upsert per run). Max age: `lines_max_age` (section 8); LINEEVAL treats a `Line` with older `read_at` as stale (F-LINES-01).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `line_id` | integer | TickView drawing id | `drawings.id` | sample missing |
| `symbol` | text | Yahoo ticker | upper-cased `drawings.symbol`; matches `UniverseEntry.symbol` | `SAP.DE` |
| `kind` | text | one of five kinds | `drawings.kind` | `hline` |
| `p1_time_utc`, `p1_price` | timestamptz, numeric | UTC, linear price | `points[0]`, sorted so `p1_time <= p2_time` | sample missing |
| `p2_time_utc`, `p2_price` | timestamptz, numeric, null for `hline`, `hray` | same | `points[1]` | null |
| `extension` | text | `FLAT_ALL`, `FLAT_FROM_P1`, `SLOPED_ALL` | table below | `SLOPED_ALL` |
| `timeframe`, `layout` | text | as stored | `drawings` | sample missing |
| `label`, `color` | text, nullable | display only | `drawings.text`, `drawings.color` | null |
| `geometry_hash` | text | sha256 hex | over `kind`, `p1`, `p2` | sample missing |
| `source_sha` | text | 40-hex commit | `tickview_commit` | `8056c2f1...` |
| `read_at` | timestamptz | UTC | read time | sample missing |
| `first_seen_at`, `removed_at` | timestamptz, `removed_at` nullable | UTC | snapshot lifecycle | sample missing |

Extension semantics per kind. TickView's own alert math: `hline` and `hray` use the constant `points[0].price`; `trend`, `ray`, `extended` extrapolate without clamping in both directions ([C2 §3], `logic/alerts.py:112-138`). IPOS keeps the level formulas and applies the domain column of the table below: `hray` has a level only from the `p1` session onward and none before it.

| Kind | `extension` | Domain of the level |
|---|---|---|
| `hline` | `FLAT_ALL` | every session, price `p1_price` |
| `hray` | `FLAT_FROM_P1` | sessions on or after the `p1` session (name-based, VERIFY) |
| `trend`, `ray`, `extended` | `SLOPED_ALL` | every session, unclamped straight line through p1, p2 |

The formula (DB9) lives in [line-evaluator.md](line-evaluator.md). The visual segment or ray extent of `trend` and `ray` is not used (section 10).

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-LINES-01 | SQLite file locked, missing or unreadable (volume empty, busy) | `sqlite3` error on open or query | keep previous snapshot; mark `read_at` unchanged; report to OPS | SYSTEM event via OPS; LINEEVAL evaluates the old snapshot until `lines_max_age` passes |
| F-LINES-02 | Schema differs from the pinned commit | required column missing in `PRAGMA table_info`, or `PRAGMA user_version` differs from `expected_user_version` | no read; keep snapshot; fail the LINES step | SYSTEM event via OPS (error text lists the missing column) |
| F-LINES-03 | A line was active last run and is absent now (one line or all lines of a symbol) | snapshot diff per line, only when the read returned rows (else F-LINES-05) | set `removed_at`; keep history; report one removal per symbol | one informational SYSTEM event `N lines removed for <symbol>` listing the removed `line_id`s (owner action, not an error) |
| F-LINES-04 | `tickview` UI down | HTTP or TCP check from `ipos-watch` to `tickview:8095` | continue reading SQLite; the owner cannot draw | SYSTEM event; shown in heartbeat |
| F-LINES-05 | Whole read empty while snapshot had active lines | row count 0 and previous active count over 0 | keep snapshot; do not set `removed_at` | SYSTEM event |
| F-LINES-06 | Drawing unusable or unsupported | R-LINES-06, 07, 10 checks | skip the drawing, keep others | SYSTEM event listing `line_id` and reason, once per drawing and day |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `check_tickview` | HTTP probe | UI up or down | F-LINES-04 |
| 2 | `open_ro` | file URI, `mode=ro` | connection | F-LINES-01 |
| 3 | `check_schema` | `PRAGMA table_info`, `user_version` | pass or fail | F-LINES-02 |
| 4 | `read_drawings` | explicit-column SELECT | raw rows | F-LINES-01 |
| 5 | `parse_validate` | raw rows, universe | `Line` list, skipped list | F-LINES-06 |
| 6 | `diff_snapshot` | `Line` list, `lines` | upserts, removals | F-LINES-03, F-LINES-05 |
| 7 | `hand_off` | active `Line` list | E04 to LINEEVAL; skipped and removed lists to OPS | none |

## 6. Interfaces [P1]

Edges owned: E03, E04, E13, E14 (observed only), E21 (hourly HTTP probe of the `tickview` UI, F-LINES-04). Definitions: [INTERACTIONS.md](INTERACTIONS.md). `UniverseEntry` is owned by [price-feed.md](price-feed.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real `tickview.db` sample is stored; fixtures are `sample missing` until the trial (A1) produces one.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-LINES-01 | R-LINES-03 | sample missing (`tickview.db` at the pinned commit) | start-up check | pass | copy without column `layout` returns F-LINES-02 and no `Line` |
| T-LINES-02 | R-LINES-05 | sample missing (rows: `yahoo`, `replay-x`, two layouts) | read | replay row absent; both layouts present | row with `source = 'replay-x'` never becomes a `Line` |
| T-LINES-03 | R-LINES-07 | sample missing (sloped kind with equal anchor times) | read | skipped with F-LINES-06; others kept | valid sloped drawing is kept |
| T-LINES-04 | R-LINES-08 | snapshot with 2 lines on SAP.DE and rows for other symbols; read 2 drops one SAP.DE line; read 3 drops the other | read three times | read 2: 1 `removed_at` set, SYSTEM report `1 lines removed for SAP.DE`; read 3: same for the second line | symbol with all lines present reports no removal |
| T-LINES-05 | R-LINES-09 | snapshot with lines, empty table | read | snapshot unchanged; F-LINES-05 | non-empty table updates normally |
| T-LINES-06 | R-LINES-02 | sample missing (`tickview.db` in WAL mode under writer) | read while a writer commits | read succeeds with no write attempt | `immutable=1` open is rejected by review |
| T-LINES-07 | R-LINES-22 | compose file | static check | published port string equals `127.0.0.1:8095:8095` | bare `8095:8095` fails |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `tickview_commit` | `8056c2f193ebdfdf64c2223ac44e1ebc7756013a` | git SHA | LINES |
| `drawings_path` | `/tickview-data/tickview.db` (mount path chosen here; file name [C2 §2]) | path | LINES |
| Required columns | `id, source, symbol, timeframe, kind, points, layout` | columns | LINES |
| `expected_user_version` | to verify ([C2 §2]: "up to 4" at the pinned commit) | integer | LINES |
| `daily_timeframe_value` | `1D` (VERIFY) | string | LINES |
| `sqlite_busy_timeout` | to verify | seconds | LINES |
| `lines_max_age` | to verify | duration | LINES |
| UI bind | `127.0.0.1:8095` | host port | [DB4] |

## 9. Platform notes [P2]

Engine today: WSL2 Docker, Ubuntu 26.04 ([C3 §6]). Put the named volume on the engine's ext4 storage, not on `/mnt/c` (9p) ([C3 §6]). Windows browser reaches the UI at `127.0.0.1:8095` only if WSL forwarding works (VERIFY). On Kubuntu, access by SSH tunnel is OPEN ([C3 table]). TickView's data layer polls Yahoo when the UI shows a chart, so the UI shares the Yahoo IP quota with PRICE ([C2 integration table]).

## 10. Open items [P3]

- VERIFY: a read-only mount (`:ro`) of a WAL-mode SQLite file allows reads while TickView writes, across two containers on one volume ([C2 §2] marks SQLite behavior unverified; DB5 requires `:ro`). Fallback if it fails: mount read-write and keep `mode=ro` in the connection.
- VERIFY: stored `timeframe` literal for the daily chart (`1D`) and `source` literal (`yahoo`).
- VERIFY: `hray` extends right from `p1` only (inferred from the kind name; [SRC03] gives names only).
- VERIFY: NiceGUI default bind is all interfaces in non-native mode ([C2 §6], not confirmed for the installed version), so loopback depends on the Compose publish rule.
- VERIFY: `pip install -r requirements.txt` at the pinned commit builds on `python:3.12` without GUI libraries (`nicegui[native]` pulls pywebview, [C2 §1]).
- VERIFY: HTTP path for the healthcheck returns 200 (`@ui.page("/")` only, [C2 §6]).
- VERIFY: Docker publish to `127.0.0.1` is reachable from the Windows host under WSL NAT ([C3 §5]: OpenProject uses `0.0.0.0` for WSL NAT forwarding).
- VERIFY: SQLite open `?mode=ro` URI and busy-timeout behavior on both Linux and Windows ([C2 §7] marks it unverified).
- OPEN: should a `trend` segment alert beyond its right anchor? IPOS follows TickView alert math (unclamped). Owner: owner.
- OPEN: detect active TickView alerts (`alerts.active = 1`) as a warning; not in D0. Owner: owner.
- OPEN: anchors beyond the last bar use TickView's calendar-day step on the chart ([C2 §3]); LINEEVAL uses exchange sessions. Owner: LINEEVAL.

## Traceability

[DB4], [DB5]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [SRC02], [SRC03], [SRC06]: files `02_`, `03_`, `06_` in `research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/`.

## Failure guard

[P0] A drawing that disappears, changes shape or cannot be read MUST NOT stop being monitored without an owner-visible SYSTEM event. A removal is informational, not an error. A silent empty line list is a defect.


=============== FILE: 05_blueprint/specs/chart-alerts/line-evaluator.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-LINEEVAL-001
title: "LINEEVAL: line value and line state evaluation"
description: "Reads Line records and Bar rows, computes the line value per trading day, runs the approach, touch and cross state machine, and writes LineState and CHART_LINE events."
tags: [ipos, spec, chart-alerts, lineeval]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-LINES-001, IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001]
---

# LINEEVAL: line value and line state evaluation

**Bottom line:** For each active line, LINEEVAL computes the line value for the current trading day, compares it with the hourly high, low and close, and moves the line through six states. A state change writes one `CHART_LINE` event. Stale or unusable inputs write no event and change no state. LINEEVAL never places an order.

## 1. Requirements [P0]

- **R-LINEEVAL-01** [P0] When OPS triggers a run (E12), LINEEVAL MUST evaluate every active `Line` (E04) of every symbol that has fresh bars.
- **R-LINEEVAL-02** [P0] LINEEVAL MUST compute the line value with the trading-day index formula in section 3 and MUST NOT use calendar seconds or log prices (INV-04, [DB9]).
- **R-LINEEVAL-03** [P0] LINEEVAL MUST map each anchor to a session index with the symbol's exchange calendar and MUST skip the line with F-LINEEVAL-02 if the anchor date is not a session.
- **R-LINEEVAL-04** [P0] LINEEVAL MUST detect a touch from the high and low of `1h` bars since the line's cursor, including the forming bar.
- **R-LINEEVAL-05** [P0] LINEEVAL MUST detect a cross only from the close of the newest `complete` `1h` bar beyond the break tolerance. A wick beyond the line with a close back inside MUST NOT cross.
- **R-LINEEVAL-06** [P0] If a symbol's bars exceed `max_age_1h` or its `Line` rows exceed `lines_max_age`, or PRICE reports it restated, then LINEEVAL MUST skip the symbol, MUST NOT change any state and MUST NOT emit a `CHART_LINE` event (F-LINEEVAL-01).
- **R-LINEEVAL-07** [P0] LINEEVAL MUST write the new `LineState` and insert the `Event` in one Postgres transaction.
- **R-LINEEVAL-08** [P0] LINEEVAL MUST apply at most one transition per line per run and MUST NOT synthesize intermediate events for skipped states.
- **R-LINEEVAL-09** [P0] On the first evaluation of a line, LINEEVAL MUST seed the state without an event (row `seed` in section 3).
- **R-LINEEVAL-10** [P1] If `geometry_hash` of a line changes, then LINEEVAL MUST reseed that line silently.
- **R-LINEEVAL-11** [P1] LINEEVAL MUST take ATR14, MA200 and RSI14 from `TechnicalEngine.compute_indicators(df_ohlcv, "daily")` over complete daily bars ([DB11]; `ipos/indicators/technical_engine.py`).
- **R-LINEEVAL-12** [P1] If ATR14 is unavailable (warm-up short or NaN), then LINEEVAL MUST skip the symbol (F-LINEEVAL-05).
- **R-LINEEVAL-13** [P1] LINEEVAL MUST skip a line whose value is not finite or not above zero (F-LINEEVAL-04).
- **R-LINEEVAL-14** [P1] LINEEVAL MUST read thresholds from config and MUST fail at start-up unless `touch <= break < approach` holds for both the percent and ATR parts.
- **R-LINEEVAL-15** [P0] LINEEVAL MUST return the skipped symbols and lines with reasons to OPS in process. OPS writes the SYSTEM events.
- **R-LINEEVAL-16** [P0] LINEEVAL MUST produce at most one event per line, state and session ([event-store.md](event-store.md) R-EVENTS-15). A repeated transition to the same state within one session MUST update `LineState` silently and MUST increment the duplicate counter. This is intended: it stops repeat messages.
- **R-LINEEVAL-17** [P0] If a sloped line has `i1 = i2`, then LINEEVAL MUST reject the line, MUST NOT write a `LineState` or an event for it, and MUST return it to OPS for a SYSTEM event (F-LINEEVAL-03).

## 2. Input contract [P0]

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `Line` (all fields) | record | see [line-source.md](line-source.md) | LINES (E04) | sample missing |
| `Bar` `1h` rows with `ts_utc` after the line's cursor | rows | UTC, linear price | PRICE (E05), [price-feed.md](price-feed.md) | sample missing |
| `Bar` `1d` rows, `complete = true`, 300+ sessions | rows | UTC, linear price | PRICE (E05) | sample missing |
| `UniverseEntry.calendar` | str | `XNYS`, `XNAS`, `XETR` | PRICE | `XETR` |
| `max_age_1h`, `data_delay_allowance` | duration | PRICE config | PRICE | to verify |

## 3. Output contract [P0]

`LineState` is owned here. Table `line_state`. Key: `line_id`. Idempotent: yes; a rerun on identical bars changes nothing. Max age: not applicable (current state; staleness is judged on the inputs, F-LINEEVAL-01).

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `line_id` | integer | `Line.line_id` | key | sample missing |
| `symbol` | text | Yahoo ticker | `Line.symbol` | `SAP.DE` |
| `state` | text | `CLEAR_ABOVE`, `CLEAR_BELOW`, `APPROACHING`, `TOUCHED`, `CROSSED_UP`, `CROSSED_DOWN` | state machine | `CLEAR_ABOVE` |
| `side` | text, null unless `APPROACHING` or `TOUCHED` | `ABOVE` or `BELOW` | price side of the line | `ABOVE` |
| `geometry_hash` | text | `Line.geometry_hash` | R-LINEEVAL-10 | sample missing |
| `level` | numeric | linear price | last computed value | sample missing |
| `last_bar_ts` | timestamptz | UTC | `ts_utc` of newest complete `1h` bar consumed (cursor) | sample missing |
| `state_changed_at`, `updated_at` | timestamptz | UTC | write time | sample missing |

Events written (E07): family `CHART_LINE`, `subject_id` = `line_id`, `price` = `C`, `level` = `L`, `context` = `close` (`C`), `MA200`, `RSI14`, `ATR14`. `session_date` = session `d`. Field rules: [event-store.md](event-store.md).

### Line value [P0]

For `d` = session date of the newest `1h` bar in the window, `i(x)` = ordinal of session `x` in the exchange calendar, `i1 = i(p1 session)`, `i2 = i(p2 session)`:

| Extension | Value `L(d)` |
|---|---|
| `FLAT_ALL` | `p1_price` |
| `FLAT_FROM_P1` | `p1_price` if `i(d) >= i1`; else no value, line not yet active |
| `SLOPED_ALL` | `p1_price + (p2_price - p1_price) * (i(d) - i1) / (i2 - i1)`, unclamped ([DB9], [C2 §3]) |

Anchor session: for `timeframe` = `daily_timeframe_value` the UTC date of the anchor time (daily bars sit at 00:00 UTC, [C2 §5]); `hline` needs no anchor. Window variables: `H` and `Lo` = max high and min low of `1h` bars with `ts_utc > last_bar_ts`; `C` = close of the newest complete `1h` bar.

Worked example. Index fraction only, no prices ([C2 §3] arithmetic): anchors Mon 2026-12-07 and Mon 2026-12-14 are 5 sessions apart. On Fri 2026-12-11 `(i(d) - i1) / (i2 - i1) = 4/5 = 80 %`; TickView's calendar-second math gives 4/7 = 57 %. The week has no exchange holiday: VERIFY against the calendar. Price example with real data: sample missing.

### State machine [P0]

Thresholds `A`, `T`, `B`, `Hy` from section 8, in price units at `L`. Mirror column applies when the price is below the line. First matching row wins, rows in the order shown.

| # | From (side ABOVE) | Condition | To | Emits | Mirror (side BELOW) |
|---|---|---|---|---|---|
| seed | no state | `C > L+A`; else `C < L-A`; else side by `C >= L` | `CLEAR_ABOVE`; `CLEAR_BELOW`; `APPROACHING` | no | same |
| 1 | `CLEAR_ABOVE` | `C < L-B` | `CROSSED_DOWN` | yes | `CLEAR_BELOW`: `C > L+B` to `CROSSED_UP` |
| 2 | `CLEAR_ABOVE` | `Lo <= L+T` and `C >= L-B` | `TOUCHED` | yes | `CLEAR_BELOW`: `H >= L-T` and `C <= L+B` |
| 3 | `CLEAR_ABOVE` | `Lo <= L+A` | `APPROACHING` | yes | `CLEAR_BELOW`: `H >= L-A` |
| 4 | `APPROACHING` | `C < L-B` | `CROSSED_DOWN` | yes | `C > L+B` to `CROSSED_UP` |
| 5 | `APPROACHING` | `Lo <= L+T` and `C >= L-B` | `TOUCHED` | yes | `H >= L-T` and `C <= L+B` |
| 6 | `APPROACHING` | `C > L+A+Hy` | `CLEAR_ABOVE` | no | `C < L-A-Hy` to `CLEAR_BELOW` |
| 7 | `TOUCHED` | `C < L-B` | `CROSSED_DOWN` | yes | `C > L+B` to `CROSSED_UP` |
| 8 | `TOUCHED` | `C > L+A+Hy` | `CLEAR_ABOVE` | no | `C < L-A-Hy` to `CLEAR_BELOW` |
| 9 | `CROSSED_DOWN` | `C > L+B` | `CROSSED_UP` | yes | `CROSSED_UP`: `C < L-B` to `CROSSED_DOWN` |
| 10 | `CROSSED_DOWN` | `C < L-A-Hy` | `CLEAR_BELOW` | no | `CROSSED_UP`: `C > L+A+Hy` to `CLEAR_ABOVE` |
| - | any | no row matches | unchanged | no | same |

The six states are `CLEAR_ABOVE`, `CLEAR_BELOW`, `APPROACHING`, `TOUCHED`, `CROSSED_UP`, `CROSSED_DOWN` ([DB10]). Rows 6, 8 and 10 return to `CLEAR_*` silently; row 9 is a reversal cross. The mirror of the touch rule from below is inferred from [RPT §2(d)], not stated there.

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-LINEEVAL-01 | Bars stale, lines stale, or symbol restated | PRICE max-age rule; `lines_max_age`; PRICE restated list | skip symbol; keep state and cursor; no event | SYSTEM event via OPS |
| F-LINEEVAL-02 | Anchor date is not an exchange session | calendar lookup fails | skip line | SYSTEM event via OPS with `line_id` |
| F-LINEEVAL-03 | Sloped line with `i1 = i2` | index compare (R-LINEEVAL-17) | reject line | SYSTEM event via OPS |
| F-LINEEVAL-04 | `L` not finite or `L <= 0` (far extrapolation of a falling line) | value check | skip line | SYSTEM event via OPS |
| F-LINEEVAL-05 | ATR14 unavailable | NaN or warm-up flag from `TechnicalEngine` | skip symbol | SYSTEM event via OPS |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `select_symbols` | lines, PRICE report | symbols to evaluate | F-LINEEVAL-01 |
| 2 | `indicators` | complete `1d` bars | ATR14, MA200, RSI14 | F-LINEEVAL-05 |
| 3 | `map_anchors` | `Line`, calendar | `i1`, `i2`, `i(d)` | F-LINEEVAL-02, 03 |
| 4 | `line_value` | extension, indices | `L` | F-LINEEVAL-04 |
| 5 | `window` | `1h` bars after cursor | `H`, `Lo`, `C` | F-LINEEVAL-01 |
| 6 | `transition` | state, `L`, bands, `H`, `Lo`, `C` | new state, emit flag | none |
| 7 | `commit` | state, event | `line_state`, `events` in one transaction | DB down: run fails loud |

## 6. Interfaces [P1]

Edges owned: E05 (read), E07. Edge E04 is consumed. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Event insert API: [event-store.md](event-store.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. Adapted from [RPT §8.2], linear prices only; the log-channel, causality and schema-gate tests are not carried over. Real price samples do not exist yet: fixtures are `sample missing`.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-LINEEVAL-01 | R-LINEEVAL-02 | `XNYS` sessions 2026-12-07 to 2026-12-14 (calendar), prices: sample missing | `L(2026-12-11)` | index fraction equals 4/5 | calendar-second fraction 4/7 is not accepted |
| T-LINEEVAL-02 | R-LINEEVAL-02 | `XETR` Easter and `XNYS` Thanksgiving spans, prices: sample missing | `L` per session across the holiday | equal `L` step per session, no calendar-day drift | line across a weekend only steps once per session |
| T-LINEEVAL-03 | R-LINEEVAL-09, 08 | sample missing (bars: cross, linger in `TOUCHED` for 5 runs, oscillate inside `Hy`, clear) | replay runs | exactly 1 `APPROACHING`, 1 `TOUCHED`, 1 `CROSSED_DOWN`; 0 on identical rerun | seed run emits 0 events |
| T-LINEEVAL-04 | R-LINEEVAL-04 | sample missing (`1h` close 3 % above the line, one bar low touched it) | run | `TOUCHED` emitted | same bars with low above `L+T` emit no `TOUCHED` |
| T-LINEEVAL-05 | R-LINEEVAL-05 | sample missing (wick below `L-B`, close above `L-B`) | run | no `CROSSED_DOWN` | close below `L-B` emits `CROSSED_DOWN` |
| T-LINEEVAL-06 | R-LINEEVAL-06 | sample missing (`XETR` bars lagged 90 minutes in open hours) | run | 0 `CHART_LINE` events; symbol in the skipped list | fresh bars evaluate |
| T-LINEEVAL-07 | R-LINEEVAL-01 | sample missing (100 symbols x 5 lines stored bars) | run | completes in under 2.0 s ([RPT §8.2] test 7) | none |
| T-LINEEVAL-08 | R-LINEEVAL-13 | sample missing (falling line extrapolated to `L <= 0`) | run | line skipped with F-LINEEVAL-04 | rising line evaluates |
| T-LINEEVAL-09 | R-LINEEVAL-10 | sample missing (`Line` with changed `geometry_hash`) | run | state reseeded, 0 events | unchanged hash keeps state |

## 8. Config and limits [P2]

Defaults from [DB10] and [RPT §2(d)]; all configurable; all to verify. Percent terms are percent of `L`; ATR terms are price units; the larger applies.

| Constant | Percent part | ATR14 multiple | Owner |
|---|---|---|---|
| `approach` (`A`) | 2.0 % | 0.75 | LINEEVAL |
| `touch` (`T`) | 0.3 % | 0.15 | LINEEVAL |
| `break` (`B`) | 0.5 % | 0.25 | LINEEVAL |
| `hysteresis` (`Hy`) | none | 0.25 | LINEEVAL |
| `daily_timeframe_value` | `1D` (VERIFY) | - | [line-source.md](line-source.md) |

## 9. Platform notes [P2]

`exchange_calendars` supplies sessions for `XNYS`, `XNAS`, `XETR` (install: VERIFY). All stored times are UTC; session dates are exchange-local (INV-05). `TechnicalEngine` uses TA-Lib (`talib`); the `ipos-watch` image MUST provide it (VERIFY).

## 10. Open items [P3]

- VERIFY: `exchange_calendars` installs on Python 3.12 and exposes `XNYS`, `XNAS`, `XETR` with holiday and early-close data ([DB14] marks the install unverified).
- VERIFY: the `talib` wheel or system library is available for the `python:3.12` base image.
- VERIFY: XNYS has sessions on every weekday from 2026-12-07 to 2026-12-14.
- OPEN: percent and ATR parts are mixed in [RPT §2(d)] without a unit basis; this spec reads percent as percent of `L`. Owner: owner.
- OPEN: a return from `TOUCHED` to `CLEAR_*` is silent (rows 6, 8); decide whether it deserves an event. Owner: owner.
- OPEN: a retest of the line from the far side after a cross has no `APPROACHING` row (as in the report). Owner: owner.
- OPEN: an anchor beyond the last bar on a non-session day fails F-LINEEVAL-02; TickView places such anchors by calendar-day step on the chart ([C2 §3]). Owner: owner.
- OPEN: a reseeded line (R-LINEEVAL-10) is silent even when the edit moves the line through price. Owner: owner.

## Traceability

[DB9], [DB10], [DB11]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md). [RPT]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md` §2(d), §8.2 under `research/2026-12-07-chart-level-alerting/`.

## Failure guard

[P0] LINEEVAL MUST NOT turn stale, missing or unmappable input into "no event". Every skipped symbol or line MUST reach OPS with a reason, and a state change MUST NOT be committed without its event.


=============== FILE: 05_blueprint/specs/chart-alerts/rule-evaluator.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-RULES-001
title: "RULES: per-symbol playbook rule evaluator"
description: "Reads daily bars from Postgres, evaluates the exact per-symbol playbook conditions once per session close, writes RuleState and SYMBOL_RULE events on state change."
tags: [ipos, spec, chart-alerts, rules]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-EVENTS-001]
---

# RULES: per-symbol playbook rule evaluator

**Bottom line:** RULES reads stored `1d` bars, computes indicators with `TechnicalEngine`, and evaluates four playbook conditions per symbol after each session close. It writes `RuleState` and one `SYMBOL_RULE` event per state change. It states a condition, never a recommendation, never reads holdings and never touches the 126 macro rules (weekly report, out of scope).

## 1. Requirements [P0]

- **R-RULES-01** [P0] When OPS triggers a run (E12) and an exchange has a completed session `D` without a `RuleState` evaluation for `D`, RULES MUST evaluate every rule of section 3 for each symbol of that exchange, once per `(symbol, rule_id, D)`.
- **R-RULES-02** [P0] RULES MUST read only `Bar` rows with `interval = 1d` and `complete = true` (E06) and MUST NOT call the network.
- **R-RULES-03** [P0] RULES MUST compute every indicator with `TechnicalEngine.compute_indicators(df_ohlcv, timeframe)` and MUST NOT reimplement SMA, RSI, ATR or Stochastic ([B2 Q1]).
- **R-RULES-04** [P0] If a symbol has fewer than `min_history_sessions` daily bars, or the engine reports `insufficient_warmup` for an input of the rule, then RULES MUST write no `RuleState`, MUST emit no event and MUST report F-RULES-01.
- **R-RULES-05** [P0] When a `(symbol, rule_id)` has no `RuleState`, RULES MUST store the first computed state silently and MUST NOT emit an event (seed).
- **R-RULES-06** [P0] When the computed state differs from the stored state, RULES MUST update `RuleState` and MUST emit exactly one event with `state_from` and `state_to` (E08), both in one transaction (R-EVENTS-05). RULES MUST NOT emit an event while the state is unchanged.
- **R-RULES-07** [P0] A rule with timeframe `weekly` MUST evaluate only on the last session of its week per the exchange calendar, using the completed weekly bar. RULES MUST resample the daily bars to weeks (week = Monday to Sunday of `session_date`; open = first open, high = max, low = min, close = last close, volume = sum) and MUST NOT use a partial week.
- **R-RULES-08** [P0] If the `1d` bar of session `D` is missing, incomplete or stale, then RULES MUST skip that symbol for `D`, MUST NOT advance `last_session_date` and MUST report F-RULES-02.
- **R-RULES-09** [P0] When several sessions are pending for a symbol, RULES MUST evaluate them in ascending `session_date` order so no state change is lost.
- **R-RULES-10** [P0] RULES MUST be idempotent: a second run for the same `D` MUST write no row and no event.
- **R-RULES-11** [P0] RULES MUST build the event `text` from the templates in section 3, MUST NOT use an LLM, and MUST NOT use words that recommend an action (buy, sell, reduce, add, stop).
- **R-RULES-12** [P0] RULES MUST NOT read `in_holdings`, positions, cash or broker data and MUST NOT write them into `RuleState` or an event.
- **R-RULES-13** [P1] If an indicator value is NaN at the evaluated row, then RULES MUST treat the rule as not evaluable for `D` and report F-RULES-03.

## 2. Input contract [P0]

`Bar` and `UniverseEntry` are owned by [price-feed.md](price-feed.md) (fields, types and units: sections 2 and 3). RULES reads only these fields:

| Object | Fields read |
|---|---|
| `UniverseEntry` | `symbol`, `calendar` |
| `Bar` (`interval = 1d`, `complete = true`) | `symbol`, `session_date`, `open`, `high`, `low`, `close`, `volume` |
| PRICE report to OPS (F-PRICE-07) | short-history list |

## 3. Output contract [P0]

`RuleState` is owned here. Table `rule_state`, Postgres `priv_ipos_alerts`. Key: `(symbol, rule_id)`. Idempotent: yes. Max age: one completed session behind for `daily` rules, one completed week for `weekly` rules; older is F-RULES-02.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `symbol` | text | Yahoo ticker | `UniverseEntry.symbol` | `SAP.DE` |
| `rule_id` | text | catalogue id | table below | `RULE-MA200` |
| `state` | text | state value | table below | `POSITIVE` |
| `state_since` | date | session date | `session_date` of the last change (seed date at first write) | sample missing |
| `last_session_date` | date | session date | last evaluated `D` | sample missing |
| `inputs` | jsonb | indicator values | values read at `D` (`close`, `MA50`, `MA200`, `STOCH_K`, `RSI14`) | sample missing |
| `updated_at`, `run_id` | timestamptz, uuid | UTC, `RunRecord.run_id` | write time, current run | sample missing |

### Rule catalogue

Source paths are under [04_playbook/modules/](../../../04_playbook/modules/). `C` = `close`. Thresholds are strict where the playbook writes `>` or `<`.

| rule_id | Source (path:line) | Condition and timeframe | Inputs (engine names) | States | Emits on |
|---|---|---|---|---|---|
| `RULE-MA200` | `TECH_MOVING_AVERAGES.md:39-46` | daily: `C < MA200` is `NEGATIVE`; `C >= MA200` is `POSITIVE` | `close`, `MA200` | `NEGATIVE`, `POSITIVE` | `POSITIVE` to `NEGATIVE`, `NEGATIVE` to `POSITIVE` |
| `RULE-MA50-200` | `TECH_MOVING_AVERAGES.md:48-50` | daily: `MA50 > MA200` is `SUPPORTIVE`; `MA50 < MA200` is `WEAKER`; equality keeps the stored state | `MA50`, `MA200` | `SUPPORTIVE`, `WEAKER` | any change |
| `RULE-STOCH-ZONE` | `TECH_OSCILLATORS.md:34-36` | weekly, slow stochastic (14,3,3): `K > 80` is `OVERBOUGHT`; `K < 20` is `OVERSOLD`; else `NEUTRAL` | `STOCH_K` | `OVERBOUGHT`, `OVERSOLD`, `NEUTRAL` | any change |
| `RULE-RSI-WEEKLY` | `TECH_OSCILLATORS.md:39-42,86-89` | weekly RSI14: `> 70` is `ABOVE_70`; `< 30` is `BELOW_30`; else `BETWEEN` | `RSI14` | `ABOVE_70`, `BELOW_30`, `BETWEEN` | any change |

Event fields RULES supplies (all other `Event` fields: [event-store.md](event-store.md)):

| Event field | Value from RULES |
|---|---|
| `family`, `symbol`, `subject_id` | `SYMBOL_RULE`, symbol, `rule_id` |
| `state_from`, `state_to`, `price` | stored state, new state, `close` of `D` |
| `level` | `MA200` for `RULE-MA200`, else null |
| `context` | only `close`, `MA200`, `RSI14`, `ATR14` ([event-store.md](event-store.md) section 8), taken from the rule's own timeframe frame; a NaN value is omitted |
| `source_ref` | `rules:<rule_id>` (playbook path:line stays in the catalogue) |
| dedupe `session_date` | `D` |

Event `text` templates (UTF-8, one line, symbol omitted because DIGEST prints it; `V` = value with 2 decimals):

| rule_id and `state_to` | `text` |
|---|---|
| `RULE-MA200` `NEGATIVE` | `MA200 filter negative: close V below MA200 V` |
| `RULE-MA200` `POSITIVE` | `MA200 filter positive: close V at or above MA200 V` |
| `RULE-MA50-200` `SUPPORTIVE` / `WEAKER` | `MA50 V above MA200 V` / `MA50 V below MA200 V` |
| `RULE-STOCH-ZONE` `OVERBOUGHT` / `OVERSOLD` / `NEUTRAL` | `Weekly stochastic K V above 80 (overbought zone)` / `... below 20 (oversold zone)` / `... back between 20 and 80` |
| `RULE-RSI-WEEKLY` `ABOVE_70` / `BELOW_30` / `BETWEEN` | `Weekly RSI14 V above 70 (Power Zone: momentum confirmation)` / `... below 30 (oversold zone)` / `... back between 30 and 70` |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-RULES-01 | History too short for a rule (warm-up) | `len(daily) < min_history_sessions`, or `insufficient_warmup` true for a rule input | no state, no event; list symbol and rule in the skip report | SYSTEM event from OPS, once per symbol per day |
| F-RULES-02 | `1d` bar for `D` missing, incomplete or stale | no `complete = true` row for `D`, or `last_session_date` older than the max age | skip symbol for `D`; keep `RuleState`; retry next run | SYSTEM event from OPS (stale rule) |
| F-RULES-03 | Indicator NaN at the evaluated row, or engine raises | NaN check; exception from `compute_indicators` | skip that rule for `D`; keep `RuleState` | SYSTEM event from OPS with exception class |
| F-RULES-04 | Postgres unreachable on read or write | driver error | abort the RULES step; no partial `RuleState` write | run fails loud; heartbeat absent |
| F-RULES-05 | Calendar lookup fails for a `calendar` code | exception from the calendar library | skip the exchange; no evaluation | SYSTEM event from OPS |

RULES returns its skip report (symbol, rule, `D`, failure id) to OPS in process; OPS writes the SYSTEM events ([operations.md](operations.md)).

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `pending_sessions` | `RuleState.last_session_date`, calendar | ascending pending `D` per symbol | F-RULES-05 |
| 2 | `load_daily` | `bars` (`1d`, complete) | daily frame per symbol | F-RULES-04, F-RULES-02 |
| 3 | `check_warmup` | frame length, PRICE short list | go or skip | F-RULES-01 |
| 4 | `compute` | daily frame; weekly resample | `TechnicalEngine` frames (`daily`, `weekly`) | F-RULES-03 |
| 5 | `classify` | indicator row at `D` | state per rule (weekly rules only if `D` ends its week) | none |
| 6 | `seed_or_compare` | state, `RuleState` | seed silently, or change | none |
| 7 | `write` | state, event | `rule_state` upsert, E08 insert | F-RULES-04 |
| 8 | `report_to_ops` | skip list, counts | in-process result | none |

## 6. Interfaces [P1]

Edges owned: E06, E08. Definitions: [INTERACTIONS.md](INTERACTIONS.md). Run trigger E12 from OPS. `Bar` from [price-feed.md](price-feed.md). Event delivery: [digest-sender.md](digest-sender.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. The only indicator fixture in the repo is synthetic (`tests/test_m14_technical_engine.py:12-29`, random seed 42), so every fixture below is `sample missing` until PRICE stores real bars.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-RULES-01 | R-RULES-06 | sample missing (real `1d` series of one symbol that crossed MA200) | seed, then evaluate the crossing session | exactly 1 event, `state_from` `POSITIVE`, `state_to` `NEGATIVE`, key `(SYMBOL_RULE, symbol, RULE-MA200, NEGATIVE, D)` | series with close unchanged vs MA200 yields 0 events |
| T-RULES-02 | R-RULES-04 | sample missing (same series cut to 199 bars) | evaluate | no `RuleState`, no event, F-RULES-01 in the skip report | 300 bars writes a `RuleState` |
| T-RULES-03 | R-RULES-05 | sample missing | first evaluation | `RuleState` written, 0 events | second evaluation with a changed state emits 1 event |
| T-RULES-04 | R-RULES-07 | sample missing (daily series, weekly RSI crossing 70 on a Wednesday close, back under by Friday) | evaluate Wednesday, then Friday | weekly rules not evaluated on Wednesday; at most 1 weekly event per week | the same series evaluated on the last session of a week emits the change |
| T-RULES-05 | R-RULES-10 | sample missing | run twice for the same `D` | second run adds 0 rows and 0 events | new `D` adds rows |
| T-RULES-06 | R-RULES-08 | sample missing (`1d` bar for `D` with `complete = false`) | evaluate | symbol skipped, F-RULES-02, `last_session_date` unchanged | `complete = true` evaluates |
| T-RULES-07 | R-RULES-11 | all templates | render every state | no text contains buy, sell, reduce, add or stop; no `_`, `*`, backtick | n/a |
| T-RULES-08 | catalogue | 3 real rule lines in the first digest | owner reads them against the playbook text | owner verdict per line (critical path O4) | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `min_history_sessions` | 300 ([DB7]; INTERACTIONS E06) | daily sessions | PRICE (R-PRICE-05) |
| MA periods | 50, 200 | bars | playbook (`TECH_MOVING_AVERAGES.md:12`) |
| Stochastic | 14, 3, 3; zones 80, 20 | bars, K | `technical_engine.py:18`, `TECH_OSCILLATORS.md:34-36` |
| RSI | 14; zones 70, 30 | bars, RSI | `technical_engine.py:16`, `TECH_OSCILLATORS.md:39-41` |
| Engine warm-up flags | MA50 under 50, MA200 under 200, RSI14 and ATR14 under 15, STOCH under 17 | bars | `technical_engine.py:62,66,70,74,80` |

## 9. Platform notes [P2]

Runs inside `ipos-watch`. The engine imports `talib` (`technical_engine.py:10`); the Windows venv holds `ta_lib` 0.7.1 but `pyproject.toml` does not declare it, so the image installs and pins it. Dates use the exchange-local `session_date`; timestamps stay UTC.

## 10. Open items [P3]

- VERIFY: TA-Lib 0.7.1 installs on the Python 3.12 container image (wheel or C library build).
- VERIFY: `exchange_calendars` offers `XNYS`, `XNAS`, `XETR` and a "last session of the week" lookup.
- VERIFY: a daily bar flagged `complete = true` after the close is final (F1 saw XETRA 20 minutes behind, [ASM F1]).
- OPEN: MA timebase. The playbook inputs are `tech_ma_50w`, `tech_ma_200w` (`03_extract/indicators.jsonl:4-5`, "200-period; weekly"); [DB7] and the engine assume daily bars (MA200 on 200 sessions). Needed: owner decision daily vs weekly MA. Owner: owner.
- OPEN: which stochastic line the zone uses (%K or %D); `TECH_OSCILLATORS.md:34-36` names none; this spec uses `STOCH_K`. Owner: owner.
- OPEN: weekly rules use completed weeks only (R-RULES-07); [DB11] reads "weekly RSI from daily bars resampled". Confirm no partial-week evaluation. Owner: owner.
- OPEN: optional confirmation "2 weekly closes" for the MA200 filter (`TECH_MOVING_AVERAGES.md:92`); off in this spec. Owner: owner.
- OPEN: stochastic crossover: "near or after oversold/overbought" has no number (`TECH_OSCILLATORS.md:77-81`). Missing: distance from the zone.
- OPEN: MA contraction: "flat slope + compressed range" (`TECH_MOVING_AVERAGES.md:57-67`). Missing: slope and range thresholds.
- OPEN: volume breakout CONFIRMED/WEAK: "relative volume high/low" (`TECH_VOLUME_CONFIRMATION.md:51-58`). Missing: baseline and ratio; also no breakout definition.
- OPEN: impulse vs correction volume (`TECH_VOLUME_CONFIRMATION.md:43-45`). Missing: ratio.
- OPEN: swing-low and swing-high break (`TREND_BREAKS_TRANSITIONS.md:43-52`). Missing: pivot rule (the 3-bar fractal at `TRAILING_STOP_POLICIES.md:128,138` is an example, `regime.py` uses a close-only pivot), timeframe, confirmation.
- OPEN: trailing stops REL_HILO and Donchian N=10/14 (`TRAILING_STOP_POLICIES.md:136-173`) and CRV floor 1.3 (`TREND_BREAKS_TRANSITIONS.md:99-108`) are per position or per trade. They need holdings and are excluded by R-RULES-12.
- OPEN: liquidity gate (ADTV 400k, price 10 "example", `EXECUTION_LIQUIDITY_FILTERS.md:43,47`): example values, not a signal. Excluded.
- OPEN: `Bar` close is unadjusted ([R-PRICE-04](price-feed.md)); a split restates history and MA200 (PRICE F-PRICE-06). RULES behavior after a restatement is not specified. Owner: PRICE.
- OPEN: event `text` omits the symbol; LINEEVAL text must do the same (DIGEST prints the symbol). Owner: LINEEVAL.

## Traceability

[B2 Q1]: [B2_playbook_conditions_and_critical_path_spec.md](../../research/2026-12-07-chart-level-alerting/findings/B2_playbook_conditions_and_critical_path_spec.md). [DB7], [DB11]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). Engine: [technical_engine.py](../../../ipos/indicators/technical_engine.py), [test_m14_technical_engine.py](../../../tests/test_m14_technical_engine.py).

## Failure guard

[P0] RULES MUST NOT let an unevaluable rule look like a calm one. A symbol skipped for warm-up, missing bars or NaN MUST appear in the skip report that OPS turns into a SYSTEM event, and MUST NOT change its stored state.


=============== FILE: 05_blueprint/specs/chart-alerts/event-store.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-EVENTS-001
title: "EVENTS: event store"
description: "Receives Event records from LINEEVAL, RULES and OPS, writes each state change once to Postgres table events, and serves unsent events to DIGEST."
tags: [ipos, spec, chart-alerts, events]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-DIGEST-001, IPOS-SPEC-ALERT-OPS-001]
---

# EVENTS: event store

**Bottom line:** EVENTS stores every alert fact as one `Event` row, keyed by a hash of the dedupe key, so a repeated state change inserts nothing. A row stays unsent until DIGEST confirms delivery. EVENTS holds no portfolio, position, cash, broker or order data.

## 1. Requirements [P0]

- **R-EVENTS-01** [P0] When a producer submits an event (E07, E08, E09), EVENTS MUST compute `event_id` as the lower-case hex SHA-256 of the UTF-8 JSON array `[family, symbol or null, subject_id, state_to, session_date]` ([DB12] dedupe key), with compact separators.
- **R-EVENTS-02** [P0] EVENTS MUST insert with insert-or-ignore on the unique `event_id` and MUST NOT raise an error for a duplicate.
- **R-EVENTS-03** [P0] EVENTS MUST return `(inserted, ignored)` counts to the caller on every call. OPS records the counts in `RunRecord`.
- **R-EVENTS-04** [P0] If an event is invalid (section 4, F-EVENTS-02), then EVENTS MUST reject it with an exception and MUST NOT write or drop it silently.
- **R-EVENTS-05** [P0] EVENTS MUST write through a connection supplied by the caller, so LINEEVAL and RULES commit state and event in one transaction.
- **R-EVENTS-06** [P0] EVENTS MUST insert every event with `digest_id` NULL. Only `mark_sent` MAY set it.
- **R-EVENTS-07** [P0] `mark_sent(event_ids, digest_id)` MUST update only rows with `digest_id IS NULL`, and DIGEST MUST call it only after a 2xx Telegram reply ([DB13]). EVENTS MUST NOT send a message.
- **R-EVENTS-08** [P0] After insert, EVENTS MUST reject any change to a row except `digest_id` from NULL to a value (F-EVENTS-05).
- **R-EVENTS-09** [P0] EVENTS MUST NOT store holdings, position size, cash, broker or order data. `context` keys outside the allowed set MUST be rejected.
- **R-EVENTS-10** [P0] EVENTS MUST serve unsent events with the query contract in section 3 and MUST NOT delete an unsent event.
- **R-EVENTS-11** [P1] EVENTS MUST store all timestamps as `timestamptz` in UTC (INV-05).
- **R-EVENTS-12** [P1] If `retention_days` is set, then `purge_sent` MUST delete only rows with `digest_id` set and `created_at` older than the limit, and the limit MUST cover at least the current and previous `session_date`.
- **R-EVENTS-13** [P1] EVENTS MUST expose `oldest_unsent_age()` for OPS (F-EVENTS-04).
- **R-EVENTS-14** [P1] EVENTS MUST create `events` and its indexes idempotently at start-up.
- **R-EVENTS-15** [P0] EVENTS MUST store at most one event per `(family, symbol, subject_id, state_to, session_date)`. For a line this means at most one event per line, state and session. A repeated transition to the same state within one session is an ignored duplicate (F-EVENTS-03): the producer updates its own state silently and the `ignored` counter increments. This is intended: it stops repeat messages.

## 2. Input contract [P0]

Producers call `insert_events(conn, events)`. Producer-side meaning of each field: [line-evaluator.md](line-evaluator.md), [rule-evaluator.md](rule-evaluator.md), [operations.md](operations.md).

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `family` | str | `CHART_LINE`, `SYMBOL_RULE`, `SYSTEM` | producer | `CHART_LINE` |
| `symbol` | str or null | Yahoo ticker; null for `SYSTEM` | producer | `SAP.DE` |
| `subject_id` | str | line id, rule id or system check id | producer | sample missing |
| `state_from`, `state_to` | str or null, str | state vocabulary of the producer | producer | `CLEAR_ABOVE`, `TOUCHED` |
| `observed_at` | timestamptz | UTC | producer | sample missing |
| `price`, `level` | numeric or null | linear price; `level` null if none | producer | sample missing |
| `context` | JSON object | allowed keys in section 8 | producer | sample missing |
| `text` | str | UTF-8, one line, no Markdown control characters unescaped | producer | sample missing |
| `source_ref` | str | pointer to the producing record, `lines:<line_id>`, `rules:<rule_id>`, `ops:<check_id>` | producer | `lines:` + id |
| `run_id` | uuid | `RunRecord.run_id` | OPS | sample missing |
| `session_date` | date | exchange-local session date; not stored; used only for `event_id`. `SYSTEM`: UTC date of `observed_at` | producer | `2026-12-09` |

## 3. Output contract [P0]

`Event` is owned here, exactly as [DB12]. Table `events` in Postgres `priv_ipos_alerts` ([DB6]). Key: unique `event_id`. Idempotent: yes. Max age: `retention_days` for sent rows; unsent rows are never purged.

| Column | Type | Null | Constraint |
|---|---|---|---|
| `event_id` | text | no | `UNIQUE`; `CHECK (event_id ~ '^[0-9a-f]{64}$')` |
| `family` | text | no | `CHECK (family IN ('CHART_LINE','SYMBOL_RULE','SYSTEM'))` |
| `symbol` | text | yes | `CHECK ((family = 'SYSTEM') = (symbol IS NULL))` |
| `subject_id` | text | no | non-empty |
| `state_from` | text | yes | - |
| `state_to` | text | no | non-empty |
| `observed_at` | timestamptz | no | UTC |
| `price` | numeric | yes | - |
| `level` | numeric | yes | null if the event has no level |
| `context` | jsonb | no | default `'{}'`; key set per family (section 8) |
| `text` | text | no | `CHECK (text !~ E'[\\r\\n]')` |
| `source_ref` | text | no | non-empty |
| `run_id` | uuid | no | no foreign key (OPS owns `runs`) |
| `digest_id` | text | yes | NULL until sent; no foreign key (DIGEST owns `digests`) |
| `created_at` | timestamptz | no | default `now()` |

Indexes: partial `(observed_at, event_id) WHERE digest_id IS NULL`; `(symbol, observed_at)`. A `BEFORE UPDATE` trigger rejects any change except `digest_id` NULL to value (R-EVENTS-08).

`digest_id` lifecycle:

| State | `digest_id` | Entered by | Left by |
|---|---|---|---|
| unsent | NULL | `insert_events` | `mark_sent` after DIGEST confirms 2xx |
| sent | value set by DIGEST | `mark_sent` | `purge_sent` only |

Query contract for DIGEST (E10): returns every row with `digest_id IS NULL`, columns `event_id, family, symbol, subject_id, state_from, state_to, observed_at, price, level, context, text, source_ref, run_id, created_at`, ordered by `observed_at, event_id`. Grouping by family then symbol is DIGEST's job ([DB13]). An empty result means no message.

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-EVENTS-01 | Postgres unreachable on insert, read or `mark_sent` | driver error | raise; caller rolls back; events stay unsent | run fails loud; for `SYSTEM` inserts: stdout log and missing heartbeat (E09) |
| F-EVENTS-02 | Invalid event: bad `family`, `symbol` rule, empty field, line break in `text`, unknown `context` key | validation before insert | raise; write nothing | run fails loud |
| F-EVENTS-03 | Duplicate `event_id` | insert-or-ignore affects 0 rows | ignore; count in `ignored` | counter in `RunRecord` (E07, E08) |
| F-EVENTS-04 | Unsent events older than `unsent_alarm_age` | `oldest_unsent_age()` | report to OPS | SYSTEM event from OPS |
| F-EVENTS-05 | Update of an immutable column or reset of `digest_id` | trigger | raise; row unchanged | run fails loud |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `validate` | event fields | accepted event | F-EVENTS-02 |
| 2 | `make_event_id` | dedupe key fields | `event_id` | none |
| 3 | `insert_events` | rows, caller connection | `(inserted, ignored)` | F-EVENTS-01, F-EVENTS-03 |
| 4 | `list_unsent` | none | unsent rows (E10) | F-EVENTS-01 |
| 5 | `mark_sent` | `event_ids`, `digest_id` | updated row count | F-EVENTS-01, F-EVENTS-05 |
| 6 | `purge_sent` | `retention_days` | deleted row count | F-EVENTS-01 |
| 7 | `oldest_unsent_age` | none | duration or none | F-EVENTS-04 |

## 6. Interfaces [P1]

Edges owned: E07, E08, E09 (write side), E10, E18 (`mark_sent`, called by DIGEST), E19 (`oldest_unsent_age()`, read by OPS). Definitions: [INTERACTIONS.md](INTERACTIONS.md). `mark_sent` is called by [digest-sender.md](digest-sender.md).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real event row exists yet: fixtures are `sample missing`.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-EVENTS-01 | R-EVENTS-01, 02, 03, 15 | sample missing (one `CHART_LINE` event) | insert the same dedupe key twice | 1 row; counts `(1,0)` then `(0,1)` | same key with another `session_date` inserts a second row |
| T-EVENTS-02 | R-EVENTS-01 | sample missing (two events differing only in `state_to`) | insert both | 2 rows, different `event_id` | identical fields give identical `event_id` |
| T-EVENTS-03 | R-EVENTS-04, 09 | sample missing (`SYSTEM` event with a symbol; event with context key `position_size`) | insert | both raise; 0 rows | valid `SYSTEM` event with null symbol inserts |
| T-EVENTS-04 | R-EVENTS-07 | sample missing (3 unsent rows) | `mark_sent` twice | first call updates 3 rows, second 0; `digest_id` unchanged | rows not in `event_ids` stay NULL |
| T-EVENTS-05 | R-EVENTS-08 | sample missing (1 sent row, 1 unsent row) | `UPDATE` `price`; `UPDATE` `digest_id` to NULL | both rejected | `UPDATE` `digest_id` from NULL to a value succeeds |
| T-EVENTS-06 | R-EVENTS-10 | sample missing (2 sent, 2 unsent) | list unsent | exactly the 2 unsent rows, ordered by `observed_at, event_id` | none |
| T-EVENTS-07 | R-EVENTS-12 | sample missing (old sent row, old unsent row) | `purge_sent` | sent row deleted; unsent row kept | `retention_days` unset deletes nothing |
| T-EVENTS-08 | R-EVENTS-05 | sample missing | insert, then roll back the caller transaction | 0 rows | commit keeps the row |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `retention_days` | unset (keep all) | days | EVENTS |
| `unsent_alarm_age` | to verify | duration | EVENTS |
| `context` keys, `CHART_LINE` and `SYMBOL_RULE` | `close`, `MA200`, `RSI14`, `ATR14` ([DB12]) | price, indicator values | EVENTS |
| `context` keys, `SYSTEM` | defined by OPS | - | [operations.md](operations.md) |

## 9. Platform notes [P2]

Postgres 16.15 on `postgres:5432`, network `shared-db-net`, role `priv_ipos_alerts_app`, created by hand with psql following the house pattern ([C3 §2]). The role connection limit follows the existing range of 20 to 40 ([C3 §2]); value for this role: to verify. The shared cluster has no scheduled backup ([C3 §2]); OPS adds `pg_dump` of `priv_ipos_alerts` ([DB14]).

## 10. Open items [P3]

- VERIFY: `INSERT ... ON CONFLICT (event_id) DO NOTHING` reports 0 affected rows for an ignored duplicate on PostgreSQL 16.15 with the chosen driver ([C3 §2] gives the version only).
- VERIFY: the `BEFORE UPDATE` trigger works for the app role, which owns the database under the house provisioning pattern ([C3 §2]).
- OPEN: schema migration tool for all seven tables (idempotent `CREATE TABLE IF NOT EXISTS` is the only mechanism specified). Owner: OPS.
- OPEN: `SYSTEM` `session_date` as UTC date of `observed_at`; confirm with the OPS dedupe needs. Owner: OPS.
- OPEN: whether `digest_id` gets a foreign key to `digests` and when the `digests` row is written (same transaction as `mark_sent`). Owner: DIGEST.
- OPEN: partial delivery when a digest is split into several messages; which `event_ids` are marked. Owner: DIGEST.

## Traceability

[DB6], [DB12], [DB13], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). Dedupe key origin: [C1](../../research/2026-12-07-chart-level-alerting/findings/C1_spec_and_process_doc_practice.md) and [INTERACTIONS.md](INTERACTIONS.md).

## Failure guard

[P0] EVENTS MUST NOT lose or silently skip an event. A duplicate MUST be counted, an invalid event MUST raise, and an unsent event MUST stay queryable until DIGEST confirms delivery.


=============== FILE: 05_blueprint/specs/chart-alerts/digest-sender.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-DIGEST-001
title: "DIGEST: grouped Telegram message"
description: "Reads unsent events from Postgres, renders one grouped plain-text message per run, sends it through send_telegram_message and marks events sent only after a 2xx reply."
tags: [ipos, spec, chart-alerts, digest]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-EVENTS-001, IPOS-SPEC-ALERT-OPS-001]
downstream: [IPOS-SPEC-ALERT-OPS-001]
---

# DIGEST: grouped Telegram message

**Bottom line:** DIGEST reads events with `digest_id IS NULL`, renders one message grouped by family and symbol, sends it to the owner's private chat and marks the events sent only after Telegram accepts it. It sends nothing when no event is pending, carries no holdings, size, cash or broker data, and places no order.

## 1. Requirements [P0]

- **R-DIGEST-01** [P0] When OPS triggers DIGEST (E12), DIGEST MUST read all events with `digest_id IS NULL` (E10). If none exist, then DIGEST MUST send nothing and return `SUPPRESSED`.
- **R-DIGEST-02** [P0] DIGEST MUST render the message with the template in section 3: SYSTEM first, then CHART_LINE, then SYMBOL_RULE; one heading per symbol; a section with zero events omitted; the footer `Information only. IPOS places no orders.` as the last line of every message.
- **R-DIGEST-03** [P0] If the rendered text exceeds `max_chars` (3,900), then DIGEST MUST split it into parts at symbol-group boundaries so that every part is at most `max_chars` including header and footer. DIGEST MUST NOT split a text of exactly `max_chars` or less.
- **R-DIGEST-04** [P0] DIGEST MUST send through `send_telegram_message(text, bot_token, chat_id, thread_id)` in `ipos/export/telegram.py` and MUST NOT use another transport. DIGEST MUST NOT use Hermes ([C3 §3.2]).
- **R-DIGEST-05** [P0] DIGEST MUST call `mark_sent(event_ids, digest_id)` for a part's events, and insert the `Digest` row, in one transaction only after `send_telegram_message` returns without exception (2xx and `ok` true, `telegram.py:251-262`). On any exception the events MUST keep `digest_id` NULL. Marking is per part.
- **R-DIGEST-06** [P0] DIGEST MUST send parts in order and MUST stop at the first failed part. Later parts keep `digest_id` NULL.
- **R-DIGEST-07** [P0] When an attempt fails with `TelegramDispatchError`, DIGEST MUST retry that part up to `send_attempts` times with `retry_wait_s` between attempts, then give up until the next trigger. DIGEST MUST NOT retry `TelegramConfigError`.
- **R-DIGEST-08** [P0] If a send fails, then DIGEST MUST report failure id and attempt count to OPS in process, and MUST NOT mark any event of the failed part.
- **R-DIGEST-09** [P0] DIGEST MUST NOT put holdings values, position sizes, cash, broker data, `in_holdings` or any order field into a message. DIGEST MUST render only the event fields named in section 2.
- **R-DIGEST-10** [P0] DIGEST MUST read `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and optional `TELEGRAM_THREAD_ID` from the environment, and MUST NOT write their values to a log, a `Digest` row, a `RunRecord` or an exception text. DIGEST MUST replace the token value with `***` in any text it stores or logs.
- **R-DIGEST-11** [P0] DIGEST MUST replace the characters `_`, `*`, `` ` `` and `[` with a space in every inserted `text` before rendering, because `send_telegram_message` always sends `parse_mode` `Markdown` (`telegram.py:237`). Stored event `text` stays unchanged.
- **R-DIGEST-12** [P1] DIGEST MUST support a dry run that renders the message to stdout, sends nothing and marks nothing. The first send in a new environment MUST be a dry run the owner inspects (same rule as [telegram-digest.md:27](../telegram-digest.md)).
- **R-DIGEST-13** [P1] DIGEST MUST send at most one digest per trigger (E11); the parts of a split digest belong to that digest.

## 2. Input contract [P0]

`Event` is owned by [event-store.md](event-store.md) (fields, types and units: sections 2 and 3). DIGEST reads only these `Event` fields: `event_id`, `family`, `symbol`, `text`, `observed_at`, `digest_id` (filter `IS NULL`).

The `text` field rule (UTF-8, one line, no Markdown control characters unescaped) is defined in [event-store.md](event-store.md) section 2. DIGEST expects `text` without the symbol, because DIGEST prints the symbol as the group heading.

Environment keys (names only): `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional). Source: `telegram.py:224-226`.

## 3. Output contract [P0]

`Digest` is owned here. Table `digests`, Postgres `priv_ipos_alerts`. Key: `digest_id`. One row per message part actually accepted by Telegram. Idempotent: no; the send-then-mark order (R-DIGEST-05) prevents a repeat except F-DIGEST-04. Max age: n/a.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `digest_id` | text | uuid as text (matches `Event.digest_id`) | generated at send, stored after 2xx | sample missing |
| `run_id` | uuid | `RunRecord.run_id` | current run | sample missing |
| `part_no`, `part_count` | integer | - | split position | `1`, `1` |
| `event_count` | integer | events | events in this part | sample missing |
| `char_count` | integer | characters | length of the sent text | sample missing |
| `sent_at` | timestamptz | UTC | time of the 2xx reply | sample missing |

Message template (literal; `{...}` filled, `Berlin` = `Europe/Berlin` local time; the part line only when `part_count` > 1):

```
IPOS alerts {YYYY-MM-DD HH:MM} Berlin | {N} events
part {i}/{k}

SYSTEM ({n1})
- {text} ({HH:MM})

CHART LINES ({n2})
{SYMBOL}
- {text} ({HH:MM})

SYMBOL RULES ({n3})
{SYMBOL}
- {text} ({HH:MM})

Information only. IPOS places no orders.
```

| Layout rule | Value |
|---|---|
| `{N}` | total events in the digest across all parts |
| Order | families as above; symbols A to Z; lines by `observed_at` ascending |
| Line time | `{HH:MM}` Berlin; `{MM-DD HH:MM}` when `observed_at` is not today (delayed events) |
| Characters | UTF-8 ([event-store.md](event-store.md) section 2); no emoji; `_ * ` [` replaced per R-DIGEST-11 |

What the owner sees:

| Situation | Owner sees |
|---|---|
| No new event | No message. This is correct. |
| Telegram fails for one hour, then recovers | Next message holds the delayed events with their original times plus a SYSTEM line "digest delivery failed" (written by OPS from F-DIGEST-01). |
| Telegram fails across 18:00 | No heartbeat message at 18:00; after recovery the heartbeat and the SYSTEM lines arrive. |
| Token or chat id wrong or missing | Nothing arrives and no heartbeat. The container stdout shows `DIGEST_CONFIG` (F-DIGEST-02). |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-DIGEST-01 | Telegram non-2xx, timeout or network error | `TelegramDispatchError` after `send_attempts` | keep `digest_id` NULL; report to OPS; next trigger retries | SYSTEM event from OPS; next message; missing heartbeat if it persists |
| F-DIGEST-02 | Token or chat id missing | `TelegramConfigError` | no send, no retry; report to OPS | stdout `DIGEST_CONFIG`; no heartbeat |
| F-DIGEST-03 | Telegram rejects the text (HTTP 400, unparsable) | `TelegramDispatchError` text starts `Telegram API error HTTP 400` | treat as F-DIGEST-01; log the part length and the rejected family, never the token | no message and no heartbeat; stdout `DIGEST_REJECTED` |
| F-DIGEST-04 | Telegram accepted but the mark transaction failed | DB error after 2xx | log `DIGEST_MARK_FAILED`; events stay unsent; the next trigger resends (at-least-once) | possible duplicate message; SYSTEM event from OPS |
| F-DIGEST-05 | Part 1 sent, a later part failed | failure after a marked part | part 1 stays marked; later events stay NULL | next message carries the rest |
| F-DIGEST-06 | One line longer than a part can hold | length check | cut the line to fit and end it with `...`; log `DIGEST_TRUNCATED` with `event_id` | visible in the message |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | `load_unsent` | `events` with `digest_id IS NULL` | event list | none; empty list returns `SUPPRESSED` |
| 2 | `group` | event list | families, symbols, lines | none |
| 3 | `sanitize` | `text` | text without `_ * ` [` | none |
| 4 | `render_parts` | groups, template, `max_chars` | text parts | F-DIGEST-06 |
| 5 | `send_part` | part, env keys | reply or exception | F-DIGEST-01, 02, 03 |
| 6 | `mark_part` | part events, `Digest` row | one transaction | F-DIGEST-04 |
| 7 | `report_to_ops` | counts, failure ids | in-process result | none |

## 6. Interfaces [P1]

Edges owned: E10, E11, E18 (`mark_sent` after 2xx). Definitions: [INTERACTIONS.md](INTERACTIONS.md). Trigger E12 from [operations.md](operations.md). Event fields: [event-store.md](event-store.md). `RunRecord` consumers read the outcome ([operations.md](operations.md)).

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real event rows exist yet, so fixtures are `sample missing`. The fake Telegram server uses the `api_url` argument of `send_telegram_message` (`telegram.py:220`).

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-DIGEST-01 | R-DIGEST-01 | sample missing (zero unsent events) | trigger | no HTTP call; result `SUPPRESSED` | one unsent event triggers one call |
| T-DIGEST-02 | R-DIGEST-02 | sample missing (1 SYSTEM, 1 CHART_LINE, 1 SYMBOL_RULE event) | render | text equals the template: `3 events`, sections in order SYSTEM, CHART LINES, SYMBOL RULES, exact footer | no SYSTEM event: section absent, `2 events` |
| T-DIGEST-03 | R-DIGEST-03 | sample missing (events whose text totals 3,901 characters) | render | 2 parts, each at most 3,900 characters with header and footer, each event in exactly one part | text of exactly 3,900 characters yields 1 part |
| T-DIGEST-04 | R-DIGEST-05 | sample missing; fake server returns 500, then 200 | trigger twice, then a third time | after 500: 0 events marked, 0 `Digest` rows; after 200: all marked, 1 row; third trigger sends nothing | 200 on the first call marks at once |
| T-DIGEST-05 | R-DIGEST-06 | sample missing; 2 parts; fake server fails part 2 | trigger | part 1 events marked, part 2 events NULL, F-DIGEST-05 | both parts 200 mark all |
| T-DIGEST-06 | R-DIGEST-11 | sample missing (text containing `_`, `*`, `[`) | render | rendered text contains none of the four characters | text without them is unchanged |
| T-DIGEST-07 | R-DIGEST-09 | sample missing (events for a symbol with `in_holdings` true) | render | message contains no `in_holdings`, no amount and no word outside template and event `text` | n/a |
| T-DIGEST-08 | R-DIGEST-10 | fake server drops the connection; token placeholder in env | trigger | stdout and `RunRecord.error_summary` contain no token substring | n/a |
| T-DIGEST-09 | R-DIGEST-01, 05 | real send (critical path O3) | owner reads the message; trigger again | one message on the phone; second trigger sends nothing | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| `max_chars` | 3900: house bound (`ipos/export/telegram.py` `extract_digest_from_report`, `max_chars=3900`; [telegram-digest.md:31](../telegram-digest.md)) | characters | DIGEST |
| Telegram `sendMessage` hard limit | 4096 (VERIFY, section 10); `max_chars` stays below it | characters | Telegram |
| `timeout_s` | 10 (default of `send_telegram_message`, `telegram.py:221`) | seconds | DIGEST |
| `send_attempts`, `retry_wait_s` | to verify; total retry time MUST stay below the 60-minute slot | count, seconds | DIGEST |
| `display_timezone` | `Europe/Berlin` ([DB14] heartbeat zone) | IANA name | DIGEST |
| Footer | `Information only. IPOS places no orders.` ([DB13]) | text | DIGEST |

## 9. Platform notes [P2]

Runs inside `ipos-watch`; the same code runs on WSL2 and Kubuntu. The container needs outbound HTTPS to `api.telegram.org` (`telegram.py:30`) and the time zone database for `Europe/Berlin`. `ipos/export/telegram.py` imports `ipos.config.load` and `ipos.export.snapshot` (`telegram.py:25-26`), so the image carries the `ipos` package. Telegram keeps sent content and a sent message cannot be recalled ([telegram-digest.md:54](../telegram-digest.md)); the privacy rule is therefore enforced before sending.

## 10. Open items [P3]

- VERIFY: Telegram `sendMessage` hard limit is 4,096 characters, and the unit (characters, or UTF-16 units after entity parsing). Primary source to cite: Telegram Bot API, method `sendMessage`, parameter `text`. Basis today: `telegram-digest.md:31`, `telegram.py:9`.
- VERIFY: legacy `Markdown` parse mode rejects unmatched `_`, `*`, `` ` ``, `[` with HTTP 400 (basis: [telegram-digest.md:55](../telegram-digest.md)).
- VERIFY: Telegram HTTP 429 reply, `retry_after` field, and per-chat message rate.
- VERIFY: a `requests` exception text can contain the request URL with the bot token (reason for R-DIGEST-10).
- VERIFY: the container image carries the time zone database for `Europe/Berlin`.
- OPEN: SYSTEM section is placed first so a failure is never in a later part; [DB13] lists CHART_LINE, SYMBOL_RULE, SYSTEM. Confirm order. Owner: owner.
- OPEN: DIGEST prints the symbol as heading, so every producer's `text` MUST omit the symbol; LINEEVAL text unchecked. Owner: LINEEVAL.
- OPEN: `send_telegram_message` hard-codes `parse_mode` `Markdown` (`telegram.py:237`); R-DIGEST-11 works around it. Alternative: add a `parse_mode` parameter (code change). Owner: owner.
- OPEN: flood guard: maximum parts per trigger when many events are pending. Owner: owner.
- OPEN: a persistently rejected part (F-DIGEST-03) blocks every later digest; quarantine rule not defined. Owner: DIGEST.
- OPEN: use a new bot for IPOS; the community bot is a different tenant ([C3 §3.2]). Token and chat id come from the owner setup in [operations.md](operations.md).

## Traceability

[DB13], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C3]: [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). Sender: [telegram.py](../../../ipos/export/telegram.py). House style and privacy rule: [telegram-digest.md](../telegram-digest.md), [COMPONENT_LEDGER.md](../COMPONENT_LEDGER.md) row TELEGRAM.

## Failure guard

[P0] DIGEST MUST NOT mark an event sent before Telegram accepts the message, and MUST NOT send holdings, sizes, cash or broker data. A lost message is worse than a repeated one.


=============== FILE: 05_blueprint/specs/chart-alerts/operations.md ===============

---
type: Specification
id: IPOS-SPEC-ALERT-OPS-001
title: "OPS: schedule, calendar gate, stale detection, heartbeat, deployment"
description: "Runs the hourly chain PRICE, LINES, LINEEVAL, RULES, DIGEST inside ipos-watch, records every run, raises SYSTEM events for faults, and defines the ipos-alerts compose deployment."
tags: [ipos, spec, chart-alerts, operations]
status: draft
version: "0.1.0"
as_of: 2026-12-09
upstream: [IPOS-SPEC-ALERT-PRICE-001]
downstream: [IPOS-SPEC-ALERT-PRICE-001, IPOS-SPEC-ALERT-LINES-001, IPOS-SPEC-ALERT-LINEEVAL-001, IPOS-SPEC-ALERT-RULES-001, IPOS-SPEC-ALERT-DIGEST-001]
---

# OPS: schedule, calendar gate, stale detection, heartbeat, deployment

**Bottom line:** OPS triggers one run per hour at minute 05 while a market needs it, takes a lock, records one `RunRecord` per run, turns every module fault and every stale symbol into a `SYSTEM` event, and sends a heartbeat at 18:00 Europe/Berlin. It deploys as compose project `ipos-alerts` with two services. It never places an order and never reads holdings.

## 1. Requirements [P0]

- **R-OPS-01** [P0] OPS MUST run its scheduler inside the `ipos-watch` process, with one job worker, and MUST NOT depend on a host scheduler for the hourly chain.
- **R-OPS-02** [P0] At every minute-05 slot the `hourly` job MUST call PRICE, run the stale check (R-OPS-06), then call LINES, LINEEVAL, RULES (only when due) and DIGEST in this order (E12).
- **R-OPS-03** [P0] The `hourly` job MUST run a slot only if, per `UniverseEntry.calendar`, (a) a universe exchange is in session at the slot time, or (b) a session closed at most 30 minutes before the slot, or (c) a completed session has no RULES evaluation yet and the exchange has not opened again. A gated-out slot MUST write no `RunRecord` and MUST log `SLOT_GATED`.
- **R-OPS-04** [P0] Before a run, OPS MUST take the run lock. If it cannot, then OPS MUST write a `RunRecord` with `terminal_state` `SKIPPED` and F-OPS-03, MUST NOT call any module, and MUST NOT wait.
- **R-OPS-05** [P0] OPS MUST write the `RunRecord` with `RUNNING` at start and MUST close it with exactly one terminal state in section 3. A `RUNNING` record at start-up is a crash (F-OPS-05).
- **R-OPS-06** [P0] Immediately after PRICE and before LINES and LINEEVAL, OPS MUST apply the PRICE staleness rule and constants ([price-feed.md](price-feed.md) section 3) to every symbol and interval, and MUST pass the stale set to LINEEVAL and RULES so they emit no market event for those symbols.
- **R-OPS-07** [P0] For each stale symbol OPS MUST write one `SYSTEM` event (`OPS-STALE:<symbol>`, `state_to` `STALE`), and one with `state_to` `FRESH` on recovery. If every universe symbol is stale, then OPS MUST write one event `OPS-STALE:ALL` instead.
- **R-OPS-08** [P0] OPS MUST write one `SYSTEM` event for each failure id in the reports of PRICE, LINES, LINEEVAL, RULES, DIGEST and EVENTS (F-EVENTS-04 from `oldest_unsent_age()`, E19) (E09). `subject_id` is `<failure id>` or `<failure id>:<key>`; `state_to` is `RAISED`. OPS MUST NOT let a module write `SYSTEM` events.
- **R-OPS-09** [P0] A module fault MUST NOT stop DIGEST in the same run, so its `SYSTEM` event is sent. Only an unreachable Postgres (F-OPS-06) may end the run before DIGEST.
- **R-OPS-10** [P0] Every day at 18:00 Europe/Berlin OPS MUST write a `SYSTEM` event `OPS-HEARTBEAT` (`state_to` `ALIVE`) and MUST trigger DIGEST, on trading and non-trading days. The text MUST name the symbol count, the active line count, the stale count and the last run state, and nothing about holdings.
- **R-OPS-11** [P0] At start-up, before the scheduler starts, OPS MUST (a) check the tables and the env key names, (b) close every `RUNNING` record as `SKIPPED` with F-OPS-05, (c) compare the gated slots since the last `hourly` `RunRecord` with the stored records and raise F-OPS-02 for a gap, (d) raise F-OPS-04 for each 18:00 heartbeat date without a heartbeat event, then trigger DIGEST. On the first start without any `RunRecord`, OPS MUST skip (b) to (d).
- **R-OPS-12** [P0] OPS MUST write all logs to stdout and stderr with the `run_id`, and MUST NOT log a secret value; env keys appear by name only.
- **R-OPS-13** [P0] The deployment MUST follow section 8: one compose project, no new database container, `127.0.0.1` binding only, env file outside Git, no secret in compose, image or Git.
- **R-OPS-14** [P1] A backup of the database `priv_ipos_alerts` and of the TickView volume MUST exist before the service counts as running for the owner (frequency: section 10).
- **R-OPS-15** [P1] A `RunRecord` MUST NOT carry holdings, position, cash or order data.
- **R-OPS-16** [P0] If a step returns no result or raises, then OPS MUST record that step as `FAILED` in `RunRecord.step_results`, MUST write one `SYSTEM` event for F-OPS-09, MUST continue with the later steps that do not depend on it, and MUST close the run `DEGRADED` or `SKIPPED` (section 3).

## 2. Input contract [P0]

| Field | Type | Unit | Source | Example |
|---|---|---|---|---|
| `calendar` | text | exchange_calendars code | `UniverseEntry.calendar` ([price-feed.md](price-feed.md)) | `XETR` |
| step result (E17) | in-process record | step name; status `OK`, `DEGRADED` or `FAILED`; counts; failure ids | PRICE R-PRICE-12, LINES, LINEEVAL, RULES, DIGEST | sample missing |
| newest stored bar per symbol and interval (E20) | timestamptz | UTC | `Bar.ts_utc`, `Bar.complete` | sample missing |
| newest `Line` snapshot per symbol (E20) | timestamptz, timestamptz | UTC | `Line.read_at`, `Line.removed_at` | sample missing |
| oldest unsent event age (E19) | duration or none | seconds | `oldest_unsent_age()` ([event-store.md](event-store.md)) | sample missing |
| env key names | names only | - | `ipos-alerts.env` (section 8) | `TELEGRAM_BOT_TOKEN` |

## 3. Output contract [P0]

`RunRecord` is owned here. Table `runs`, Postgres `priv_ipos_alerts`. Key: `run_id`. Idempotent: no (one record per run). Max age: the newest `hourly` record MUST NOT be older than the slot gap checked at start-up.

| Field | Type | Unit | Derivation | Example |
|---|---|---|---|---|
| `run_id` | uuid | - | generated at start | sample missing |
| `job` | text | `hourly`, `heartbeat`, `startup` | trigger | `hourly` |
| `scheduled_for` | timestamptz, null for `startup` | UTC | slot time | sample missing |
| `started_at`, `finished_at` | timestamptz, `finished_at` null while `RUNNING` | UTC | clock | sample missing |
| `terminal_state` | text | `RUNNING`, `SENT`, `SUPPRESSED`, `DEGRADED`, `SKIPPED` | table below | `SENT` |
| `exchanges_due` | text[] | calendar codes | R-OPS-03 | `{XETR,XNYS}` |
| `rules_ran` | boolean | - | RULES called | `false` |
| `symbols_total`, `symbols_stale` | integer | symbols | universe, R-OPS-06 | sample missing |
| `events_written` | jsonb | counts per family plus `duplicates_ignored` | EVENTS return | sample missing |
| `digest_parts_sent` | integer | parts | DIGEST return | `1` |
| `step_results` | jsonb | step name to status `OK`, `DEGRADED` or `FAILED` | E17 step results, R-OPS-16 | sample missing |
| `failure_ids` | text[] | `F-...` ids | E17 step results | `{F-PRICE-03}` |
| `error_summary` | text | redacted text | exception class and message without secrets | null |
| `build_ref` | text | image tag or git SHA | build argument | sample missing |

| Terminal state | Set when |
|---|---|
| `SENT` | at least one part accepted and `failure_ids` empty |
| `DEGRADED` | at least one part accepted and `failure_ids` not empty |
| `SUPPRESSED` | nothing unsent after dedupe |
| `SKIPPED` | lock not taken, run aborted, crash found at start-up, DIGEST failed (F-DIGEST-01), or a step failed and no part was accepted (F-OPS-09) |

`HEARTBEAT-MISS` ([FLOWS.md](FLOWS.md)) is an absence, not a stored state. OPS records it at the next start-up as F-OPS-04.

`SYSTEM` check ids written by OPS (`subject_id`): `OPS-STALE:<symbol>`, `OPS-STALE:ALL`, `OPS-HEARTBEAT`, `F-OPS-02`, `F-OPS-03`, `F-OPS-04:<date>`, `F-OPS-05`, `F-OPS-09:<step name>`, and relayed module failure ids. Event fields and dedupe: [event-store.md](event-store.md). OPS sets `source_ref` to `ops:<subject_id>`, `symbol` null, and `session_date` to the UTC date of `observed_at`.

`SYSTEM` event `context` keys defined here (EVENTS accepts the set per [event-store.md](event-store.md) section 8):

| Key | Used by | Meaning |
|---|---|---|
| `symbols` | stale, relayed faults | list of Yahoo tickers |
| `interval` | stale | `1h` or `1d` |
| `failure_id` | relayed faults | `F-...` id |
| `first_slot_utc`, `last_slot_utc` | F-OPS-02 | first and last missed slot |
| `symbols_total`, `active_lines`, `symbols_stale`, `last_run_state`, `last_run_at_utc` | heartbeat | counts and last `RunRecord` state |

## 4. Failure modes [P0]

| ID | Condition | Detection | Action | Operator-visible |
|---|---|---|---|---|
| F-OPS-01 | Bars older than the PRICE max age for a symbol | R-OPS-06 per symbol, interval | suppress market events for the symbol; write `OPS-STALE` event | SYSTEM line; `FRESH` line on recovery |
| F-OPS-02 | Gap larger than one scheduled run | R-OPS-11(c) | write one event with the first and last missed slot | SYSTEM line at start-up |
| F-OPS-03 | A run is still active when the next slot fires | lock not taken | `SKIPPED` record; no module call; no wait | SYSTEM line, once per day |
| F-OPS-04 | Service down at 18:00 | R-OPS-11(d) | write one event per missed date | missing daily message, then a SYSTEM line |
| F-OPS-05 | `RUNNING` record left by a crash | R-OPS-11(b) | close as `SKIPPED`; write an event | SYSTEM line at start-up |
| F-OPS-06 | Postgres unreachable or tables missing | driver error at start or in a run | end the run; log `DB_DOWN` to stdout; retry next slot | no heartbeat; container log |
| F-OPS-07 | Required env key name missing | R-OPS-11(a) | refuse to start the chain; log the key name | no message, no heartbeat; container log |
| F-OPS-08 | Backup not made or failed | exit code of the backup job | none yet (section 10) | OPEN |
| F-OPS-09 | A step returns no result or raises | exception, or missing E17 result | record the step `FAILED` in `RunRecord`; write one `SYSTEM` event; continue with later steps that do not depend on it; close the run `DEGRADED` or `SKIPPED` | SYSTEM line in the digest of the same run |

## 5. Process [P1]

| Step | Actor | Input | Output | Failure handling |
|---|---|---|---|---|
| 1 | scheduler | clock, minute 05 | slot | F-OPS-02 at start-up |
| 2 | `gate` | calendars, slot, RULES pending | run or `SLOT_GATED` | none |
| 3 | `lock_and_record` | lock key, `runs` | `RunRecord` `RUNNING` | F-OPS-03, F-OPS-06 |
| 4 | PRICE | E12 | bars | module failure ids, F-OPS-09 |
| 5 | `stale_check` | newest bars (E20), PRICE rule | stale set, `OPS-STALE` events | F-OPS-01 |
| 6 | LINES, LINEEVAL | E12, stale set | lines, `CHART_LINE` events | module failure ids, F-OPS-09 |
| 7 | RULES (when due) | E12, stale set | `SYMBOL_RULE` events | module failure ids, F-OPS-09 |
| 8 | `relay_faults` | E17 step results | `SYSTEM` events | F-OPS-06 |
| 9 | DIGEST | E12 | message or `SUPPRESSED` | F-DIGEST-01, F-OPS-09 |
| 10 | `close_record` | results | terminal state, `finished_at` | F-OPS-06 |

Heartbeat job: steps 3, 8 (write `OPS-HEARTBEAT`), 9, 10. Start-up job: R-OPS-11, then DIGEST.

Schedule:

| Job | Trigger | Calendar gate | Calls (E12) |
|---|---|---|---|
| `hourly` | every hour at minute 05 | R-OPS-03 | PRICE, LINES, LINEEVAL, RULES (when due), DIGEST |
| `heartbeat` | daily 18:00 Europe/Berlin | none, every calendar day | OPS writes the event, then DIGEST |
| `startup` | process start, before the scheduler | none | OPS checks, then DIGEST |
| `backup` | host timer, frequency OPEN | none | none; `pg_dump` and volume archive (section 8) |

Stale detection uses the PRICE rule and constants (owner PRICE; not duplicated here):

| Interval | Rule | Constant | Constraint |
|---|---|---|---|
| `1h` | lag of the newest complete bar behind the expected newest bar | `max_age_1h`, to verify | below 90 minutes ([RPT §8.2] test 7); above the observed XETRA delay of 20 minutes ([ASM F1]) |
| `1d` | same rule on daily bars after the close | `max_age_1d`, to verify | none yet |

One-time owner setup (no secret value goes into Git, chat or this repo):

1. Confirm the shared Postgres container `ki-basis-shared-postgres` runs and the network `shared-db-net` exists ([C3 §2]).
2. Create role and database as superuser with `docker exec -i ki-basis-shared-postgres psql -U postgres -v ON_ERROR_STOP=1`, following `leela-op178/setup-priv-roles.sh:27-40`:
   `CREATE ROLE priv_ipos_alerts_app LOGIN PASSWORD '<generated hex>' CONNECTION LIMIT <n>;` then `CREATE DATABASE priv_ipos_alerts OWNER priv_ipos_alerts_app;` then `REVOKE CONNECT ON DATABASE priv_ipos_alerts FROM PUBLIC;` then `GRANT CONNECT ON DATABASE priv_ipos_alerts TO priv_ipos_alerts_app;`. Generate the password with `openssl rand -hex 24` and write it straight into the env file, never to the screen.
3. Create a new Telegram bot with `@BotFather` ([C3 §3.2]), copy its token, open a chat with the bot, and find the numeric chat id of that private chat. Do not reuse the community bot.
4. Create `ipos-alerts.env` outside the Git work tree, readable by the owner only, with the keys of section 8. Type the values there only.
5. Check `git status`: no env file and no secret in the work tree (critical path O1).
6. Write `configs/alert_universe.yaml` with the symbols ([DB8]); start the stack; run the DIGEST dry run (R-DIGEST-12); then enable sending.
7. Open `http://127.0.0.1:8095` and draw the first lines ([line-source.md](line-source.md)).

## 6. Interfaces [P1]

Edges owned: E09, E12. Edges read: E17 (step results from PRICE, LINES, LINEEVAL, RULES, DIGEST), E19 (oldest unsent event age), E20 (bar and line freshness). Definitions: [INTERACTIONS.md](INTERACTIONS.md). Runtime scenarios: [FLOWS.md](FLOWS.md) S1 to S4. `tickview` requirements stay in [line-source.md](line-source.md) (R-LINES-20 to R-LINES-27); this spec adds only the compose-level facts.

## 7. Tests [P1]

Status: `proposed_unexecuted`. No real run exists, so recorded fixtures are `sample missing`; calendar fixtures come from the calendar library.

| Test | Requirement | Fixture | Action | Semantic oracle | Negative control |
|---|---|---|---|---|---|
| T-OPS-01 | R-OPS-03 | calendar library, `XETR` and `XNYS` | slot on a Saturday; slot at an open session | Saturday: 0 `RunRecord`, `SLOT_GATED` logged; open session: 1 record | slot with a pending completed session runs even when no session is open |
| T-OPS-02 | R-OPS-04 | two simultaneous triggers | start both | 1 run `RUNNING`; the other record `SKIPPED` with F-OPS-03, no module called | two sequential triggers both run |
| T-OPS-03 | R-OPS-06, 07 | sample missing (SAP.DE bars lagged 90 minutes in open `XETR` hours) | run twice, then fresh bars | 0 market events for SAP.DE; 1 `OPS-STALE:SAP.DE` `STALE`; second run adds 0; recovery adds 1 `FRESH` | lag below `max_age_1h` yields no event |
| T-OPS-04 | R-OPS-11 | `runs` with last `hourly` record 3 hours old in a session day | start-up | 1 F-OPS-02 event naming first and last missed slot | last record within one slot yields none |
| T-OPS-05 | R-OPS-05, 11 | a `RUNNING` record | start-up | record `SKIPPED`, F-OPS-05 event | closed record untouched |
| T-OPS-06 | R-OPS-10 | clock at 18:00 Berlin on a Saturday; fake Telegram server | heartbeat job, then again | 1 `OPS-HEARTBEAT` event, 1 message; second run 0 events | job at 17:59 writes none |
| T-OPS-07 | R-OPS-13 | compose file | static check | only `127.0.0.1:8095:8095` published; `shared-db-net` `external: true`; no `postgres` service; no `/mnt/c`; no secret literal | published `8095:8095` fails |
| T-OPS-08 | R-OPS-11(a) | env without `TELEGRAM_BOT_TOKEN` | start | chain refuses to start; F-OPS-07 logged with the key name only | complete env starts |
| T-OPS-09 | R-OPS-14 | newest dump | restore into a scratch database | row counts of the 7 tables equal the source | n/a |

## 8. Config and limits [P2]

| Constant | Value | Unit | Owner |
|---|---|---|---|
| Slot | minute 05 every hour | clock | [DB14] |
| Post-close window | 30 | minutes | [DB14] |
| Heartbeat | 18:00 `Europe/Berlin`, daily | clock | [DB14] |
| `max_age_1h`, `max_age_1d` | to verify | duration | PRICE |
| Run lock | Postgres advisory lock on a fixed key derived from `ipos-alerts-run` (VERIFY) | key | OPS |

Deployment ([DB3], [DB4], [DB5], [DB6]):

| Item | Value |
|---|---|
| Compose project | `ipos-alerts` (`name:` in the compose file) |
| Services | `tickview` (R-LINES-20 to R-LINES-27), `ipos-watch` |
| `ipos-watch` image | built from this repo on Python 3.12; installs the `ipos` package, TA-Lib, `yfinance` and a Postgres driver at pinned versions; base image pinned by digest (digest: sample missing until the first build) |
| Networks | `ipos-watch`: project default network and `shared-db-net` (`external: true`, [C3 §2]); `tickview`: project default network only, so Postgres and OpenProject cannot reach its unauthenticated UI |
| Volumes | named `tickview-data`: read-write in `tickview`, read-only at `/tickview-data` in `ipos-watch`; no bind mount, no `/mnt/c` path |
| Bind addresses | `tickview` publishes `127.0.0.1:8095:8095`; `ipos-watch` publishes nothing |
| Env file | `ipos-alerts.env` outside the Git work tree, loaded with `env_file`; compose uses `${VAR:?required}` ([C3 table "Secrets"]) |
| Env keys (names) | `DB_HOST` (`postgres`), `DB_PORT`, `DB_DATABASE` (`priv_ipos_alerts`), `DB_USERNAME` (`priv_ipos_alerts_app`), `DB_PASSWORD`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (optional); key names follow `ki-basis/compose.shared-db.yaml:68-73` |
| Restart | `unless-stopped` for both ([C3 §1] convention for always-on services) |
| Logging | stdout and stderr only (R-OPS-12) |
| Backups | `docker exec -i ki-basis-shared-postgres pg_dump -U postgres -Fc priv_ipos_alerts > <dir>/priv_ipos_alerts-<date>.dump` (pattern of `leela-op178/backup-private-dbs.sh:10-18`); archive of the volume `ipos-alerts_tickview-data` with a throwaway container |

## 9. Platform notes [P2]

Aim: the move from WSL2 to Kubuntu changes the host and nothing else in the compose project.

| Item | WSL2 now | Kubuntu later | Change |
|---|---|---|---|
| Engine | WSL2-native `dockerd` ([C3 §1]) | Docker engine on the server | host install |
| `shared-db-net` and Postgres | exist | MUST exist first: `docker network create shared-db-net`, shared Postgres running ([C3 §7]) | host prerequisite, outside this project |
| Keep-alive | Windows `wsl-keepalive.vbs` holds the VM (`INFRASTRUCTURE.md:70`) | not needed | none in the project |
| Bind | `127.0.0.1:8095` | `127.0.0.1:8095`; owner reaches it by SSH port forward (owner confirms) | none in the project |
| Paths and volumes | named volumes on ext4 | named volumes | none |
| Time | UTC in storage; `Europe/Berlin` from the tz database in the image | same | none |
| Line endings | `.gitattributes` sets LF for text; `.sh` and Dockerfiles copied into the image MUST be LF | LF | none |
| Backup job | host timer inside the Ubuntu distro (`systemd=true`, [C3 §6]) | host systemd timer | same unit |
| Secrets | env file outside Git on the Windows-side path or WSL home | env file on the server | file path only |

## 10. Open items [P3]

- VERIFY: APScheduler (or an alternative) gives minute-05 cron, a time-zone-aware 18:00 job, and one worker without overlap inside a container.
- VERIFY: `exchange_calendars` installs on Python 3.12, covers `XNYS`, `XNAS`, `XETR`, and returns session open, close, early closes and the last session of a week.
- VERIFY: a Postgres session advisory lock is released when the connection dies.
- VERIFY: Docker restart behavior on WSL2 (`unless-stopped` containers after a Windows reboot or `wsl --shutdown`; [C3 §1] documents the keep-alive).
- VERIFY: a port published on `127.0.0.1` in WSL2 is reachable from the Windows browser ([C3 §5]: Hermes uses `127.0.0.1`, OpenProject's comment says WSL NAT needs `0.0.0.0`).
- VERIFY: a read-only mount of the volume lets `ipos-watch` read a WAL-mode SQLite file ([C2 §2] unverified).
- VERIFY: a file-level archive of the live volume gives a consistent TickView database.
- VERIFY: the TickView image builds headless (`nicegui[native]`, [C2 §1]) and binds inside the container ([C2 §6] NiceGUI default).
- OPEN: gap between [DB14] (runs only within 30 minutes after close) and [DB11] (RULES after close): a close at minute 06 to 34 has no slot inside the window. R-OPS-03(c) closes it; confirm. Owner: owner.
- OPEN: values of `max_age_1h`, `max_age_1d` (PRICE). Owner: PRICE.
- OPEN: backup frequency, retention, restore test and a visible failure signal (F-OPS-08). No scheduled backup of the shared cluster exists ([C3 §2]). Owner: owner.
- OPEN: repo location of the compose file, the Dockerfiles and the backup script ([C3] table "Compose placement"). Owner: owner.
- OPEN: `tickview` joins only the project network; [DB3] names `shared-db-net` for the project. Confirm. Owner: owner.
- OPEN: `ipos-watch` healthcheck definition, run time limit, resource limits, log rotation, role `CONNECTION LIMIT` (existing roles: 20 to 40, [C3 §2]). Owner: OPS.
- OPEN: `SYSTEM` dedupe is per UTC day ([event-store.md](event-store.md) section 10): a second `STALE` after a `FRESH` on the same day inserts nothing. Confirm or add the recovery count to `subject_id`. Owner: OPS.
- OPEN: `AGENTS.md` says "sovereign and local"; the server is a separate machine ([ASM §5]). Owner: owner.

## Traceability

[DB3] to [DB6], [DB11], [DB14]: [D0](../../research/2026-12-07-chart-level-alerting/findings/D0_spec_design_brief.md). [C2], [C3]: [C2_tickview_integration_surface.md](../../research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md), [C3_shared_infrastructure.md](../../research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md). [ASM]: [ASSUMPTIONS.md](../../research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md). [RPT §2(f), §8.2]: `deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md`.

## Failure guard

[P0] OPS MUST NOT let a dead, stuck or stale pipeline look quiet. Every run ends in one recorded state, every fault becomes a SYSTEM event, and a missing 18:00 heartbeat is the owner's alarm.


=============== FILE: 05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md ===============

---
okf_version: "0.2"
type: Register
id: IPOS-CHART-ALERTS-ASSUMPTIONS
title: "Chart-line alerts: owner decisions, verified facts, open assumptions"
status: current
as_of: 2026-12-09
tags: [ipos, chart-alerting, assumptions, current-truth]
---

# Chart-line alerts: what we decided, what we know, what we assume

This file is the current truth for the chart-line alert work. The critical path (`CRITICAL_PATH_CHART_ALERTS.md`) links here and holds no decisions of its own. Older files in this folder (research report, placement proposal, chat record) are history: where they disagree with this file, this file wins.

## 1. Owner decisions (owner chat, 2026-12-09)

| ID | Decision |
|---|---|
| D1 | Normal (linear) daily price charts only. No log scale anywhere. |
| D2 | No TradingView account and TradingView is not an option. It was only an example that line alerts are possible. This overrides the August plans that called TradingView an "existing paid asset" (`05_blueprint/research/2026-08-28-modular-rebuild/00_README.md:21`). |
| D3 | A line is one price per stock per day: a horizontal level, or a straight line through two (date, price) points. Any drawing tool is acceptable. |
| D4 | Check hourly to start, not every 10 minutes. Everything that fired in one hour goes out as one grouped Telegram message. |
| D5 | Final host: the Kubuntu server with Forgejo. Build host: see D9. |
| D6 | IPOS never buys or sells. Only the owner trades, by hand (also in `AGENTS.md`). |
| D7 | Chart lines first. Other signal types later, through the same message. |
| D8 | Prefer existing, working tools over code we write. Our own code only for verified gaps. |
| D9 | Build first on this PC inside the shared Docker environment in WSL2 (Hermes, shared Postgres, Valkey, OpenProject already run there). A server engineer moves it to the Kubuntu server later. The Kubuntu server is always on. |
| D10 | Prices also feed per-symbol playbook rule checks (MA200, RSI, swing breaks, trailing stops, volume) in the same digest. The 126 market-wide macro rules stay in the weekly IPOS report. |
| D11 | TickView is used as the drawing tool only. IPOS reads the drawn lines and checks them itself with its own hourly price download, so lines and playbook rules share one price source. Reasons: TickView keeps alert state in memory, ignores Yahoo outages, polls each symbol every 60 s and computes sloped lines in calendar time (`findings/C2_tickview_integration_surface.md`). |
| D12 | Telegram goes through IPOS's own sender (`ipos/export/telegram.py`, send only, no polling) with its own IPOS bot. The existing bot belongs to the community stack (`lika-community/.env`, community persona); the private Hermes token stays blank on purpose to avoid Telegram 409 polling conflicts (`apexai-os-meta/ki-basis/docs/DUAL_INSTANCE_RUNBOOK.md:473-479`, `BOT_WIRING_AND_PERSONA_HANDOVER.md:32`). A send-only bot cannot cause that conflict. |
| D13 | Before building: one master verification prompt for Gemini Deep Research, with the spec bundle attached. |
| D14 | The 2026-12-08 deep-research report is the "big Gemini research". |

## 2. Verified facts (with evidence)

| ID | Fact | Evidence |
|---|---|---|
| F1 | Free Yahoo data works for US and XETRA: 5 symbols (NVDA, SPY, SAP.DE, SIE.DE, ^GDAXI) in 1.7 s, no gaps, XETRA 20 min behind; daily history back to 2021. | Probe run 2026-12-09 11:19 UTC with yfinance 1.7.0 in the IPOS venv |
| F2 | No mature, maintained free tool does horizontal + sloped line alerts with Telegram and a grouped digest. Horizontal-only Telegram bots are common (about 10 found). | `findings/A1_oss_line_alert_tools.md` §1-2, `findings/A2_ai_skills_bots_services.md` §1 |
| F3 | Three young open-source apps do draw-a-line, server-side alert: TickView (Python, yfinance, Telegram, `.DE` in code, 4 stars, pushed 2026-12-07), TradedView (Node, Telegram, XETR to `.DE`, 0 stars), OpenTradeView (Docker, Feishu only). All interpolate by calendar time, not trading days. None groups messages. | `findings/A1_oss_line_alert_tools.md` §3; sources in `sources/web-2026-12-09/oss-tools/` |
| F4 | The earlier rejection of TickView ("-63% error") assumed a log-scale chart. On linear charts its line math is the right kind. | `deepresearch_report/...Pipeline.md` Layer 5 row TickView; D1 |
| F5 | The DIY pattern is small and public: a list of levels, a cron job polling yfinance, a Telegram send, saved state against repeats (e.g. aliraza948/stockwatch, stillrun-lab/pricepulse). A two-point line adds one interpolation formula. | `findings/A1_oss_line_alert_tools.md` §4 |
| F6 | Trading rules were extracted, partly: the playbook modules state exact per-symbol conditions in text (price vs MA200, weekly RSI > 70 Power Zone, swing-low break, REL_HILO and Donchian stops, volume confirmation). None of them is coded per symbol. The seminar rules contain nothing about support lines, trendlines or chart levels. | `findings/B2_playbook_conditions_and_critical_path_spec.md` Q1 |
| F7 | The 126 coded rules in `ipos/advisor/rule_engine.py` are weekly, market-wide macro rules, not per symbol, and the weekly pipeline does not call them. | `findings/B2_...` Q1; `PROJECT_STATE.md:10` |
| F8 | `ipos/indicators/technical_engine.py` computes SMA50/200, RSI14, ATR14, Stochastic and volume SMA20; only its test calls it. | `findings/B2_...` Q1 |
| F9 | No Telegram message has ever been sent from IPOS; `.env` has no Telegram keys. | `findings/B1_prior_research_and_gemini.md` 3e; `05_blueprint/specs/COMPONENT_LEDGER.md:22,40` |
| F10 | The special chart-scale fit was introduced by the assistant from label arithmetic on the NVDA screenshot, never by the owner. | `chat_record.md:113`; `findings/B1_...` 3c |
| F11 | Infrastructure docs for the shared Docker environment live in `apexai-os-meta/ki-basis/docs/` and are indexed in qmd collection `ki-basis-infra-docs` (created 2026-12-09, 72 files). | `qmd collection add` output 2026-12-09 |

## 3. Open assumptions (each with the test that settles it)

| ID | Assumption | Settled by |
|---|---|---|
| A1 | TickView runs in a container here and charts `.DE` symbols. | O2 trial: draw on NVDA, SAP.DE, ^GDAXI |
| A2 | TickView stores anchors snapped to real bars, so IPOS maps them exactly to a trading-day index and its line values match the drawn line. | O2 trial: IPOS line value vs chart on 3 dates, one after a weekend |
| A3 | Yahoo tolerates hourly polling of 40-50 symbols for weeks. | One real week on the server, counting failed fetches |
| A4 | The Kubuntu server can run the same Docker Compose project unchanged (owner confirmed it is always on). No migration notes exist yet (`findings/C3_shared_infrastructure.md` §7). | Server engineer runs the compose project there |
| A5 | The owner can create a Telegram bot and put its token in the env file. | Owner does it in critical-path step O1 |
| A7 | TickView's web UI has no login and binds to all interfaces by default, so it stays bound to 127.0.0.1 (`findings/C2_tickview_integration_surface.md` §6). | Gemini verification, then a check of the running container |
| A8 | IPOS can read TickView's SQLite file read-only from a second container while TickView writes to it. | Gemini verification, then the O2 trial |
| A9 | The spec bundle `05_blueprint/specs/chart-alerts/` is complete and correct enough to build from. | Gemini verification report |

## 4. Retired assumptions (do not reuse)

| Retired | Why |
|---|---|
| Log-scale lines and channels | D1; F10 |
| TradingView alerts, Pine indicator, TradingView webhooks | D2 |
| 10-minute polling, Windows Task Scheduler | D4, D5 |
| Script-proposed lines with weekly approval as the main route | D8: no tool proves suggested lines match the owner's; parked |
| TickView's own alert engine and Telegram sender | D11 |
| Hermes as Telegram sender for this pipeline (for now) | D12 |
| TickView rejected for wrong log-scale math | F4 |

## 5. Open conflicts

- `PROPOSAL_PLACEMENT_IN_CRITICAL_PATHS.md` and the research report still describe log-scale channels, TradingView options and 10-minute polling. They stay as history; this file overrides them.


=============== FILE: 05_blueprint/research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md ===============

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


=============== FILE: 05_blueprint/research/2026-12-07-chart-level-alerting/findings/C3_shared_infrastructure.md ===============

# C3 - Shared infrastructure facts for the IPOS alert pipeline (read-only research, 2026-12-09)

Scope: facts only. Evidence is a file:line or a command run on 2026-12-09 against the live engine. Nothing was started, stopped, created or modified. No secret values were read or printed; env items are key NAMES only.

Paths are written `<repo>/<path>` under `C:\GitDev\`. `WSL` means `wsl -d Ubuntu -- ...`.

Limits of this research (stated up front):
- A root-level read of `/root/.hermes` (Hermes state and `.env`) was attempted with `wsl -u root` and was denied by the permission layer. It was not retried. Hermes' live config, live version and live Telegram state are therefore NOT verified live; Section 3 says what that means.
- `docker exec` (psql, hermes CLI, valkey-cli) was not used. The live list of Postgres databases/roles is therefore taken from scripts and docs, not from the live cluster.

---

## 1. Where the environment is defined

One WSL2-native Docker engine ("Apex"), Ubuntu distro, Docker 29.1.3, Compose 2.40.3 (WSL: `docker --version`, `docker compose version`; `apexai-os-meta/ki-basis/docs/INFRASTRUCTURE.md:23`). There is no single compose file: four compose projects on one engine (`INFRASTRUCTURE.md:25-32`).

Live check: `WSL docker compose ls`

| Compose project | Compose file (live) | State on 2026-12-09 |
|---|---|---|
| `ki-basis-infra` | `/mnt/c/GitDev/ki-basis-shared/compose.yaml` | running(1) |
| `ki-basis` | `/mnt/c/GitDev/apexai-os-meta/ki-basis/compose.shared-db.yaml` | running(2) |
| `leela-op178` | `/mnt/c/GitDev/leela-op178/compose.shared-db.yaml` | running(1) |
| `community` | `lika-community/compose.wsl.yaml` (`INFRASTRUCTURE.md:30`) | not listed by `compose ls` (all containers Exited) |

Authority order: live system > `INFRASTRUCTURE.md` > ADR-002 > older docs (`INFRASTRUCTURE.md:11`). Older `apexai-os-meta/ki-basis/STACK_ARCHITECTURE.md` is bannered SUPERSEDED (`STACK_ARCHITECTURE.md:3`).

### Running services (command: `WSL docker ps`, `docker inspect` via a small python script; env values never printed)

| Service / container | Image and pin | Networks (live IP) | Host ports | Volumes / mounts | Restart | Healthcheck | Env key NAMES |
|---|---|---|---|---|---|---|---|
| `ki-basis-shared-postgres` (project `ki-basis-infra`) | `pgvector/pgvector:pg16` (floating tag, `ki-basis-shared/compose.yaml:8`); live PG_VERSION 16.15 | `shared-db-net` 172.20.0.2, DNS aliases `postgres`, `ki-basis-shared-postgres` | none (`compose.yaml:3`) | named volume `ki-basis-infra_shared_pgdata` -> `/var/lib/postgresql/data` | `unless-stopped` (`compose.yaml:21`) | `pg_isready -U postgres`, 10s/5s/10 (`compose.yaml:22-26`) | `POSTGRES_PASSWORD` (from compose `${POSTGRES_SUPER_PW}`, `compose.yaml:11`) |
| `ki-basis-valkey` (project `ki-basis`) | `valkey/valkey@sha256:f110e5df...` (digest pin, `ki-basis/compose.shared-db.yaml:40`); live VALKEY_VERSION 8.0.11 | `ki-basis-net` 172.18.0.2, aliases `ki-basis-valkey`, `valkey` | none | named volume `ki-basis-valkey-data` -> `/data` | `unless-stopped` (`:42`) | `valkey-cli ping` (`:46-51`) | none set by compose; command `valkey-server --save 60 1 --loglevel notice` (`:43`), no `--requirepass` in the command |
| `ki-basis-hermes` (project `ki-basis`) | `nousresearch/hermes-agent@sha256:09d743f5...` (digest pin, `:139`); image tag `:latest`, created 2026-08-26, revision label `dcfdc8de` (`docker image inspect`) | `ki-basis-net` 172.18.0.4, aliases `ki-basis-hermes`, `hermes` | `127.0.0.1:8642->8642` (API), `127.0.0.1:9119->9119` (dashboard) (`:143-145`) | bind `/root/.hermes -> /opt/data`, bind `/root/workspaces -> /root/workspaces` (`:173-174`) | `unless-stopped` (`:141`) | none | `HERMES_DASHBOARD, HERMES_GATEWAY_EXTERNAL_SUPERVISOR, HERMES_GATEWAY_BOOTSTRAP_STATE, HERMES_DASHBOARD_BASIC_AUTH_USERNAME, HERMES_DASHBOARD_BASIC_AUTH_PASSWORD, HERMES_HOME, HERMES_WRITE_SAFE_ROOT, HERMES_DISABLE_LAZY_INSTALLS, HERMES_LAZY_INSTALL_TARGET, API_SERVER_ENABLED, API_SERVER_HOST, API_SERVER_KEY, FIREFLY_API_URL, PAPERLESS_API_URL, OPENPROJECT_API_URL, OPENPROJECT_KEY` (live `docker inspect`, matches `:147-166`). No `TELEGRAM_*` key exists in the container env. |
| `leela-op178-openproject` (project `leela-op178`) | `openproject/openproject:17.8.0` (`leela-op178/compose.shared-db.yaml:13`) | `ki-basis-net` 172.18.0.3, `leela-op178_default` 172.19.0.2, `shared-db-net` 172.20.0.3; aliases `leela-op178-openproject`, `leela-openproject` | `0.0.0.0:8083->80` (`:38`; comment `:35-37` says all-interface bind is needed for WSL NAT forwarding, Windows firewall enforces loopback-only) | volumes `leela-op178_pgdata`, `leela-op178_assets`, bind `disable-hocuspocus.sh` | `unless-stopped` (`:39`) | none; `mem_limit 1536M` (`:29`) | `OPENPROJECT_HOST__NAME, OPENPROJECT_HTTPS, OPENPROJECT_DEFAULT__LANGUAGE, OPENPROJECT_WEB_WORKERS, OPENPROJECT_BACKGROUND_WORKERS, OPENPROJECT_WEB__MAX__THREADS, OPENPROJECT_GOOD__JOB__MAX__THREADS, OPENPROJECT_COLLABORATIVE__EDITING__HOCUSPOCUS__URL, MALLOC_*, USE_JEMALLOC, SECRET_KEY_BASE, DATABASE_URL` |

Stopped containers present (command: `WSL docker ps -a`): private `ki-basis-paperless`, `ki-basis-firefly`, `ki-basis-nginx`, `ki-basis-tika`, `ki-basis-gotenberg`, `ki-basis-stirling-pdf`, `ki-basis-firefly-cron`; all `community-*` (hermes, nginx, paperless, firefly, valkey, openproject); old `ki-basis-postgres`, `hermes-*`. They are on-demand (`restart: "no"`, `ki-basis/compose.shared-db.yaml:58,83,121`; `INFRASTRUCTURE.md:85,91`). No container named karakeep, activepieces, caddy or forgejo exists (command: `WSL docker ps -a --format '{{.Names}}' | grep -i -E 'karakeep|activepieces|caddy|forgejo'` -> no output).

Env files (key NAMES only):
- `ki-basis-shared/.env`: `POSTGRES_SUPER_PW, COMM_OPENPROJECT_PW, COMM_FIREFLY_PW, COMM_PAPERLESS_PW, PRIV_FIREFLY_PW, PRIV_PAPERLESS_PW, PRIV_OPENPROJECT_PW` (command: `sed 's/=.*//' .env`).
- `apexai-os-meta/ki-basis/.env.shared-db`: `FIREFLY_APP_KEY, FIREFLY_HOST_PORT, FIREFLY_DB_NAME, FIREFLY_DB_USER, FIREFLY_DB_PASSWORD, PAPERLESS_ADMIN_USER, PAPERLESS_ADMIN_PASSWORD, PAPERLESS_API_TOKEN, PAPERLESS_SECRET_KEY, PAPERLESS_HOST_PORT, PAPERLESS_DB_NAME, PAPERLESS_DB_USER, PAPERLESS_DB_PASSWORD, OPENPROJECT_SECRET_KEY_BASE, OPENPROJECT_HOST_PORT, OPENPROJECT_DB_NAME, OPENPROJECT_DB_USER, OPENPROJECT_DB_PASSWORD, NGINX_HOST_PORT, HERMES_API_SERVER_KEY, HERMES_DASHBOARD_BASIC_AUTH_USERNAME, HERMES_DASHBOARD_BASIC_AUTH_PASSWORD, HERMES_GATEWAY_HOST_PORT, HERMES_DASHBOARD_HOST_PORT, TELEGRAM_BOT_TOKEN (present, EMPTY at `.env.shared-db:33`), KI_NETWORK_NAME, OPENPROJECT_API_KEY, FIREFLY_CRON_TOKEN, STIRLING_ADMIN_PASSWORD`.
- `leela-op178/.env.shared-db` (73 bytes) holds `OPENPROJECT_DB_PASSWORD` per `compose.shared-db.yaml:28`.

Observation (not acted on): `leela-op178/compose.shared-db.yaml:24` contains a literal `SECRET_KEY_BASE` value in the checked-in compose file (value not repeated here). The shared-postgres setup docs state secrets live in `.env` files, never in compose (`INFRASTRUCTURE.md:73`).

Lifecycle and operating rules (`INFRASTRUCTURE.md`):
- Always-on: shared Postgres, Hermes, Valkey, OpenProject (`:29-32`, `:83-84`). On-demand: Paperless, Firefly, Nginx, community stack (`:85,91`).
- Postgres must run before any stack that joins `shared-db-net` (`:138`). Start commands at `:131-135`.
- Never `docker compose down -v` (`:139`). Legacy start/stop scripts are fail-closed (`exit 2`) (`:139`).
- WSL idle-sleep is prevented by a Windows startup `wsl-keepalive.vbs` holding a `wsl.exe` session (`:70`); owner reports this is the `sleep infinity` keepalive. WSL memory cap 16 GB, swap 4 GB in `C:\Users\gehma\.wslconfig`; changing it needs `wsl --shutdown`, which stops all stacks (`:69`). Live: 15993 MB total, 2303 MB used (command: `WSL free -m`).
- Compose files and several scripts reference `/mnt/c/GitDev/...` (e.g. `ki-basis-shared/setup-roles.sh:6`, `ki-basis/compose.shared-db.yaml:125` relative bind).

---

## 2. Shared Postgres conventions

Facts:
- Cluster: `pgvector/pgvector:pg16`, live version 16.15 (command: `docker inspect ... Env` filtered to `PG_VERSION`; image tag `ki-basis-shared/compose.yaml:8`). `max_connections=200`, `shared_buffers=1GB`, `effective_cache_size=3GB`, `maintenance_work_mem=512MB` (`compose.yaml:12-17`).
- Reachability: internal only on external bridge `shared-db-net`, DNS name `postgres:5432`, no host port (`compose.yaml:1-4`; `INFRASTRUCTURE.md:73`; live alias `postgres` on `shared-db-net`, command `docker inspect`). A client must be attached to `shared-db-net`. `shared-db-net` is `external: true`, created once with `docker network create shared-db-net` (`compose.yaml:4,27-29`; `INFRASTRUCTURE.md:76`). Existing consumers declare it as `external: true` (`ki-basis/compose.shared-db.yaml:22-23`, `leela-op178/compose.shared-db.yaml:46-47`).
- Per-app provisioning pattern (manual, by superuser, via `docker exec -i ki-basis-shared-postgres psql -U postgres`):
  - Role `<tenant>_<app>_app` LOGIN with a hex password and a `CONNECTION LIMIT` (firefly 20, paperless 30, openproject 40); database `<tenant>_<app>` owned by that role; `REVOKE CONNECT ON DATABASE ... FROM PUBLIC`; `GRANT CONNECT ... TO <role>` (`ki-basis-shared/setup-roles.sh:9-21` for `comm_*`; `leela-op178/setup-priv-roles.sh:27-40` for `priv_*`).
  - Tenant prefixes are `priv_` (private) and `comm_` (community) (`INFRASTRUCTURE.md:24,74`). Live DB list is taken from these docs: `priv_firefly|openproject|paperless`, `comm_firefly|openproject|paperless` (`INFRASTRUCTURE.md:74`). Not re-queried live.
  - Passwords are generated with `openssl rand -hex 24`, appended to `ki-basis-shared/.env` as `PRIV_<APP>_PW`, never echoed (`setup-priv-roles.sh:15-25`); the script aborts if `PRIV_FIREFLY_PW` already exists (`:10-13`). It is hard-coded to three apps; a new app needs a new, edited block or a one-off SQL run.
  - Cross-tenant isolation verified live per `INFRASTRUCTURE.md:75` (2026-10-08 health test, GREEN, `:12`).
  - App connection strings: `DB_HOST: postgres`, `DB_PORT: 5432`, `DB_DATABASE`, `DB_USERNAME`, `DB_PASSWORD` (Firefly, `ki-basis/compose.shared-db.yaml:68-73`); `DATABASE_URL: postgres://<role>:<pw>@postgres:5432/<db>` (`leela-op178/compose.shared-db.yaml:28`).
- No init scripts: compose mounts only the data volume (`compose.yaml:18-19`); there is no `docker-entrypoint-initdb.d` mount.
- Backups: no scheduled backup of the shared cluster was found.
  - One-off pre-migration dumps from 2026-09-26: `leela-op178/backups/community-2026-09-26/` and `private-2026-09-26/` (`pg_dump -Fc` + `pg_dumpall --globals-only`, `leela-op178/backup-private-dbs.sh:10-18`). These dumped the OLD `ki-basis-postgres`, not the shared cluster.
  - `ki-basis/scripts/backup-stack.sh` and `lika-community/scripts/backup-stack.sh` dump from `${project_name}-postgres` containers (`lika-community/scripts/backup-stack.sh:98,125,130`), i.e. the pre-consolidation layout.
  - Commands run: `WSL systemctl list-timers` (only `dpkg-db-backup`, `apt-daily-upgrade`), `WSL crontab -l` ("no crontab for gehma"). No pg backup timer or cron found in the WSL user context; a root crontab was not checked.

Open: no documented backup/restore for the shared cluster; a new DB would be uncovered unless added.

Capacity note: sum of role connection limits for six existing roles = 20+30+40 per tenant x 2 = 180 of `max_connections=200`; documented live usage <= 18% (`INFRASTRUCTURE.md:75`). Role limits are caps, not reservations.

---

## 3. Hermes Agent as deployed and documented locally

### 3.1 Version
- Container: image `nousresearch/hermes-agent:latest`, created 2026-08-26, git revision label `dcfdc8deec3c5918fc55be8807cb7e307417f91e` (command: `docker image inspect <digest>`). The in-container CLI version was not queried.
- IPOS M01 evidence: Hermes Agent v0.20.5 (2026.8.19), upstream 1bbb6e5b, local 0159b51f, at `/usr/local/bin/hermes` on WSL2 Ubuntu, provider `opencode-free`, model `muse-spark-1.2-contributor-free`, profile dir `/root/.hermes/profiles/investment` (`05_blueprint/research/2026-08-28-modular-rebuild/implementation-runs/M01/TARGET_PROOF.md:5,13-18`). This is a native install from before the 2026-09-26 consolidation; it is not shown to be identical to the container image (revision labels differ: `0159b51f`/`1bbb6e5b` vs `dcfdc8de`). Unverified whether they are the same build.
- Container state dir is `/root/.hermes` (bind -> `/opt/data`, `ki-basis/compose.shared-db.yaml:173`); M01 profile dir is under the same `/root/.hermes` path, so the profile is plausibly visible to the container. Inference, not verified.

### 3.2 Telegram gateway: configured or not
- Container env has NO `TELEGRAM_*` key (live `docker inspect` env key names, Section 1).
- Compose passes no Telegram variable to private Hermes (`ki-basis/compose.shared-db.yaml:146-166`); `.env.shared-db` has key `TELEGRAM_BOT_TOKEN` present but empty (`.env.shared-db:33`).
- Empty by design: "Leave `TELEGRAM_BOT_TOKEN` blank in `.env.private`. The Private stack Hermes operates strictly via loopback REST API (`http://127.0.0.1:8642`)" to avoid Telegram 409 conflicts with the community bot (`ki-basis/docs/DUAL_INSTANCE_RUNBOOK.md:477-479`).
- The community Hermes (stopped) holds the real bot `@LikasSlave_bot` for the Lika community group (`ki-basis/docs/BOT_WIRING_AND_PERSONA_HANDOVER.md:30-32,127-131`; `lika-community/compose.wsl.yaml:177-180`). It is a different tenant and project; two instances polling the same token cause a 409 (`DUAL_INSTANCE_RUNBOOK.md:473-479`).
- IPOS M02 (Telegram + webhooks) status: "BLOCKED (OPERATOR)" - needs bot token from `@BotFather`, private group ID with topics, operator ID allowlist (`HANDOVER_OPERATIONAL_LAYER.md:53,85`; module plan `M02_HERMES_TELEGRAM_WEBHOOKS.yaml:4` status PLANNED, `:12-16` steps). Dated 2026-09-07.
- IPOS `.env` holds only `WEBDE_USERNAME`, `WEBDE_PASSWORD` (command: `sed 's/=.*//' Investment/.env`); no `TELEGRAM_*` key.
- IPOS already has its own direct Bot API sender: `Investment/ipos/export/telegram.py` posts via `requests` to `https://api.telegram.org` (`telegram.py:30`) and reads `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID` (`telegram.py:224-226`). It sends the weekly report; it does not use Hermes.
- Not verified live: Hermes loads its own persisted `/opt/data/.env` with override (`ki-basis/scripts/invoke-hermes.ps1:12-15,68-72`), which could contain a token that the container env does not show. Reading that file was denied.

**Can Hermes send a Telegram message today? No evidence that it can.** The private Hermes has an empty token by documented design, M02 is blocked on operator credentials, and the IPOS `.env` has no Telegram key. Caveat: `/root/.hermes/.env` was not readable by this agent; one non-secret check by the owner (key names only) would settle it.

### 3.3 Webhook intake
- Planned, not evidenced as deployed. M02-S04 "Configure Hermes webhook route with current supported authentication/HMAC mechanism" (`M02_HERMES_TELEGRAM_WEBHOOKS.yaml:15`); negative test M02-T04 for unsigned requests (`:21`). Intended chain: TradingView/Activepieces -> HMAC-signed -> Hermes webhook route (`04_TRADINGVIEW_INTEGRATION.md:35-52`).
- The deployed Hermes exposes only the API server on 8642 and the dashboard on 9119 (`compose.shared-db.yaml:143-145`). No webhook route, path or secret name was found in compose, env key names, or docs. M19 fault F07 ("invalid Hermes webhook signature -> rejected") is a plan, not a result (`M19_END_TO_END_ACCEPTANCE.yaml:44`).
- No edge or public HTTPS ingress exists (Section 5), so external webhook delivery to Hermes is not possible today.

### 3.4 Cron / no-agent scheduled jobs
- Documented in provenance as an upstream Hermes feature: "Fresh-session scheduled jobs are supported. No-agent script mode runs without LLM/provider involvement, delivers stdout, stays silent on empty stdout, and alerts on non-zero exit/timeout" (`05_blueprint/research/2026-08-28-modular-rebuild/implementation-plans/04_RESEARCH_PROVENANCE.yaml:10-14`, source official Hermes docs, `verify_before_execution: true`). M16 plans to use it, falling back to the OS scheduler "if current docs support command/no-agent jobs; otherwise" (`M16_LOCAL_TECHNICAL_WATCHDOG.yaml:11-13`).
- No deployed cron job was found in local docs or compose. Not checked live (`hermes cron list` needs exec).
- Delivery of cron stdout still depends on a configured Telegram (or other) channel (see 3.2).

### 3.5 How a script could hand Hermes a message
- Only documented, in-use path: HTTP `POST http://127.0.0.1:8642/v1/chat/completions` with header `Authorization: Bearer <API_SERVER_KEY>`, JSON `{"model":"hermes-agent","messages":[{"role":"user","content":"..."}],"stream":false}` (`ki-basis/scripts/invoke-hermes.ps1:7,45-46,100-130`). The key is the env var `API_SERVER_KEY` in the container, sourced from `HERMES_API_SERVER_KEY` in `.env.shared-db` (`compose.shared-db.yaml:158`).
- That call creates an LLM chat turn. It is not a "send this text to Telegram verbatim" call; delivery to Telegram would depend on the agent and a configured gateway.
- From another container the same endpoint is reachable as `http://ki-basis-hermes:8642` only if that container joins `ki-basis-net`; `API_SERVER_HOST=0.0.0.0` (`compose.shared-db.yaml:157`). From the WSL host it is `127.0.0.1:8642`.
- Planned alternatives (not deployed): authenticated webhook route (3.3), no-agent cron stdout delivery (3.4).
- IPOS rule: "Code computes everything numeric; the LLM only narrates" (`Investment/AGENTS.md`, Invariants). Routing alert text through an LLM chat turn conflicts with a verbatim digest.

### 3.6 IPOS evidence of M01 PASS
- Run report: M01 status PASS, executed 2026-08-31, all four tests PASS (`implementation-runs/M01/RUN_REPORT.md:6-23`).
- Commit: `3b70a1c feat(M01): verify and establish Hermes baseline and Investment execution profile`, 2026-08-31 (command: `git log -1 3b70a1c`).
- Operational handover calls it "PASS & COMMITTED: 3b70a1c" (`HANDOVER_OPERATIONAL_LAYER.md:38`).
- Conflict: `Investment/HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:158` says M01 is "MAKER COMPLETE / CHECKER PENDING", and the four-eyes rule says PASS needs an independent audit (`:167-169`). No checker report was found (search: `qmd search "M01 Hermes PASS"`, grep for `M01` across the repo outside `.venv`/`Sources`). So M01 is maker-claimed PASS, not checker-verified.
- M01 scope did not include Telegram: M01 tests are chat, scope, negative broker-order, MCP catalog (`M01_HERMES_BASELINE.yaml:31-34`).
- The same infrastructure handover states: "IPOS ... has zero functional dependency on always-on container daemons, Redis/Valkey queues, or web microservices" and "Hermes is not an always-on web daemon. It is invoked via simple CLI command" (`HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:32,130`). That text predates the later consolidation and conflicts with the later M01-M07 plan; AGENTS.md remains the invariant source.

---

## 4. Valkey

- Instance: `ki-basis-valkey`, Valkey 8.0.11, on `ki-basis-net` only (not on `shared-db-net`), no host port, volume `ki-basis-valkey-data`, `--save 60 1` persistence (live `docker inspect`; `ki-basis/compose.shared-db.yaml:39-53`).
- Consumer: Paperless via `PAPERLESS_REDIS: redis://valkey:6379` (`compose.shared-db.yaml:87`). Paperless is stopped by default; Valkey runs always (`INFRASTRUCTURE.md:84`).
- Documented role: "Paperless queue/cache dependency", host surface none, "internal only" (`ki-basis/AGENT-OPERATING-CONTEXT.md:85`). Must stay unexposed to the Windows host (`:94`). Community stack has its own Valkey (`community-valkey`, stopped).
- No convention found that forbids another service using it, and none that permits it. No ACL/password: the command line has no `--requirepass` (`compose.shared-db.yaml:43`); no key-prefix or DB-number convention was found in compose or docs.
- Network reachability: a service joining only `shared-db-net` cannot reach Valkey; it would also need `ki-basis-net`.
- IPOS handover text says IPOS has zero dependency on Valkey queues (`HANDOVER_INFRASTRUCTURE_ARCHITECTURE.okf.md:32`).

---

## 5. Network and edge

Networks (command: `WSL docker network ls`, `docker network inspect`):

| Network | Subnet | Members now | Owner / declared |
|---|---|---|---|
| `shared-db-net` | 172.20.0.0/16 | `ki-basis-shared-postgres`, `leela-op178-openproject` | external, created manually, owned by no compose project (`INFRASTRUCTURE.md:76`) |
| `ki-basis-net` | 172.18.0.0/16 | `ki-basis-valkey`, `ki-basis-hermes`, `leela-op178-openproject` | project `ki-basis` (`compose.shared-db.yaml:19-21`); `leela-op178` attaches it as external so Hermes can reach OpenProject (`leela-op178/compose.shared-db.yaml:48-52`) |
| `leela-op178_default` | 172.19.0.0/16 | `leela-op178-openproject` | project default |
| `community_internal` | 172.21.0.0/16 | none (community stopped) | community project |

All are Docker-assigned bridge subnets; no custom IPAM in the files read. `AGENTS.md:38` says do not invent artificial subnets or duplicate DB containers.

Port binding:
- Hermes API and dashboard: `127.0.0.1` only (`compose.shared-db.yaml:144-145`).
- Firefly 8086, Paperless 8010, Nginx 8084: `127.0.0.1` (`:60,85,123`), stopped.
- OpenProject: `0.0.0.0:8083` (`leela-op178/compose.shared-db.yaml:38`), with a comment that Hyper-V firewall default-deny inbound limits access to the Windows host (`:35-37`). On a Linux server there is no Hyper-V firewall; this bind would be LAN-reachable.
- Postgres and Valkey: no host port (`INFRASTRUCTURE.md:73,6`; `AGENT-OPERATING-CONTEXT.md:94`).
- Port table: `INFRASTRUCTURE.md:117-125`. Free in that table: 8087 and up not listed; community uses 908x/9642/9219.

Edge gateway:
- None running. `ki-basis-nginx` exists but is stopped (`restart: "no"`), `127.0.0.1:8084`, a "local health/entry surface ... not the product-control bus" (`AGENT-OPERATING-CONTEXT.md:89`; `depends_on` firefly and paperless, `compose.shared-db.yaml:124-128`).
- Planned: M03 "Minimal public ingress" - reuse an existing HTTPS edge, else minimal Caddy, no Kubernetes, no second proxy stack (`M03_PUBLIC_INGRESS.yaml:11-12`); status "DECISION GATE" Cloudflare Tunnel vs Caddy (`HANDOVER_OPERATIONAL_LAYER.md:54`). The Investment AGENTS.md requires a single Edge Gateway (Nginx/Caddy) for Karakeep and Activepieces. Neither Karakeep nor Activepieces nor Caddy is deployed (Section 1 command).
- Compose containers for this alert pipeline would need no inbound edge: TickView, fetch, evaluator, store and the Telegram call are all outbound/local.

---

## 6. Python on WSL2 Ubuntu

Commands: `WSL cat /etc/os-release`, `python3 --version`, `ls`, `uv --version`, `uv python list --only-installed`, `mount`.
- Ubuntu 26.04 LTS "Resolute Raccoon", kernel 6.18.33.2-microsoft-standard-WSL2, `systemd=true` in `/etc/wsl.conf`, systemd state `running`. User `gehma` (uid 1000) is in group `docker`, so `docker` works without root. 8 CPUs, 15993 MB RAM, root filesystem `/dev/sdd` 1007G with 871G free.
- `python3` = 3.14.4 at `/usr/bin/python3`. `python3 -m pip` fails ("No module named pip"); `import ensurepip` fails (system `python3-venv` pieces absent), so `python3 -m venv` would produce no pip. `pip3` is not on PATH.
- `uv` 0.12.18 at `~/.local/bin/uv`, with uv-managed CPython 3.12.14 installed (`uv python list --only-installed`). This is the working route to a venv.
- `/mnt/c/GitDev/Investment` is reachable from WSL (`drwxrwxrwx`, 9p drvfs mount `C:\ on /mnt/c type 9p rw`).
- The repo `.venv` is a Windows venv: `Investment/.venv/pyvenv.cfg` has `home = C:\Users\gehma\AppData\Local\Microsoft\WindowsApps\...Python.3.12` (3.12.10), directories `Lib`, `Scripts`. It cannot run under WSL. Its site-packages include yfinance 1.7.0, pandas, numpy, requests; no psycopg (command: `ls .venv/Lib/site-packages | grep -i ...`).
- WSL-side venv: only one found under `~` (maxdepth 4): `/home/gehma/ipos-media/e05-20260923-230911/.venv` (a media experiment, not IPOS). No IPOS venv exists in WSL for user `gehma`. `/root/workspaces/Investment` (the Hermes checkout) is root-owned and was not readable by `gehma`.
- Project requirement: `requires-python >= 3.11` (`Investment/pyproject.toml:6`), so both 3.12.14 (uv) and 3.14.4 (system) satisfy it; compatibility of the pinned packages with 3.14 was not tested.
- File-system note: docs call for eliminating 9P cross-filesystem I/O for services (`qmd` 06 index, "strict elimination of 9P cross-filesystem..."; `INFRASTRUCTURE.md:87,96` use ext4 for Hermes state). Code and any SQLite file for a new service would sit on ext4 under `/home/gehma` rather than `/mnt/c` to follow that. Inference from the docs, not a stated rule for new services.

---

## 7. Kubuntu target

- No document in `ki-basis-shared`, `apexai-os-meta/ki-basis`, `leela-op178`, `lika-community` or `Leela-Cloud-2026` mentions Kubuntu (command: `grep -rIl -i 'kubuntu\|ubuntu server'` over those repos -> no hits in the infra repos). No migration, deployment or "same compose" note exists.
- Kubuntu appears only in:
  - MasterOfArts data-protection run files: M09 "Kubuntu/Forgejo" maintenance row (`MasterOfArts/Business/Legal/datenschutz-betrieb-gesamt/_raw/lieferung-datenschutz-betrieb-run-2026-11-29/automatisierung.md:9`), status "Konzept, nicht installiert" (`:2`); hardening checklist asks to establish location, host, access, mirror, installed version (`betrieb/haertungs-checkliste.md:4`); decision DB-24 "Kubuntu und Forgejo" (`ergebnis-fragen.md:281`, per `findings/B1_prior_research_and_gemini.md:79` verdict AUSSTEHEND). None of these mention Docker, compose, Postgres or IPOS (`grep` for docker/compose in `automatisierung.md` -> no hit).
  - IPOS chart-alert decisions: D5 "Runs on the Kubuntu server with Forgejo" (`ASSUMPTIONS.md:23`), A4 "Kubuntu server is always on and can run a Python or Docker service ... location 'offen'" (`ASSUMPTIONS.md:50`).
- Portability facts from the compose files: external network must be created first (`ki-basis-shared/compose.yaml:4`); Windows-path coupling (`setup-roles.sh:6`, `/mnt/c/GitDev/...` compose working dirs); pinned by digest: valkey, hermes, nginx, firefly, paperless; floating: `pgvector/pgvector:pg16` (`compose.yaml:8`); pinned by tag: `openproject/openproject:17.8.0`. Hermes state is host bind `/root/.hermes` and `/root/workspaces` (`compose.shared-db.yaml:173-174`), not named volumes.

---

## How a new IPOS service joins

| Item | Convention (what exists today) | Evidence | Open question |
|---|---|---|---|
| Compose placement | Each app group is its own compose project on the one engine; existing projects live in separate repos. No single compose file for the whole environment. | `INFRASTRUCTURE.md:25-32`; `docker compose ls` | Where does an IPOS compose project live (new project in `Investment/`, or in `ki-basis-shared`), and who owns it on the Kubuntu server? |
| Postgres database | Superuser-run SQL: role `<tenant>_<app>_app` (LOGIN, connection limit), database `<tenant>_<app>` owned by it, `REVOKE CONNECT ... FROM PUBLIC`, `GRANT CONNECT` to the role; password hex in `ki-basis-shared/.env`. No init-script mount. | `setup-roles.sh:9-21`; `setup-priv-roles.sh:27-40`; `ki-basis-shared/compose.yaml:18-19` | Name? `priv_ipos_alerts` / `priv_ipos_alerts_app` is an inference from the prefix pattern. Does IPOS count as `priv`? Does the event store go in Postgres or stay SQLite on ext4? |
| Postgres connection | Join external `shared-db-net`; connect to `postgres:5432` (PG 16.15, pgvector image). | `compose.yaml:1-4`; live alias `postgres` | psycopg is not in the Windows venv; client driver to add. |
| Network | Declare `shared-db-net` external for DB access; no new subnets/networks (AGENTS.md:38). `ki-basis-net` only if the service must reach Hermes or Valkey. | `ki-basis/compose.shared-db.yaml:18-23`; `leela-op178/compose.shared-db.yaml:44-52` | Is a service that only needs Postgres and outbound internet allowed to stay on `shared-db-net` alone? |
| Host ports | Web-facing ports bind `127.0.0.1`; Postgres and Valkey have none; OpenProject is the `0.0.0.0` exception due to WSL NAT. | `compose.shared-db.yaml:60,85,123,144-145`; `leela-op178/compose.shared-db.yaml:35-38` | TickView UI port and bind address (loopback plus SSH tunnel on Kubuntu?). Needed port is not yet chosen; free range is not documented. |
| Edge/ingress | None running. M03 (Caddy vs Cloudflare Tunnel) undecided; nothing in this pipeline needs inbound. | `M03_PUBLIC_INGRESS.yaml:11-12`; `HANDOVER_OPERATIONAL_LAYER.md:54`; `docker ps -a` | Is TickView's UI exposed beyond localhost at all? TickView login/network exposure review is A7 in `ASSUMPTIONS.md`. |
| Restart/health | Always-on services use `restart: unless-stopped` with healthcheck; on-demand ones use `restart: "no"`. | `INFRASTRUCTURE.md:83-85`; `compose.yaml:21-26` | Should the alert pipeline be always-on (needs hourly market-hours checks) or on-demand? |
| Image pinning | Digest pin for most images, tag pin for OpenProject, floating `pg16`. | `ki-basis/compose.shared-db.yaml:40,56,81,119,139`; `leela-op178/compose.shared-db.yaml:13` | Pin TickView and the IPOS image by digest. |
| Secrets | `.env` files local only; compose uses `${VAR:?required}`; no secret values in compose (one counter-example, `leela-op178/compose.shared-db.yaml:24`). | `ki-basis/compose.shared-db.yaml:62,73,93`; `INFRASTRUCTURE.md:73` | Where will `TELEGRAM_BOT_TOKEN` live: `Investment/.env` (not present today) or a new `.env.ipos-alerts`? |
| Telegram send | Private Hermes has no token (empty by design); IPOS has a direct Bot API sender `ipos/export/telegram.py` using `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, `TELEGRAM_THREAD_ID`; M02 blocked on operator credentials. | `DUAL_INSTANCE_RUNBOOK.md:477-479`; `telegram.py:224-226`; `HANDOVER_OPERATIONAL_LAYER.md:53` | Owner creates a bot token and chat/group ID. Use Bot API directly, or Hermes after M02? Do not reuse the `@LikasSlave_bot` community token (different tenant, 409 conflict). |
| Hermes handoff | Only in-use path: `POST /v1/chat/completions` with Bearer `API_SERVER_KEY` on `ki-basis-net:8642`. Webhook route and no-agent cron are planned, not deployed. | `invoke-hermes.ps1:100-130`; `M02_HERMES_TELEGRAM_WEBHOOKS.yaml:15`; `04_RESEARCH_PROVENANCE.yaml:10-14` | Is an LLM chat turn acceptable for a verbatim alert, or should alerts bypass Hermes? Live Hermes config unverified (Section 3). |
| Valkey queue | Valkey is Paperless's broker, `ki-basis-net` only, no auth, no key-prefix convention. Not documented as forbidden or allowed for other use. | `AGENT-OPERATING-CONTEXT.md:85`; `compose.shared-db.yaml:39-53` | Needed at all? One service with Postgres/SQLite needs no queue. If used, agree a DB number or key prefix and add `ki-basis-net`. |
| Backup | No scheduled backup of the shared cluster found; only one-off 2026-09-26 dumps of the old cluster. | `leela-op178/backup-private-dbs.sh:10-18`; `WSL systemctl list-timers`; `crontab -l` | Who backs up the IPOS database and line store; a daily `pg_dump -Fc` job plus heartbeat is not provided today. |
| Python runtime | Code on WSL ext4; `uv` 0.12.18 with Python 3.12.14 available; system Python 3.14.4 has no pip/ensurepip; repo `.venv` is Windows-only. | WSL checks, Section 6; `pyproject.toml:6` | Container image base for the service, or a uv venv + systemd on Kubuntu? |
| Lifecycle operations | Start Postgres first; never `down -v`; WSL keepalive required; 16 GB WSL cap. | `INFRASTRUCTURE.md:69-70,138-139` | Memory budget for a new always-on service; current use 2303 MB of 15993 MB (`free -m`). |
| Move to Kubuntu | No migration doc. Compose files carry `/mnt/c` paths and a manual `docker network create shared-db-net` prerequisite. | Section 7; `setup-roles.sh:6`; `compose.yaml:4` | Server engineer to define how the four projects, `shared-db-net` and the secrets are reproduced. AGENTS.md "sovereign and local" wording vs a separate server is an open owner decision (`ASSUMPTIONS.md:67`). |
