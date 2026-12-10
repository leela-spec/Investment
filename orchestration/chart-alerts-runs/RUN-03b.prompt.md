RUN-03b: implement PRICE and LINES plus the database schema (critical path O2, part 2). Code and tests only; start no service.

READ (in this order; read nothing else from the specs)
1. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/INTERACTIONS.md section 1 (object owners).
2. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/price-feed.md (whole file): owns `UniverseEntry`, `Bar`, table `bars`.
3. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/line-source.md (whole file): owns `Line`, table `lines`.
4. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/event-store.md section 3 only (Event fields, for the shared result type; do not implement EVENTS yet).
5. /mnt/c/GitDev/Investment/configs/alert_universe.yaml (draft; DF12 rules in price-feed.md).
6. TickView schema at the pinned commit: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/sources/web-2026-12-09/tickview-code/ (find the cache.py excerpt with CREATE TABLE drawings).

WRITE
- Package /mnt/c/GitDev/Investment/ipos/alerts/:
  - `__init__.py`.
  - `config.py`: universe loader with DF12 skip rule; settings from env (names per spec, no defaults for secrets).
  - `schema.sql`: tables `bars` and `lines` exactly as the specs define, plus `runs` and `events` placeholders only if the specs give their columns; otherwise leave a TODO comment naming the owning spec.
  - `db.py`: psycopg 3 connection from env; apply `schema.sql` idempotently.
  - `price.py`: batched yfinance download for 1d and 1h, UTC conversion and session_date via exchange_calendars (R-PRICE-09), all-NaN-column failure test (R-PRICE-08), zero-row frame = failure plus yfinance logger capture (F-PRICE-01), upsert, step result for OPS (E17).
  - `lines.py`: read-only SQLite open (`file:...?mode=ro` URI, directory mount), PRAGMA checks (R-LINES-03), kinds and extension per DF5, snapshot diff with F-LINES-03/05/06, step result.
  - `models.py`: dataclasses for `UniverseEntry`, `Bar`, `Line`, `StepResult`.
- Tests in /mnt/c/GitDev/Investment/tests/alerts/:
  - Fixtures: download REAL daily (2 years) and hourly (last 5 days) bars for NVDA, SAP.DE and ^GDAXI once with yfinance and save them as CSV under tests/fixtures/alerts/. Real samples only, never invented prices.
  - A TickView-schema SQLite fixture built by the test from the pinned CREATE TABLE text. Drawing rows in it are marked synthetic in a comment.
  - Cover:
    - UTC conversion for a mixed US+XETR 1h batch;
    - session_date from the calendar;
    - all-NaN symbol becomes a failure;
    - zero-row frame;
    - DF12 skip;
    - read-only open refuses writes;
    - PRAGMA mismatch gives F-LINES-02;
    - removed line gives F-LINES-03;
    - empty read gives F-LINES-05;
    - an unsupported kind gives F-LINES-06.
  - DB tests: none in this run (Postgres has no host port). Keep db.py import-safe without a database.
- Dependencies: /mnt/c/GitDev/Investment/deploy/chart-alerts/ipos-watch/requirements.txt with exact pins. Take yfinance from the V1 report (1.8.0). Pin exchange_calendars 4.13.4, psycopg[binary] 3.x, pandas, pyyaml, pytest.

RUN THE TESTS (WSL)
cd /mnt/c/GitDev/Investment && uv run --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts -q
Fix your own code until they pass. Do not weaken a test to make it pass.

RULES
- Implement only PRICE, LINES, schema and models. LINEEVAL, EVENTS, DIGEST, RULES and OPS come in later runs.
- Keep each module under about 250 lines. Pure functions where possible.
- Do not modify existing IPOS code outside ipos/alerts/ and tests/alerts/.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-03b.md
- Files with line counts.
- The pytest summary line.
- Requirement IDs implemented per module.
- Any spec gap or contradiction you hit (do not edit specs; list them).

Reply with one line: RUN-03b OK <passed>/<total>, or RUN-03b BLOCKED: <reason>.
