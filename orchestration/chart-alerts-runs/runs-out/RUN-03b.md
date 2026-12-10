# RUN-03b: PRICE, LINES, schema, models (critical path O2, part 2)

## Files (line counts)
```
  4 ipos/alerts/__init__.py
107 ipos/alerts/config.py
 30 ipos/alerts/db.py
246 ipos/alerts/lines.py
105 ipos/alerts/models.py
243 ipos/alerts/price.py
 89 ipos/alerts/schema.sql
  0 tests/alerts/__init__.py
 87 tests/alerts/conftest.py
168 tests/alerts/test_lines.py
234 tests/alerts/test_price.py
 35 deploy/chart-alerts/ipos-watch/requirements.txt   (exact pins, uv pip compile, Python 3.12)
fixtures (real yfinance, downloaded 2026-12-09, auto_adjust=False, group_by=ticker):
 NVDA / SAP.DE / GDAXI (^GDAXI) _1d.csv (2 years: 502 / 507 / 507 rows) and _1h.csv (5 days: 32 / 45 / 45 rows)
 under tests/fixtures/alerts/
```
Direct pins: yfinance 1.8.0, exchange_calendars 4.13.4, psycopg[binary] 3.3.10, pandas 3.1.2, pyyaml 6.0.4, pytest 9.2.0.

## Test result
Command: `uv run --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts -q`
(pyproject.toml has `addopts = "-q"`, so `-q` becomes `-qq` and hides the summary; a run without `-q` prints it.)

`32 passed in 1.67s`

No DB tests (Postgres has no host port). `db.py` and `price.py` import without a driver or server; psycopg is imported inside `connect()`. The SQL in `upsert_bars`, `stored_state`, `run_price`, `load_active`, `save_snapshot` and `schema.sql` has NOT been executed against Postgres. `upsert_bars` is tested only against a stub connection.

## Requirement IDs per module
- `config.py`: R-PRICE-01, R-PRICE-02 (F-PRICE-05, abort before download), DF12 skip + one SYSTEM line; env settings DB_HOST/DB_PORT/DB_DATABASE/DB_USERNAME/DB_PASSWORD (no defaults), TICKVIEW_DATA_DIR (R-LINES-23).
- `price.py`: R-PRICE-03, 04, 05 (window planning, short flag F-PRICE-07), 06, 07, 08, 09, 10, 12, 13; F-PRICE-01, 02, 03, 04, 07. Not done: R-PRICE-11/F-PRICE-06 (P1, tolerance unspecified), R-PRICE-14 (P2).
- `lines.py`: R-LINES-01..11, 13; F-LINES-01..06. R-LINES-12: `alerts`/`alert_log` never touched. Not done: R-LINES-20..27 (RUN-03a), E21 HTTP probe.
- `db.py` / `schema.sql`: `bars`, `lines` exactly per specs (+ CHECKs from the enums); `events` and `runs` as PLACEHOLDERS copied from event-store.md section 3 and operations.md section 3 (events BEFORE UPDATE trigger = TODO R-EVENTS-08). line_state, rule_state, digests = TODO (owning specs).
- `models.py`: `UniverseEntry`, `Bar`, `Line`, `StepResult`, plus `Finding` (shared report line; maps to Event.subject_id/state_to/text/context/source_ref, text enforced single-line).

## Spec gaps and contradictions (specs not edited)
1. **F-PRICE id for all-NaN.** R-PRICE-08 reports missing symbol, all-NaN and missing bar as F-PRICE-03; the failure table gives all-NaN / zero rows for a symbol as F-PRICE-02. I used F-PRICE-02 for all-NaN and "no complete rows", F-PRICE-03 for missing symbol and partial rows.
2. **`extension` enum vs DF5.** line-source.md section 3 allows three `extension` values; DF5 gives `trend` "right beyond p2, none left of p1" and `ray` "from p1 rightward", which the enum cannot express (and "governs" over the SLOPED_ALL row). I store SLOPED_ALL for trend/ray/extended and export `lines.DOMAIN_DF5` (hline ALL, hray FROM_P1, trend FROM_P1, ray FROM_P1, extended ALL) for LINEEVAL to derive from `kind`. Whether `trend` has a level between p1 and p2 is ambiguous; LINEEVAL spec must decide.
3. **F-LINES-01 vs F-LINES-04 overlap.** Both cover "cannot open". Per spec 4, `unable to open database file` maps to F-LINES-04 (this includes a missing file or an empty volume); other sqlite errors map to F-LINES-01.
4. **`expected_user_version` unknown.** Spec says "to verify"; the pinned cache.py excerpts contain no `PRAGMA user_version` statement (grep). `EXPECTED_USER_VERSION = None` means the value is not compared; the comparison is implemented and tested with an explicit value. Same for `daily_timeframe_value` (`1D`, VERIFY) and `sqlite_busy_timeout` (5 s placeholder).
5. **"Whole read empty" (F-LINES-05).** Spec says "row count 0". I count all rows of `drawings` (including replay- and skipped rows), not accepted Lines. If only unusable drawings remain, previous lines are reported removed (F-LINES-03) plus F-LINES-06.
6. **Non-yahoo, non-replay sources.** R-LINES-05 says accept only `yahoo`; spec does not say whether to report others. I report them as skipped (F-LINES-06); `replay-` rows are excluded silently.
7. **`complete` and `data_delay_allowance`.** R-PRICE-09 says calendar only; Yahoo lags (about 20 min on XETR, ASM F1). I set `complete = bar_end <= now_utc` and ignore the allowance, so a bar fetched just after its end during the delay window could be stored `complete=true` with a delayed value. If this matters, use `now - data_delay_allowance` there.
8. **Bars outside calendar sessions** (1h bar start not a trading minute, 1d date not a session) are dropped and reported as F-PRICE-03 partial. Spec silent. The real fixtures drop none.
9. **Constants "to verify"** chosen as placeholders in `price.py`: `OVERLAP_1D_DAYS=10`, `INITIAL_1H_DAYS=7`, `MAX_1H_DAYS=700`, `BACKFILL_1D_DAYS=1100`. Not verified against yfinance limits.
10. **Frame layout verified at 1.8.0** (spec 10 VERIFY): `yf.download(..., group_by="ticker")` gives columns (Ticker, Price) with Price in Open, High, Low, Close, Adj Close, Volume; the batched 1h index carries one tz (Europe/Berlin here) and is the union of all symbols' timestamps, so non-trading rows are all-NaN per symbol and are dropped as "no bar" (not as partial). Daily index is tz-naive session dates. The default `group_by` is column-first, so PRICE passes `group_by="ticker"`. Prices carry float32 noise (e.g. 193.320007); stored unrounded.
11. **V1 report not found** in `runs-out/` (only RUN-01, 02, 03a, G0 exist); yfinance 1.8.0 taken from the task text and confirmed installed.
12. **`runs` columns** live in operations.md section 3, outside this run's read list; I read only that table to fill the placeholder.
13. **Compose `ipos-watch` service** (read-only `tickview-data` mount, R-LINES-23) and a Dockerfile are not in this task's WRITE list and were not touched; the placeholder in `deploy/chart-alerts/compose.yaml` remains.
14. `uv run --with-requirements` also installs the repo's own pyproject dependencies (97 extra packages) because it runs inside the project; tests/alerts do not import them.
