RUN-12: design how the alert pipeline tracks every registry indicator and the 126 market rules (owner decision D17). Design only: write one spec file and one findings file; change no code and run no service. Model: Sonnet.

READ (in this order; use qmd as described in the run rules; read slices, not whole folders)
1. /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/ASSUMPTIONS.md: D10, D15, D17 and DF1-DF14.
2. /mnt/c/GitDev/Investment/configs/registry.yaml: all 22 indicators (series_id, source, frequency, module, transform), and how the weekly pipeline loads them (ipos/etl/pull.py, fred.py, yahoo.py, dbnomics.py, ustreasury.py; ipos/warehouse).
3. /mnt/c/GitDev/Investment/ipos/advisor/rule_engine.py: `AdvisorState`, the rulebooks, how rules read module scores and indicator scores, `_rule(...)` definitions; what the weekly run would need to call it (ipos/run.py, ipos/aggregate/). Note that the weekly pipeline does not call it today (PROJECT_STATE.md:10).
4. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/rule-catalogue-full.md (37 per-symbol rules; which need OHLCV, volume or only a close series).
5. The alert pipeline as built:
   - /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/index.md, INTERACTIONS.md, event-store.md (Event families), digest-sender.md (layout);
   - ipos/alerts/models.py, price.py, rules.py (interfaces only).
6. Data freshness: /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/H1_next_quick_wins.md rank 2. 9 of 22 indicators are frozen synthetic values without a FRED key.
7. The dashboard as it exists: ipos/report/ (report.html, explorer.html generator: scripts/build_explorer.py) and any dashboard plan (qmd search "dashboard" in ipos-authority and ipos-former-blueprints).

DESIGN QUESTIONS (answer each with evidence path:line)
Q1 Classify the 22 indicators:
- (a) Price series with daily OHLCV on Yahoo (indices, ETFs, VIX, oil): technical rules apply.
- (b) Close-only daily series (yields, spreads, FX index, Fed funds): which close-only rules apply, e.g. MA200 state, MA50/200, RSI on close, percentile or z-score breaks.
- (c) Weekly or monthly series (NFCI, WALCL, UMCSENT): which rules, on which cadence.
Give one row per indicator: data source and update time, and whether a fresh value exists today without a FRED key.
Q2 The 126 market rules:
- Can `rule_engine` run on data the alert pipeline can fetch itself, or does it need the weekly pipeline's module scores? Give the smallest correct wiring:
  - (i) run it inside the weekly pipeline and write its fired rules into the alert event store as family `MACRO_RULE`; or
  - (ii) compute module scores in the alert service.
- Recommend one, with reasons and risks (no duplicate scoring logic; "code computes, LLM narrates").
Q3 Event families and the digest:
- New families (`MACRO_RULE`, `INDICATOR_RULE`).
- Dedupe keys and cadence: a weekly rule fires at most once per week.
- How the hourly digest shows them without noise (proposal: a weekly section, and only state changes).
Q4 Dashboard feed (D15):
- The smallest output the existing IPOS dashboard/report can read: for example a `rule_states.json` snapshot or a Postgres view.
- Who writes it and when.
- What the owner sees.
Q5 Universe and data:
- Do registry indices that are also tradable symbols (e.g. ^GSPC, ^GDAXI) belong in `alert_universe.yaml` or in a separate `indicator_universe.yaml`? Choose one.
- How fetches are shared, so Yahoo is not hit twice.

WRITE
1. /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/indicator-and-macro-tracking.md: a module spec in the house format.
   - Copy the section skeleton of /mnt/c/GitDev/Investment/05_blueprint/specs/chart-alerts/rule-evaluator.md: frontmatter, requirements with EARS/MUST and [P0]-[P3], input and output contracts, failure modes, process, interfaces with new edge IDs continuing after E21, tests as proposed_unexecuted, config, open items, failure guard.
   - Include a build plan as waves, each sized for one build run, with "done when" checks.
2. /mnt/c/GitDev/Investment/05_blueprint/research/2026-12-07-chart-level-alerting/findings/I1_indicator_tracking_design.md: the Q1-Q5 answers with evidence, the indicator table, and the rejected options with reasons.

Reply with one line: RUN-12 OK <waves> waves, <n> indicators classified.
