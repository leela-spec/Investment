---
type: Review
id: IPOS-ALERT-R1-CODE-REVIEW
title: "R1 independent code review of the IPOS alert pipeline (RUN-13)"
description: "Read-only review of ipos/alerts and tests/alerts against the chart-alerts specs, RULINGS and current standards; ranked findings and the first five changes."
tags: [ipos, chart-alerts, review, code]
status: current
as_of: 2026-12-10
---

# R1 Code review: IPOS alert pipeline

## Bottom line

1. The pipeline logic is sound: events are idempotent (sha256 id plus `ON CONFLICT DO NOTHING`), state and event commit together, one advisory lock guards runs, secrets never reach logs, and the tests use real recorded prices.
2. The operating envelope is not complete: no backup of the owner's TickView drawings or of the alert database, and none of the pipeline code is committed to Git (P0, both).
3. The scheduler fails quietly on the failure a laptop host produces most: slept or missed slots and DB outages leave only a stdout line, no owner-visible signal (INV-02); the live log shows this today.
4. The Telegram leg has never run live (`sending=dry-run`), no Postgres or run-level timeout exists, and compose is not portable (`/mnt/c` bind path, unbounded logs, no healthcheck, no limits).
5. Verdict for the Kubuntu move: not yet. Two P0 and four P1 items block it; each is S or M effort. The core modules need only targeted fixes, not a rewrite.

## How this was checked

- Read: all 12 modules in `ipos/alerts/` (4,238 lines excluding tests), `schema.sql`, `tests/alerts/conftest.py` and test inventories, `deploy/chart-alerts/*`, specs `index.md`, `INTERACTIONS.md`, `FLOWS.md`, `operations.md` (R-OPS-14), `RULINGS.md`.
- `ruff check` (no ruff config exists in the repo; `pyproject.toml` has no `[tool.ruff]`): `ipos/alerts` 187 errors (120 UP045, 20 UP017, 13 BLE001, rest style); `tests/alerts` 192 errors. Selecting only F, E9, B: `ipos/alerts` has 10 B905 and nothing else.
- `mypy --ignore-missing-imports ipos/alerts` (with the image requirements): 41 errors in 8 files; 34 in `ipos/alerts` (rules.py 24, lineeval.py 6, ops.py 2, digest.py 1, cli.py 1) and 7 in imported modules outside this scope.
- Live state: `docker compose ps`, `docker compose logs --tail 400 ipos-watch`, `docker inspect`, `docker stats --no-stream`.
- Measured in `/tmp/r13_perf.py` on real fixtures: `collect_bars` 507 SAP.DE daily bars 0.08 s; `rules.evaluate_symbol` 25 writes 0.03 s; `lineeval.indicators` 0.001 s.
- Not run: the pytest suite. The `pg` fixture (`tests/alerts/conftest.py:132-159`) connects to the shared Postgres using the env file that exists at `~/.config/ipos-alerts/`, so running it would write to a database. Coverage was therefore not measured.

## Ranked findings

| ID | Rank | Finding | Blocks move |
|---|---|---|---|
| F01 | P0 | No backup of the TickView drawings volume or of `priv_ipos_alerts` | Yes |
| F02 | P0 | Pipeline code, tests, deploy files, universe and fixtures are untracked in Git | Yes |
| F03 | P1 | Missed slots and DB outages produce no owner-visible signal | No |
| F04 | P1 | No Postgres connect or statement timeout, no run deadline, no container healthcheck | No (fix with F05) |
| F05 | P1 | Compose is not portable or hardened (bind path, log rotation, limits) | Yes |
| F06 | P1 | Ad hoc schema: no version, manual `init-db`, presence-only start-up check | No (runbook step) |
| F07 | P1 | The Telegram send path has never run live | No |
| F08 | P2 | TickView schema changes: three silent or wrong-direction paths, hand-copied test schema | No |
| F09 | P2 | LINEEVAL has no per-symbol exception isolation (RULES has) | No |
| F10 | P2 | Dedupe swallows a legitimate second transition in the same session | No |
| F11 | P2 | PRICE window planning, fan-out and N+1 queries degrade at 50 to 100 symbols | No |
| F12 | P2 | Alert latency about 65 minutes: slot minute 05 versus the 20-minute completeness allowance | No |
| F13 | P2 | Dependency coupling: DIGEST pulls duckdb and pydantic, two version sets, no hashes | No |
| F14 | P2 | Type and lint gates do not exist; 34 mypy errors in `ipos/alerts` | No |
| F15 | P2 | Test gaps: silent DB skips, tests hit the shared Postgres, failure modes untested | No |
| F16 | P2 | `runs` has no uniqueness on `(job, scheduled_for)`; two stacks double-run in the move window | No (procedure) |
| F17 | P3 | Logging is print-based logfmt with unquoted free text; two copies of `log` | No |
| F18 | P3 | `rules.py` is a 1,391-line module; unused `restated` plumbing | No |
| F19 | P3 | Lint debt: 13 blind excepts, 2 `try/except/pass` | No |
| F20 | P3 | Dry-run outbox file grows without bound | No |

## Findings in detail

### F01 P0: no backup of irreplaceable data (effort M)

- Problem: the owner's hand-drawn lines exist only in the Docker named volume `tickview-data` (`deploy/chart-alerts/compose.yaml:10,49-50`). The event, state and run history exists only in the shared Postgres. Spec R-OPS-14 [P1] requires a daily `pg_dump` and a weekly volume copy; `operations.md:103` lists F-OPS-08 "Backup not made" as OPEN and `operations.md:170` lists restore test T-OPS-09.
- Evidence: `grep -rni "backup\|pg_dump" deploy/` returns nothing. `git ls-files deploy` is empty, so even a script would not be versioned.
- Fix: a host systemd timer (or compose one-shot) that runs `pg_dump -Fc priv_ipos_alerts` and `sqlite3 tickview.db ".backup"` (the online-backup API is safe on a WAL database; a plain file copy is not), keeps 14 and 4, writes to a path outside the Docker host disk, and ends with a restore-into-scratch check. Ping an external monitor on success (F03).
- Standard: SRE practice for stateful systems, Google SRE Book "Data Integrity" https://sre.google/sre-book/data-integrity/; SQLite backup API https://www.sqlite.org/backup.html.

### F02 P0: the pipeline is not in Git (effort S)

- Problem: 9.5k lines of code and tests exist as one working tree on one disk.
- Evidence: `git status --short ipos/alerts tests/alerts` prints `?? ipos/alerts/` and `?? tests/alerts/`; `git ls-files ipos/alerts deploy/chart-alerts tests/alerts | wc -l` prints `0`; also untracked: `deploy/`, `configs/alert_universe.yaml`, `tests/fixtures/alerts/`, `orchestration/chart-alerts-runs/`, `05_blueprint/specs/chart-alerts/` (39 untracked paths from `git ls-files --others --exclude-standard`).
- Fix: commit on `main` in logical commits (alerts code, tests plus fixtures, deploy, specs, orchestration), then push. The server must `git clone` to build the image; the compose build context is the repo root (`compose.yaml:19-20`).
- Standard: 12-factor I, one codebase tracked in version control https://12factor.net/codebase.

### F03 P1: missed slots and DB outages are invisible (effort S to M)

- Problem: when the scheduler handles a slot more than 90 minutes late it logs `SLOT_MISSED` and drops it (`ops.py:38,698-702`). The F-OPS-02 SYSTEM event is raised only at start-up (`ops.py:_startup_body`, `missed_slots`). A host sleep or a Postgres outage without a container restart therefore never reaches the owner. After `DB_DOWN` the loop reconnects (`ops.py:709-722`) but writes no gap event. This violates INV-02 (`index.md`). The only dead-man's switch is the 18:00 heartbeat, which travels over the same Telegram path.
- Evidence (live, `docker compose logs ipos-watch`): `2026-12-10T04:10:12Z SLOT_MISSED slot=2026-12-10T01:05:00+00:00 late_min=185`, `... 02:05 ... late_min=125`, and at 09:30:52Z `SLOT_MISSED` for 05:05, 06:05 and 07:05, while the 08:05 slot ran 85 minutes late. The container saw clock jumps of 4 and 5 hours, consistent with host sleep. No SYSTEM event was written; the startup run at 00:11Z shows `events=5` only from dry-run history. The test `tests/alerts/test_ops.py:503-513` asserts only that `SLOT_MISSED` is printed, so the test locks the gap in.
- Fix: (1) when a slot is dropped or the loop reconnects after `DB_DOWN`, call the same gap logic as start-up and insert one `F-OPS-02` SYSTEM event; (2) after each successful run, ping an external check (Healthchecks.io style or a self-hosted Uptime Kuma) so silence pages the owner regardless of this host; (3) change the test to assert the event.
- Standards: Google SRE Book "Monitoring Distributed Systems", symptoms over causes, https://sre.google/sre-book/monitoring-distributed-systems/; "Distributed Periodic Scheduling with Cron", idempotent jobs and known launch state, https://sre.google/sre-book/distributed-periodic-scheduling/; Healthchecks dead-man pattern https://healthchecks.io/docs/.

### F04 P1: timeouts and liveness (effort S to M)

| External call | Timeout today | Evidence | Gap |
|---|---|---|---|
| Yahoo (yfinance) | 10 s per HTTP request (library default `timeout=10`, confirmed with `inspect.signature(yfinance.download)` for 1.8.0) | `price.py:75-78` passes no `timeout` or `threads` | No overall deadline; `threads=True` default fans out one request per symbol; no retry or backoff; 429 detected by capturing logger text (`price.py:51-83`), which breaks if the library changes its log wording |
| Postgres | none | `db.py:21-23` has no `connect_timeout`, no `statement_timeout`, no `application_name` | A half-open TCP connection blocks the single-threaded scheduler forever. Keepalives exist only on the lock connection (`ops.py:660-662`); the main connection has none |
| SQLite (TickView) | 5 s busy timeout | `lines.py:32,52-57` | Adequate |
| Telegram | 10 s per request, 3 attempts, 30 s wait | `ipos/export/telegram.py:221`; `digest.py:30-31` | Adequate; one part can hold the loop about 2 minutes |
| Whole run | none | `ops.py:_locked` | No deadline; a hang stops all later slots without a signal |

- Fix: `psycopg.connect(..., connect_timeout=10, options="-c statement_timeout=60000 -c idle_in_transaction_session_timeout=120000", application_name="ipos-watch")` plus keepalives on both connections; `yf.download(..., threads=False, timeout=15)` or chunks of 25 symbols with a pause; a compose `healthcheck` that fails when the newest `runs.started_at` is older than 2 hours in session (a small `cli health` command); a per-run wall-clock guard.
- Standard: PostgreSQL client settings https://www.postgresql.org/docs/current/runtime-config-client.html; psycopg transactions https://www.psycopg.org/psycopg3/docs/basic/transactions.html; Docker healthcheck and restart behavior https://docs.docker.com/engine/containers/start-containers-automatically/.

### F05 P1: compose is not portable or hardened (effort S)

- Evidence:
  - `compose.yaml:41` binds `/mnt/c/GitDev/Investment/configs/alert_universe.yaml`; the path does not exist on Kubuntu.
  - `docker inspect ipos-alerts-ipos-watch-1 --format '{{json .HostConfig.LogConfig}} {{.HostConfig.Memory}} {{json .State.Health}} {{.HostConfig.ReadonlyRootfs}}'` prints `{"Type":"json-file","Config":{}} 0 null false`: no log rotation, no memory limit, no healthcheck, writable root filesystem. The TickView service has a healthcheck; `ipos-watch` has none.
  - `compose.yaml:24-26` `env_file ... required: false`: a missing secrets file produces a restart loop with exit 2 instead of a clear deploy error.
  - `shared-db-net` is `external: true` (`compose.yaml:55`): the `ki-basis` stack must run first; there is no documented start order. `docker network inspect shared-db-net` shows 3 containers.
  - Good: non-root user `uid 10002` (`Dockerfile:11,31`), base image pinned by digest, TickView bound to `127.0.0.1:8095`, SQLite volume mounted `:ro`.
- Fix: replace the bind source with `${IPOS_UNIVERSE_FILE:-../../configs/alert_universe.yaml}`; add `logging: {driver: json-file, options: {max-size: 10m, max-file: "5"}}`; add `healthcheck`, `mem_limit: 512m`, `pids_limit`, `read_only: true` with `tmpfs: /tmp` and the `/app-data` volume, `cap_drop: [ALL]`, `security_opt: [no-new-privileges:true]`; fail the deploy script if the env file is missing.
- Standards: Docker Security Cheat Sheet (OWASP) rules 2, 3, 4, 7, 8 https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html; Docker json-file log rotation https://docs.docker.com/engine/logging/drivers/json-file/; Docker resource constraints https://docs.docker.com/engine/containers/resource_constraints/; 12-factor XI logs as streams, III config in env https://12factor.net/logs, https://12factor.net/config.

### F06 P1: the schema has no migration tool (effort M)

- Problem: `schema.sql` is one file re-applied by hand (`cli.py:52-55`, `db.py:31-35`). It mixes `CREATE TABLE IF NOT EXISTS` with 16 `ALTER TABLE` statements (most DROP/ADD CONSTRAINT) and a `DROP TRIGGER`/`CREATE TRIGGER` that all re-run on every apply (`schema.sql` sections "RUN-09b", "RUN-09 F2", "RUN-10a/b/c"). Every ADD or DROP CONSTRAINT takes an ACCESS EXCLUSIVE lock and revalidates rows. The `rule_state.rule_id` CHECK lists 36 ids twice (once in `CREATE TABLE`, once in `ALTER`), so each rule wave edits two places and the history sits in comments. `serve` checks only that the seven tables exist (`ops.py:677`, `missing_tables`); a new column from newer code against an older database fails at the first query, not at start-up.
- What works: the migration approach is idempotent and tested in place for old `lines` (`test_lines.py:390`) and the rule CHECK (`test_rules_wave1.py:496`, `test_rules_wave2.py:868`).
- Fix: numbered files `migrations/0001_init.sql ...`, a `schema_migrations(version, applied_at)` table, one runner called by `serve` at start-up under `pg_advisory_lock`, and a hard refusal when the database version differs from the code version. Drop the rule-id CHECK (validate in code) or move it to a lookup table. Alembic is heavier than needed because the code uses raw psycopg; a 40-line runner or `yoyo-migrations` fits.
- Standards: PostgreSQL `ALTER TABLE` lock levels https://www.postgresql.org/docs/current/sql-altertable.html; Alembic migration model https://alembic.sqlalchemy.org/en/latest/.

### F07 P1: the Telegram path never ran live (effort S)

- Evidence: `docker compose logs ipos-watch` shows `SCHEDULE ... sending=dry-run` and `DIGEST_DRY_RUN`; the tests patch `ipos.export.telegram.requests.post` (`test_digest.py:164-167`, `test_ops.py:250,292`). Five events sit unsent by design (DF14). The real `sendMessage` call, the `Markdown` parse mode with `sanitize` (`digest.py:42-44`), and the 3,900-character split have no live evidence.
- Fix: one controlled `digest-once` with a real token to a test chat; add a start-up `getMe` probe so a wrong token is an F-DIGEST-02 SYSTEM event on day one, not at the first alert.

### F08 P2: what breaks when TickView changes (effort M)

| Change in TickView | Code path | Result |
|---|---|---|
| `PRAGMA user_version` != 4 | `lines.py:31,79-80` | Whole LINES step FAILED (F-LINES-02); LINEEVAL continues on the Postgres snapshot until `lines_max_age` 6 h. Fail-closed and correct, but any benign bump disables lines |
| Column renamed or dropped | `lines.py:27,75-78` | F-LINES-02, same as above |
| `source` label renamed from `yahoo`, or `1D` renamed | `lines.py:29-30,171` then `diff_snapshot` `lines.py:226-247` | Every drawing is counted `out_of_universe`; `raw_rows > 0` so the empty-read guard (F-LINES-05) does not fire; all active lines are marked removed with one F-LINES-03 line per symbol. Alerts stop and the cause is mislabeled as owner deletion |
| `options` JSON changes shape | `lines.py:127-136` | Invalid JSON becomes `{}`, so a fib drawing silently uses the default level set and alerts at levels the owner did not draw; items without `value` are skipped silently |
| `points` key names change | `lines.py:108-111` | Every drawing becomes one F-LINES-06 "points not valid JSON" (visible) |
| New drawing kind | `lines.py:173-174` | One SYSTEM line per drawing and day (visible, by RL-20) |
| DB file name or path | `lines.py:26,54`, `config.py:57` | F-LINES-04 (visible) |

- Test gap: the test schema is a hand copy (`conftest.py:18-35`); nothing proves it matches the pinned image `8056c2f`.
- Fix: (1) if `out_of_universe == raw_rows` and `previous` is non-empty, keep the snapshot and raise one SYSTEM line (same treatment as F-LINES-05); (2) invalid `options` on a fib row becomes F-LINES-06 "options unreadable", not default levels; (3) a contract test that builds the schema with TickView's own `cache.py` from the pinned image (`docker run ipos-alerts/tickview:8056c2f python -c ...`) and runs `check_schema` against it, executed whenever the image tag in `compose.yaml` changes.

### F09 P2: one bad symbol starves the rest in LINEEVAL (effort S)

- Evidence: `lineeval.py:430-479` loops symbols in alphabetical order and catches only `LineSkip` (`:460`). Any other exception from `SessionIndex`, `calendar` or the indicator call aborts the step (`ops._call` records F-OPS-09) and every later symbol is skipped every hour. `rules.py:1344,1362-1363` already isolates per symbol with `except Exception` and F-RULES-03.
- Fix: wrap the per-symbol body in `try/except Exception`, emit F-LINEEVAL-06 for that symbol, continue.

### F10 P2: dedupe suppresses legitimate repeats (effort S, needs an owner decision)

- Evidence: the event id is `sha256([family, symbol, subject_id, state_to, session_date])` (`events.py:66-69`) and `lineeval.py:397` passes the session date. A line that goes TOUCHED, then CLEAR, then TOUCHED again within one session writes the new state but the second TOUCHED event is ignored. `ops.stale_events` (`ops.py:209-232`) has the same shape for STALE, FRESH, STALE on one UTC day. The `ignored` counter (`lineeval.py:473`, `events.py:132-135`) counts a suppressed real transition the same as an idempotent re-run, so the run log cannot tell them apart.
- Fix: decide explicitly. Option A: include the bar timestamp of the triggering close in the dedupe key for CHART_LINE. Option B: keep session-level dedupe and emit a "repeat" SYSTEM line. Either way split the counter into `duplicate_rerun` and `suppressed_repeat`.

### F11 P2: performance at 50 to 100 symbols (effort M)

- Measured: hourly run 22 active symbols took `09:30:52Z` to `09:30:54Z` (2 s, from the live log); container 217 MiB (`docker stats`). Compute is not the limit: `evaluate_symbol` 0.03 s per symbol on 507 bars. Extrapolation to 100 symbols: about 10 s of local work.
- Real risks:
  - `price.py:242-245`: the 1d window uses the minimum last bar over all symbols and a global `short` flag. One symbol with fewer than 300 sessions (new listing) or one that always fails sets `short=True` or `last=None`, so all symbols are re-downloaded for 1,100 days every hour (`BACKFILL_1D_DAYS`, `price.py:24`). `F-PRICE-07` (`:252-256`) shows this state is expected for IPOs.
  - `price.py:75`: `threads=True` default, so about 100 concurrent requests to Yahoo twice an hour; 429 is detected but not retried.
  - N+1 queries per symbol: `price.py:253` (count), `ops.stale_items` two queries, `lineeval.load_bars` of the full daily history per symbol with lines. About 6 to 8 queries per symbol, under 1,000 per run; acceptable but visible.
  - `rules.py:1366-1368`: one transaction per rule write; the first seed commits up to 36 times per symbol.
- Fix: plan the start per symbol and group symbols by window; cap `short` backfill to the short symbols; chunk the Yahoo call; batch rule writes per symbol in one transaction.

### F12 P2: 65-minute alert latency (effort S, owner decision)

- Evidence: slots run at minute 05 (`ops.py:34`) and a bar is `complete` only when `bar_end <= now - 20 min` (`price.py:28,134`, RL-04). At 10:05 the 09:00 to 10:00 bar is incomplete; it is first evaluated at 11:05. Touch and approach rows read the forming bar, so only close-based states (CROSSED, CLEAR) are delayed by up to 65 minutes.
- Fix: run at minute 25 for XETR hours (Yahoo lag 20 minutes, RL-09) or run twice an hour; keep the 20-minute allowance.

### F13 P2: dependency coupling (effort M)

- Evidence: `deploy/chart-alerts/ipos-watch/Dockerfile:1-3` and `requirements.txt:1-5` state that DIGEST imports `ipos.export.telegram`, which imports `ipos.export.snapshot`, which needs duckdb, pydantic and jsonschema; the image also copies `ipos/aggregate`, `etl`, `config` and installs pytest at runtime (`requirements.txt` direct-dependency note). `mypy` reports an error inside `ipos/export/snapshot.py:281`, so unrelated code now sits on the alert container's import path. The project pins `yfinance==1.7.0` and `ta-lib==0.7.1` (`pyproject.toml:17-18`) while the image pins `1.8.0` and `0.8.4`; the Windows scheduled jobs and the alert container run different versions of the same indicator engine. `requirements.txt` has no hashes.
- Fix: extract a 30-line `send_telegram_message` into `ipos/alerts` (or a small shared module with no snapshot import); drop pytest from the runtime image (multi-stage or a separate test requirements file); generate hashes with `uv pip compile --generate-hashes` and install with `--require-hashes`; reconcile the two dependency sets in one lockfile.
- Standards: Docker build best practices (multi-stage, minimal runtime) https://docs.docker.com/build/building/best-practices/; uv Docker guide https://docs.astral.sh/uv/guides/integration/docker/; PEP 621 project metadata https://peps.python.org/pep-0621/.

### F14 P2: no type or lint gate (effort M)

- Evidence: no `[tool.ruff]` or `[tool.mypy]` in `pyproject.toml`; `mypy` gives 34 errors in `ipos/alerts`. Most are narrowing and variable-reuse issues (`rules.py:370,381,1274,1276` reuse a name for `str` and `float`; `rules.py:887-907` `dict` literal key types), not defects. Two are latent None handling: `lineeval.py:170` (`p2_price` is `Optional`; safe today only because the DB CHECK `lines_p2_check` requires it for sloped kinds) and `lineeval.py:392` (`step` is `Optional`; safe because `changed` implies it). `ops.py:662` and `cli.py:118` pass `**KEEPALIVES` (a `dict[str, int]`) into `db.connect(env: Mapping[str, str] | None, **kwargs)`, which mypy reads as the `env` argument; rename the first parameter or make it keyword-only. `ops.py:693` passes `Optional[datetime]` to `next_job`.
- Fix: add a minimal `[tool.ruff]` (select `E,F,B,BLE,S`, ignore `UP045`) and `[tool.mypy]` scoped to `ipos/alerts`; fix the 34; run both in a pre-commit hook or one `make check`.

### F15 P2: test quality (effort M)

- Strengths: real recorded fixtures (`tests/fixtures/alerts/*.csv`, `conftest.py:1-4`), a real Postgres engine for trigger, rollback and dedupe, deterministic clocks (no `datetime.now` or `sleep` in tests; `NOW` constants and injected `now_fn`), negative controls present (replay drawings excluded `test_lines.py:59`, no send without token, mark failure after 2xx keeps events unsent `test_digest.py:320`).
- Weaknesses:
  - 65 of 237 test functions take the `pg` fixture; it calls `pytest.skip` when no password or Postgres is unreachable (`conftest.py:143,149`), so a green run can contain no database test. Make it fail when `IPOS_REQUIRE_DB=1`.
  - The fixture runs on the shared production Postgres instance with the application role (`conftest.py:132-159`); a crash leaves `t_*` schemas behind. Use a throwaway container for tests.
  - Untested failure modes from the specs: `DB_DOWN` reconnect path (`ops.py:709-722`; `grep -c DB_DOWN tests/alerts/*.py` is zero), Postgres or Yahoo timeouts (F-PRICE-01 is tested with an empty frame and a 429 log line only), same-session oscillation (F10), 100-symbol scale, TickView schema contract (F08), `SLOT_MISSED` owner signal (F03).
  - `pytest.raises(Exception)` in `test_rules_wave1.py:506`, `test_rules_wave2.py:881`, `test_rules_wave3.py:790` accepts any error type.
  - `test_run09.py:14` imports a fixture and redefines it (F811); `test_rules_wave1.py:160-212` shadows `bars`.
  - No coverage figure exists; run `pytest --cov=ipos/alerts` in the throwaway-Postgres setup.

### F16 P2: no uniqueness on scheduled runs (effort S)

- Evidence: `schema.sql` `runs` has `run_id` as the only key; `runs_job_sched_idx` is a plain index. The advisory lock (`ops.py:LOCK_KEY`) prevents concurrent runs only; two stacks that run one after the other both execute the same slot. During the move both WSL and Kubuntu will point at one Postgres.
- Fix: `CREATE UNIQUE INDEX ... ON runs (job, scheduled_for) WHERE job = 'hourly'` plus handling of the conflict as "already done"; and a cutover procedure: stop the WSL stack before the Kubuntu stack starts.

### F17 P3: logging (effort S)

- Evidence: `ops.py:51-54` and `digest.py:55-57` are two copies of the same `print`-based logfmt writer; values with spaces are unquoted (`error=...`, `detail=...`); there are no levels and no JSON; `cli.py` prints plain lines. No secret appears in any log call: `redact` (`digest.py:47-52`), `_scrub` (`ops.py:_scrub`) and Telegram errors strip the token and bot URL. The `run_id` is on every line from OPS.
- Fix: stdlib `logging` with one JSON formatter and a `run_id` filter; delete the duplicate. 12-factor XI is already met (stdout), so this is polish.

### F18 P3: structure and dead code (effort M)

- `rules.py` is 1,391 lines holding rule classification, three waves of text templates, indicator derivation, regime logic and persistence (`rules.py:188-1391`); split it into a package (`rules/catalogue.py`, `text.py`, `derive.py`, `store.py`, `run.py`).
- `restated` is plumbed through four layers (`models.py:128`, `lineeval.py:416,424,435`, `ops.py:306`, `cli.py:87`) but never populated, because R-PRICE-11 is unbuilt (`price.py:6`, `grep -rn restated ipos/alerts` shows no writer). Either build R-PRICE-11 or remove the parameter. Silent overwrite of restated bars by `upsert_bars` (`price.py:192-210`) is the current behavior.
- `db.db_settings_check` and the `Steps.rules: Optional` branch are always the same value at runtime.

### F19 P3: lint debt (effort S)

- 13 BLE001 blind excepts, almost all deliberate boundaries (`ops.py:365,462,588,606,709,714,721`, `digest.py:276,329`, `price.py:79`, `rules.py:1349,1362`, `cli.py:193`); two are `try/except/pass` on close (`ops.py:714,721`). Log them at debug instead of passing.

### F20 P3: dry-run outbox grows without bound (effort S)

- `digest.py:236-247` appends one JSON line per part with no rotation, while dry-run files are pruned to 48 (`digest.py:193-207`). Cap by size or lines, or stop writing once a real token exists.

## Per-module correctness and idempotency

| Module | Idempotent | Notes |
|---|---|---|
| PRICE | Yes (`upsert_bars` on `(symbol, interval, ts_utc)`, `price.py:192-210`) | Restatements overwrite silently (F18). All-NaN and partial frames map to F-PRICE-02/03 per RL-01. One transaction per interval; correct |
| LINES | Yes | Upserts every current line each run so `read_at` stays fresh; `first_seen_at` kept (`lines.py:297-298`). Snapshot save is its own transaction. Removal and reappearance clear `removed_at` correctly |
| LINEEVAL | Yes (cursor plus level compare, `lineeval.py:387-388`) | State and event commit in one transaction per line (`:469-472`). Uses only the last complete close per run (at most one transition, R-LINEEVAL-08). F09, F10 |
| EVENTS | Yes | Validation before any write (`events.py:124-125`), insert-or-ignore with counts, update trigger guards immutability. `mark_sent` result is not compared with the requested count (`digest.py:328`) |
| DIGEST | At-least-once by design | A crash between 2xx and `mark_sent` resends that part (F-DIGEST-04 documented). Part-level transaction for the digest row and the marks (`digest.py:325-328`) is correct |
| OPS | Yes within a lock | One terminal state per run, crashed RUNNING records closed at start-up (`ops.py:close_crashed`). F03, F16 |

Transaction boundaries: all connections are `autocommit=True` (`cli.py:189`, `ops.py:660-662`) and every multi-statement write uses `conn.transaction()` as a real BEGIN/COMMIT (`price.py:208`, `lines.py:303`, `lineeval.py:469`, `rules.py:1366`, `digest.py:325`, `ops.py:_insert`). That is the correct psycopg 3 pattern. The run as a whole is deliberately not atomic; partial progress is recoverable because each step is idempotent.

## What I would build differently now that it exists

1. Run the job, not a scheduler. A hand-written scheduler loop (about 270 lines in `ops.py`: slots, late drop, heartbeat, reconnect) is where the host-sleep failure appears. On a Kubuntu server use a systemd timer (`OnCalendar`, `Persistent=true`) calling `run-once` in a container, with the run lock and a deadline; catch-up and journald logging then come from the platform. Keep the heartbeat and gap logic, which are valuable.
2. One notifier port and one data-source port. DIGEST should own a thin Telegram client; PRICE should hide yfinance behind a `fetch_bars()` interface. Yahoo through an unofficial scraper is the single point of failure for every alert, and datacenter IPs are throttled harder than home IPs.
3. Versioned migrations from day one, and a committed lockfile with hashes.
4. A typed TickView adapter with its own contract test against the pinned image, so the "private schema, no migration contract" risk named in `findings/C2_tickview_integration_surface.md` is checked by a test, not by a fail-closed runtime guard alone.
5. Tests against a throwaway Postgres container, with the database tests mandatory in CI.

## The 5 changes to make first (each a run-sized task)

1. RUN-A Commit the work (F02, S). Commit `ipos/alerts`, `tests/alerts`, `tests/fixtures/alerts`, `deploy/chart-alerts`, `configs/alert_universe.yaml`, specs and orchestration in five commits on `main`, push, then verify with `git ls-files ipos/alerts | wc -l` greater than 0 and a clean clone that builds the image. Exit: `git status` shows no `??` under those paths.
2. RUN-B Backup and restore proof (F01, M). Add `deploy/chart-alerts/backup/` with a script and a systemd timer: daily `pg_dump -Fc` (keep 14), weekly `sqlite3 .backup` of `tickview.db` (keep 4); restore the newest dump into a scratch database and compare row counts of the 7 tables (T-OPS-09). Exit: restore log with equal counts and a restored `tickview.db` read by `check-lines`.
3. RUN-C Compose and connection hardening (F04, F05, S to M). Parametrize the universe bind path; add log rotation, healthcheck (`cli health`), `mem_limit`, `read_only`, `cap_drop`, `no-new-privileges`; add `connect_timeout`, `statement_timeout`, keepalives on both connections, `threads=False` or chunked Yahoo calls. Exit: `docker compose config` shows the options, `docker inspect` shows a healthy `ipos-watch`, and a test that blocks Postgres for 60 seconds ends in `DB_DOWN` and recovery.
4. RUN-D Make silence visible (F03, F07, S to M). Write an F-OPS-02 SYSTEM event on every dropped slot and after every DB reconnect; add the external dead-man ping after each run; add the `getMe` start-up probe; run one controlled `digest-once` with a real token to a test chat; change `test_ops.py:503` to assert the event. Exit: simulate a 3-hour clock jump and see one Telegram line.
5. RUN-E Versioned schema (F06, M). Split `schema.sql` into numbered migrations, add `schema_migrations` and a runner under an advisory lock called by `serve`, refuse to start on a version mismatch, remove the duplicated 36-id CHECK. Exit: tests for fresh install and for upgrade from the current schema (a dump of today's database restored into a scratch DB), and `serve` refusing an older database.

After these five: F08 (TickView guards plus contract test), F09, F10, F11, F12.
