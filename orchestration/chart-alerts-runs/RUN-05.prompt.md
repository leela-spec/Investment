RUN-05: implement RULES (four playbook rules for every confirmed universe symbol) and unify indicators on the existing TA-Lib engine (critical path O4; ruling RL-07).

READ (only these)
1. /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md (RL-07, RL-12 and RL-13 are binding for this run; apply RL-12 in digest.py and RL-13 in price.py and lineeval.py, each with a test).
2. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/rule-evaluator.md lines 18-147 (rule catalogue at lines 60-90).
3. The playbook lines the catalogue cites:
   - /mnt/c/GitDev/Investment/04_playbook/modules/TECH_MOVING_AVERAGES.md lines 36-50.
   - /mnt/c/GitDev/Investment/04_playbook/modules/TECH_OSCILLATORS.md lines 30-45 and 84-90.
4. /mnt/c/GitDev/Investment/ipos/indicators/technical_engine.py and /mnt/c/GitDev/Investment/tests/test_m14_technical_engine.py.
5. The existing code in /mnt/c/GitDev/Investment/ipos/alerts/ (lineeval.py indicators, events.py, ops.py, cli.py).

WRITE / CHANGE
- `ipos/alerts/rules.py`:
  - Owns `RuleState` and the `rule_state` table.
  - The four catalogue rules exactly as written, with their DEFAULT notes (DF1-DF4): daily MA200, slow %K, completed weeks only, single close.
  - Weekly bars by ISO week, last session = group maximum (R-RULES-07).
  - Warm-up rule: no event before enough history.
  - Daily evaluation after each exchange's session close.
  - One SYMBOL_RULE event per state change, with the message texts from the catalogue table.
  - Step result.
- Indicators (RL-07):
  - Add TA-Lib to deploy/chart-alerts/ipos-watch/requirements.txt (exact pin with a Linux wheel for Python 3.12; verify with `uv pip install --dry-run`).
  - Copy `ipos/indicators/` into the image (Dockerfile).
  - LINEEVAL and RULES read MA50, MA200, RSI14, slow stochastic and ATR14 from `TechnicalEngine.compute_indicators`.
  - First add one test that compares the existing `lineeval` indicator functions with TA-Lib on the real NVDA fixture (tolerance 1e-6 relative after warm-up). Then remove the duplicate functions and keep that comparison as a regression test against TechnicalEngine.
- OPS: call RULES in the after-close slot that RUN-04 created (use its hook; do not redesign the scheduler).
- Tests (real fixtures):
  - each rule's state on the last fixture bar, cross-checked by an independent pandas calculation inside the test;
  - one event per transition;
  - no event during warm-up;
  - a partial week is excluded;
  - a re-run inserts nothing.

RUN (WSL; only this project's containers)
1. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt pytest tests/alerts`. All pass; never weaken a test.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db`.
3. Add a CLI command `rules-once [--seed]`, then run `docker compose run --rm ipos-watch python -m ipos.alerts.cli rules-once`. The first run seeds states and emits no events (the spec's seed rule). Print each symbol's four rule states.
4. `docker compose up -d ipos-watch`, then `docker compose ps`.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-05.md
- Files with line counts.
- The pytest summary.
- The TA-Lib comparison result.
- The rule states per symbol from step 3.
- Spec gaps (do not edit specs).

Reply with one line: RUN-05 OK <passed>/<total>, or RUN-05 BLOCKED: <reason>.
