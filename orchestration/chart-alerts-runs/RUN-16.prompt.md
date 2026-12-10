RUN-16: urgency levels for messages (owner decision D18). Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md: D17 and D18 rows.
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/event-store.md (Event fields), digest-sender.md (layout), operations.md (schedule), and indicator-and-macro-tracking.md section 3 (families).
- The code in ipos/alerts/ (events.py, digest.py, ops.py, rules.py) and the indicator code that the RUN-15 waves added.

DO
1. Spec: add a short new section "Urgency" to digest-sender.md with D18 as requirements: three levels IMMEDIATE, BUNDLE, SUMMARY; triggers; delivery per level; dedupe; and the rule that the dashboard shows states while messages show changes. Minimal exact edits.
2. Code:
   - an `urgency` column on events, set by a pure classifier function with the D18 triggers as a config table (DEFAULT values, owner-changeable):
     - major-index daily move of 3% or more;
     - VIX close above 30, or up 30% or more in a day;
     - a major index crossing MA200 on the daily close;
     - the 10y-2y curve changing sign;
     - HY spreads widening 50 bp or more in 5 sessions;
     - feed or service down more than 2 h.
   - IMMEDIATE events are sent at once (in dry-run: an outbox line and a separate dry-run file named `immediate-<UTC>.md`), not held for the hourly bundle.
   - SUMMARY events go into a daily digest after the US close (single-stock rule changes) and a weekly Saturday digest (macro and indicator trends).
   - BUNDLE stays hourly (lines).
3. Replay check (required by D18 before go-live):
   - a CLI `replay-urgency --years 5` that runs only the IMMEDIATE classifier over stored and freshly downloaded daily history (Yahoo; Treasury where available) for the major indices and VIX;
   - it prints how often each trigger would have fired per year;
   - it writes the table to /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/U1_urgency_replay.md.
   - Flag any trigger that fires more than about 12 times a year as too noisy, with a suggested threshold that would fire 2 to 6 times a year.
4. Tests:
   - each trigger at its boundary (just below and at the threshold);
   - IMMEDIATE is never delayed to the hourly bundle;
   - a re-run sends nothing twice.

RUN: tests as in the RUN-15 prompts (uv --no-project, all pass), rebuild and restart ipos-watch, then `docker compose run --rm ipos-watch python -m ipos.alerts.cli replay-urgency --years 5`.

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-16.md:
- file:line per change;
- the pytest summary;
- the replay table;
- the suggested threshold changes.

Reply with one line: RUN-16 OK <passed>/<total>.
