RUN-10b: implement wave 2 of the full playbook rule catalogue. Model: Sonnet.

READ (only these)
- /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/rule-catalogue-full.md: sections 1 and 2 (requirements, computations) and the rows of the wave 2 rules in section 3. Section 5 lists wave 2 = RULE-TREND-STRUCT, RULE-TREND-BREAK, RULE-SYM-RETRACE, RULE-VOL-BREAKOUT, RULE-VOL-IMPULSE, RULE-TRL-RELHILO, RULE-TRL-DON14, RULE-TRL-DON10, RULE-TRL-POLICY.
- /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/RULINGS.md
- /mnt/c/GitDev/Investment/ipos/alerts/rules.py, schema.sql, models.py, events.py, digest.py and tests/alerts/test_rules.py (extend the existing RULES design: same RuleState, seeding, warm-up, cursor, event texts). Do not build a second rule engine.
- /mnt/c/GitDev/Investment/ipos/indicators/technical_engine.py: indicator source (RL-07). Add new indicator columns only through TechnicalEngine, or as named computations from catalogue section 2.

DO
- Implement exactly the wave 2 rules with the catalogue's formulas, parameters and DEFAULT values. Put every DEFAULT parameter in one config table in rules.py, named as in the catalogue, so the owner can change it later.
- Extend the rule-id CHECK in schema.sql (idempotent migration) and the rule list in rules.py.
- Side state (R-CAT-07) goes in a small table or JSON column owned by RULES, as the catalogue says.
- Event texts: one plain sentence per transition, naming the rule, symbol, value and threshold; Markdown-safe.
- Tests on the real fixtures (NVDA, SAP.DE, ^GDAXI), one per rule:
  - state on the last bar, cross-checked by an independent pandas calculation inside the test;
  - one event per transition;
  - no event during warm-up;
  - a re-run inserts nothing.
- No order, size or trade-execution fields. Trailing-stop rules report a level and a breach state only.

RUN
1. `cd /mnt/c/GitDev/Investment && uv run --no-project --python 3.12 --with-requirements deploy/chart-alerts/ipos-watch/requirements.txt --with jinja2 pytest tests/alerts`: all tests pass; never weaken a test.
2. `cd deploy/chart-alerts && docker compose build ipos-watch && docker compose run --rm ipos-watch python -m ipos.alerts.cli init-db && docker compose run --rm ipos-watch python -m ipos.alerts.cli rules-once && docker compose up -d ipos-watch`
3. Print the count of rule states per rule_id from the database (read-only query through the existing db helpers).

REPORT /mnt/c/GitDev/Investment/orchestration/chart-alerts-runs/runs-out/RUN-10b.md:
- rules implemented, with file:line;
- the DEFAULT config table;
- the pytest summary;
- the state counts per rule;
- any catalogue ambiguity and how you resolved it (no spec edits).

Reply with one line: RUN-10b OK <rules>/<9> <passed>/<total>.
