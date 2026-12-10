RUN-09b: read every usable drawing the owner makes in TickView, including Fibonacci, on any timeframe. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/C4_tickview_drawing_kinds.md (kinds, fib storage and formula, scope).
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- /mnt/c/GitDev/Investment/ipos/alerts/lines.py, lineeval.py, events.py, models.py, schema.sql, cli.py and tests/alerts/test_lines.py, test_lineeval.py

RULES TO IMPLEMENT (record each as a new RULINGS.md row RL-17..RL-20, one table row each)
RL-17 Horizontal kinds are timeframe-independent.
- Read `hline`, `hray`, `fib` and `fibext` from any timeframe.
- `hray` keeps its domain from p1 (RL-02).
RL-18 Fibonacci.
- Each visible level in `options.levels` becomes its own horizontal sub-line with price `p2 + (p1 - p2) * L`, or `p1 + (p2 - p1) * L` when the drawing is reversed (C4 formula; read the reverse flag the way C4 names it).
- The domain runs from the earlier of the two anchor times onward.
- Sub-line identity: (`line_id`, `level`), e.g. `7@0.618`. Events, state and digest text name it as "fib 0.618".
- Hidden levels are ignored. The default level set is applied only if `options.levels` is missing.
RL-19 Sloped kinds (`trend`, `ray`, `extended`) count only when drawn on `1D`. TickView interpolates in bar-index space of the timeframe they were drawn on (C4), so a 1h-drawn slope cannot be mapped to daily sessions exactly. Such drawings are skipped with one SYSTEM line per drawing and day: "redraw on 1D to activate".
RL-20 Unsupported kinds (`channel`: pixel offsets; `pitchfork`; `rect`; text kinds; and so on) and symbols outside the universe are skipped:
- A universe symbol drawn with an unsupported kind gets one SYSTEM line per drawing and day.
- Non-universe symbols, such as `binance:BTCUSDT`, are skipped silently. They are counted in the LINES step result as `out_of_universe`.

CHANGES
- lines.py: kind handling per RL-17..RL-20; sub-line expansion for fib and fibext.
- Schema: identify a line by `(line_id, level)`. Use an idempotent migration, and keep the existing rows valid (`level` NULL for non-fib).
- lineeval.py, events.py, digest text: carry the sub-line identity through the event dedupe key and the text.
- Tests (with a fixture built from the real owner row 7 shape in C4: the fib on BTCUSDT 1h; and a synthetic NVDA 1D fib marked synthetic):
  - level prices equal the C4 formula, including reverse;
  - hidden levels are skipped;
  - a 1h hline is read;
  - a 1h trend is skipped with the SYSTEM line;
  - a non-universe symbol is counted and silent;
  - a fib level touch produces one event with the "fib 0.618" text.

RUN
1. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`: all tests pass.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose run --rm ipos-watch python -m ipos.alerts.cli run-once && docker compose run --rm ipos-watch python -m ipos.alerts.cli check-lines && docker compose up -d ipos-watch`

REPORT runs-out/RUN-09b.md:
- file:line per change;
- the pytest summary;
- the check-lines output;
- how the owner's three Binance drawings were treated.

Reply with one line: RUN-09b OK <passed>/<total>.
