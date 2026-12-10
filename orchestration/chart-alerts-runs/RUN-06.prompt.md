RUN-06: operator-view checks. (A) Confirm the guessed Yahoo tickers. (B) Place clearly marked test lines in TickView and prove the pipeline evaluates them correctly.

PART A: ticker check (file: /mnt/c/GitDev/Investment/configs/alert_universe.yaml)
- For each entry with `needs_owner_check: true`, fetch Yahoo metadata in WSL:
  `uv run --no-project --python 3.12 --with yfinance==1.8.0 python -c "import yfinance as yf; t=yf.Ticker('<SYM>'); i=t.info; print(i.get('longName'), i.get('exchange'), i.get('currency'), i.get('quoteType'))"`
  Batch all symbols in one Python script, not one process each.
- Compare with the instrument name at the cited line of /mnt/c/GitDev/Investment/configs/portfolio_mapping.yaml.
- Set `needs_owner_check: false` only when Yahoo's longName clearly names the same company AND the exchange fits the calendar (NMS, NGM or NCM for XNAS; NYQ for XNYS; GER or XETRA for XETR). Edit the YAML line in place and keep the comments.
- Leave every other entry flagged, and add a short comment with the reason. NVO stays flagged: the holding is the Danish share.
- Never add or remove entries.

PART B: test lines in TickView
1. Read how TickView stores drawings at the pinned commit: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/C2_tickview_integration_surface.md section 2, plus `docker exec ipos-alerts-tickview-1 python -c "import inspect, tickview.logic.cache as c; print(inspect.signature(c.add_drawing))"` (adjust the module path if the container layout differs; find it with `docker exec ipos-alerts-tickview-1 find / -name cache.py -path '*logic*' 2>/dev/null`).
2. Add test drawings through TickView's own `add_drawing` function inside the tickview container. Never write raw SQL into its database.
   - For each of NVDA, SAP.DE and ^GDAXI (source `yahoo`, timeframe `1D`, color red), add two drawings:
     - an `hline` 1.0% below the latest daily close;
     - a `trend` through the two lowest daily lows of the last 30 sessions (time = that session's bar time in UTC seconds, price = that low).
   - Set `text` to `IPOS TEST - delete when done`.
   - Take the prices from the IPOS database bars: `docker compose run --rm ipos-watch python -c ...` using the existing ipos.alerts db helpers, or from the real CSV fixtures if the DB has no newer data.
3. Run `cd /mnt/c/GitDev/Investment/deploy/chart-alerts && docker compose run --rm ipos-watch python -m ipos.alerts.cli check-lines`. Expected: 6 active lines with values and states.
4. Independent check for each trend line: compute its expected value on the last 3 sessions yourself, by trading-day index between the two anchors (count sessions with exchange_calendars). Compare with check-lines (tolerance 0.01). One of the 3 sessions must follow a weekend.
5. Run `docker compose run --rm ipos-watch python -m ipos.alerts.cli run-once`, then `digest-once`. Show the dry-run digest file that results (it may hold no line events if no state changed; say so).
6. Leave the test drawings in place so the owner sees them in the browser (http://localhost:8095). Write the exact command that deletes them later (TickView's own delete function) into the report.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-06.md
- Part A: a table of symbol, Yahoo longName, exchange, verdict.
- Part B: the drawings added (symbol, kind, points), the check-lines output, the independent comparison table, the digest file text, and the delete command.

Change no other file. Reply with one line: RUN-06 OK <confirmed tickers>/<23>, lines ok=<n>/6.
