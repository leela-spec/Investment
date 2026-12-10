RUN-09: operator fixes. Small, exact changes, each with a test. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md (all rows).
- /mnt/c/GitDev/Investment/ipos/alerts/digest.py, ops.py, config.py, cli.py
- /mnt/c/GitDev/Investment/deploy/chart-alerts/compose.yaml and ipos-watch/Dockerfile
- /mnt/c/GitDev/Investment/pyproject.toml

CHANGES
F1 Telegram outbox log (owner: "for everything Telegram should do, just create log files"):
- While no token is set, DIGEST appends one JSON line per would-be Bot API call to `/app-data/telegram-outbox.jsonl`:
  `{"ts_utc", "method": "sendMessage", "chat_id": "<unset>", "parse_mode", "text", "event_ids", "part", "parts"}`.
  - Text goes in full.
  - No token or chat id value is ever written (a placeholder only).
- Keep the human-readable dry-run `.md` file.
- Add a CLI command `outbox-tail [-n N]` that prints the last N entries.
F2 Run label in dry-run mode:
- A run that wrote a dry-run digest with new events and no failure ends `SENT_DRY_RUN`.
- Add `SENT_DRY_RUN` to the allowed terminal states in code and in the schema CHECK (an idempotent ALTER in schema.sql).
- `SUPPRESSED` stays for "nothing new".
F3 Backlog purge before the first real send:
- Add CLI `purge-unsent --before <UTC ISO>`. It marks unsent events older than the given time as `PURGED` (a new nullable column `purged_at`), so they are never sent. It deletes nothing.
- Dry-run digests skip purged events.
- One test.
F4 Universe as a mounted file:
- Compose mounts `/mnt/c/GitDev/Investment/configs/alert_universe.yaml` read-only at `/config/alert_universe.yaml`. This is a single read-only bind of a config file; no data lives on /mnt/c.
- config.py reads `ALERT_UNIVERSE_PATH` (default `/config/alert_universe.yaml`, falling back to the baked copy if absent).
- The Dockerfile keeps the baked copy as the fallback.
- OPS re-reads the file at the start of every run, so a symbol-list change needs no rebuild.
F5 Declare the libraries the Windows IPOS jobs need (RL-16):
- In pyproject.toml `[project].dependencies`, add exactly: `yfinance==1.7.0`, `ta-lib==0.7.1`, `scipy==1.18.1`, `scikit-learn==1.9.1`, `python-dotenv` (no pin: take the version installed in the Windows venv from `/mnt/c/GitDev/Investment/.venv/Lib/site-packages/python_dotenv-*.dist-info` and pin it).
- Do not run uv sync, uv lock or uv run inside the repo. The orchestrator updates the lock and the Windows env afterwards.

TESTS AND RUN
1. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts` passes completely.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose up -d ipos-watch`
3. `docker compose run --rm ipos-watch python -m ipos.alerts.cli digest-once`, then `... outbox-tail -n 2`. Show the output.

REPORT runs-out/RUN-09.md: file:line per change F1-F5, the pytest summary, the outputs of step 3. Reply with one line: RUN-09 OK <passed>/<total>.
