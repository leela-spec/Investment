# RUN-09 operator fixes

Result: 162 passed / 162 total.

## Changes (file:line)

- **F1 outbox log.** `ipos/alerts/digest.py:231` `outbox_path`, `:236` `write_outbox`, `:250` `read_outbox`, call in `send_digest` at `:310`; CLI `ipos/alerts/cli.py:137` `cmd_outbox_tail`, `:176` `-n`, `:183` (no DB needed).
  - One JSON line per part: `ts_utc, method, chat_id ("<unset>"), parse_mode, text (full), event_ids, part, parts`. No token and no chat id value is written.
  - Path: `TELEGRAM_OUTBOX_PATH`, else `telegram-outbox.jsonl` beside the dry-run dir = `/app-data/telegram-outbox.jsonl`.
  - Lines are appended when a new dry-run file is written (RL-12 "one per change") or when the outbox file does not exist yet (fills the log once). An unchanged hourly run appends nothing. The `.md` file stays.
- **F2 SENT_DRY_RUN.** `ipos/alerts/ops.py:48` (TERMINAL), `:269-278` (`terminal_state`: dry run written + no failure -> SENT_DRY_RUN; unchanged -> SUPPRESSED; failures -> DEGRADED). Schema: `ipos/alerts/schema.sql:113` (CREATE TABLE CHECK) and `:125-128` (idempotent DROP IF EXISTS + ADD CONSTRAINT `runs_terminal_state_check`).
- **F3 purge-unsent.** `schema.sql:84` (`ALTER TABLE events ADD COLUMN IF NOT EXISTS purged_at`), `:88-98` (update guard also allows purged_at NULL -> value on an unsent row; needed, otherwise the trigger rejects the UPDATE); `ipos/alerts/events.py:132-135` (`list_unsent` skips purged), `:151` `purge_unsent` (marks by `observed_at < before`, deletes nothing), `:176` (`oldest_unsent_age` skips purged); `ipos/alerts/cli.py:154` `cmd_purge_unsent`, `:178` `--before` (UTC ISO, `Z` and naive accepted as UTC).
- **F4 universe file.** `ipos/alerts/config.py:19,68-78` (`universe_path`: `ALERT_UNIVERSE_PATH`, default `/config/alert_universe.yaml`, baked copy when absent; `load_universe()` default uses it); `ipos/alerts/ops.py:58` `reload_universe` (called at `:595` start of every run and `:625` before the slot decision; invalid file keeps the previous list and records F-PRICE-05), `:321` `universe_loader`, `:654-657` `build_ctx`; `deploy/chart-alerts/compose.yaml:33` env, `:39-43` read-only bind `/mnt/c/GitDev/Investment/configs/alert_universe.yaml` -> `/config/alert_universe.yaml`; `deploy/chart-alerts/ipos-watch/Dockerfile:28-29` baked copy kept as fallback (comment added).
- **F5 dependencies.** `pyproject.toml:17-21`: `yfinance==1.7.0`, `ta-lib==0.7.1`, `scipy==1.18.1`, `scikit-learn==1.9.1`, `python-dotenv==1.2.4` (from `.venv/Lib/site-packages/python_dotenv-1.2.4.dist-info`). No uv sync/lock/run inside the repo; the lock is not updated.

Tests: `tests/alerts/test_run09.py` (6 new: outbox lines and secrets, outbox-tail, run label, purge, universe path, universe re-read); `tests/alerts/test_ops.py` terminal-state rows (2 new) and the heartbeat dry-run test now expects `SENT_DRY_RUN` (intended behavior change).

## Pytest

Command: `uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts` -> `162 passed in 21.41s` (twice).

Deviation: the exact command fails at collection with `ModuleNotFoundError: jinja2` (154 errors), a baseline failure unrelated to RUN-09: `tests/conftest.py:92` (autouse) imports `ipos.export.report`, which imports jinja2 (`ipos/export/report.py:13`), and `ipos-watch/requirements.txt` has no jinja2. I added `--with jinja2` to the command; I did not touch requirements.txt. Decision for the orchestrator: add `jinja2` to the test command (RL-06) or to requirements.txt.

## Docker steps

`docker compose build ipos-watch` built `ipos-alerts/ipos-watch:2026-12-09`; `init-db` printed `init-db: schema applied`; `up -d ipos-watch` recreated and started the container. Container log after start: `SCHEDULE ... sending=dry-run`, `UNIVERSE ... 3 entries skipped (needs_owner_check): NBIS, KPTI, NVO` (read from the mounted file; `/config/alert_universe.yaml` is present), `RUN_END job=startup state=SUPPRESSED`. The start-up run created the outbox (file was absent).

### digest-once
```
2026-12-09T22:25:21Z DIGEST_DRY_RUN_UNCHANGED run_id=d03c2f44-... events=5 file=/app-data/alert-digests/2026-12-09T21-05-00Z.md
digest-once: status=DRY_RUN events=5 parts_sent=0/1 failure_ids=-
digest-once: DRY_RUN file /app-data/alert-digests/2026-12-09T21-05-00Z.md
```
No new events since the existing dry-run file, so no new file and no new outbox line (RL-12).

### outbox-tail -n 2
Only one entry exists (written by the start-up run):
```
{"ts_utc": "2026-12-09T22:25:13Z", "method": "sendMessage", "chat_id": "<unset>", "parse_mode": "Markdown", "text": "IPOS alerts 2026-12-09 23:25 Berlin | 5 events\n\nSYSTEM (4)\n- heartbeat: 3 symbols, 0 active lines, 0 stale, last run none (19:30)\n- PRICE KPTI: only 12 daily sessions (20:05)\n- PRICE KPTI: all-NaN columns (20:05)\n- prices stale for KPTI: no complete 1h bar (20:05)\n\nCHART LINES (1)\nNVDA\n- NVDA line 1 (hline) touched from above: close 129.65, level 128.56 (22:05)\n\nInformation only. IPOS places no orders.", "event_ids": ["595294a7...", "36f176b8...", "a8bdb36a...", "d24d9e6a...", "8eef65af..."], "part": 1, "parts": 1}
```
(`event_ids` shortened here; the file holds the full 64-character ids.)

## Notes
- The universe bind is a single-file bind on `/mnt/c` (9p). An editor that replaces the file (new inode) can leave the container on the old copy; edit in place or `docker compose restart ipos-watch`. The container sees the file as `-rwxrwxrwx`, read-only mount.
- Purge cut is `observed_at`, not `created_at`.
