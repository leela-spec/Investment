---
type: Evidence
id: IPOS-SPEC-REVIEW-P0-DRIFT
title: "Spec review Phase 0: handover premises checked against the repo"
description: "Which premises of HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md still hold on 2026-12-10, with the command or artifact behind each."
status: current
as_of: 2026-12-10
---

# Phase 0 drift audit

**Bottom line:** The ledger's numbers reproduce. Three premises have drifted: the backtest tests a different classifier input than production, the advisor silently drops 5 rules, and Telegram now has a second sender. None blocks the review. Each changes what a run must measure.

Measured by `orchestration/spec-review/phase0/p0_checks.py` -> `p0_checks.json` (run 2026-12-10T14:27:54Z, Python 3.12.13 from the repo `.venv`, warehouse `read_only=True`). Other rows name their command.

## Premises that hold

| ID | Premise | Measured |
|---|---|---|
| H1 | Backtest accuracy about 22.9%, suppression about 38%, average exposure about 52% | 22.86%, 38.19%, 0.5214 (`p0_checks.json` `backtest.rerun_default_params_no_highs_lows`) |
| H2 | No transaction-cost parameter | `run_backtest` signature has none (`backtest.run_backtest_signature`) |
| H3 | 126 rules, 79 skipped on the 2026-12-04 snapshot, 37 constant-true steps | 126 / 79 / 37 (`advisor.*`) |
| H4 | `RISK_SCALER` defined twice | `ipos/aggregate/regime.py:25`, `ipos/advisor/rule_engine.py:43` |
| H5 | Default digest carries Batch 1 tickets and value figures | 15 ticket lines and value tokens in each of the last 3 digests (`telegram.per_report`); contents not printed |
| H6 | `dispatch_weekly_digest(dry_run=True)` sends nothing | `ipos/export/telegram.py:290-293` returns before `send_telegram_message` |
| H7 | All paths named in the four prompts exist | `ls` of each path, 2026-12-10 |

## Premises that drifted

| ID | Drift | Evidence | Consequence for the review |
|---|---|---|---|
| D1 | A second Telegram sender exists: `ipos/alerts/sender.py` (chart alerts, 2026-12-09), "same call as `ipos.export.telegram.send_telegram_message`". | `ipos/alerts/sender.py:1-3` | Telegram verdict gains an option: merge into one sender. SR-T1 inventories both. |
| D2 | No real Telegram send is recorded in either path. Chart alerts ran dry only ("TELEGRAM_BOT_TOKEN is empty"); its real send is test T-DIGEST-09, still open. | `orchestration/chart-alerts-runs/runs-out/RUN-04.md:60`; `05_blueprint/specs/chart-alerts/digest-sender.md:132`; grep for `SENT`/`message_id`/`real send` in `runs-out/` found no send | The Markdown-rejection question stays untested in both paths. |
| D3 | Production classifies from weekly OHLC (`fact_ohlc`, highs and lows) and falls back to closes only when OHLC is missing. The 12-07 smoke run and handover step 1 feed closes only. | `ipos/aggregate/regime.py:262-273` (`classify_from_db`); `fact_ohlc` holds SPX daily OHLC 1970-01-02 to 2026-12-04, 9 vintages | The 22.86% / 38.19% figures describe the fallback classifier, not production. SR-B1 must run the production input path. |
| D4 | The "real vintages only" filter removes nothing: 0 synthetic rows of 2,971 SPX rows in `fact_weekly`. | `backtest.spx_rows_synthetic` | Keep the filter; it is not a finding. |
| D5 | `time_in_market_pct` counts weeks with budget above the floor (0.15), not weeks with budget above 0. Exposure is never 0. The dataclass comment says "> 0". | `ipos/backtest/engine.py:70` vs `:279`; `format_report` already prints "time above floor" (`:327`) | 99.53% "time in market" means "above floor". Reports must say so. |
| D6 | 5 spread rules (R013, R036, R046, R063, R077) read `module_spread.get(...) or 0`. With no spread input they return False (not fired) instead of None (skipped). Spec rule P0 Fail-degraded requires skipped. | `ipos/advisor/rule_engine.py:166,254,291,348,394`; `advisor.rules_fired_only_when_spread_supplied` | The real skip count is 79 plus 5 silent. SR-A1 checks whether the aggregate step produces a spread at all. |
| D7 | No `ipos` module reads `registry_120.yaml`. A promotion script exists: `scripts/promote_registry.py`. Active registry 22 entries, candidate 120. | `grep -rn registry_120 --include=*.py --include=*.ps1 --include=*.yaml .` | "Adopt the 120 registry" means running a promotion, not a code switch. SR-A1 names which promotions unblock which skipped rules. |
| D8 | The regime classifier now has a second consumer: chart-alert rules (`ipos/alerts/rules/derive.py:15,252`, C8). | grep `classify_history` in `ipos` | The backtest verdict now also bears on the alert rules. |
| D9 | 107 files outside `Sources/`, `docs/architecture/openclaw_research/` and `05_blueprint/research/` still name Karakeep. | `grep -rliE karakeep --include=*.py --include=*.md --include=*.yaml --include=*.toml --include=*.ps1 .` minus those folders | SR-K1 must group by category, not list one by one. |
| D10 | The ledger's evidence script lives in another session's temp scratchpad. | `COMPONENT_LEDGER.md` "Commands behind the wiring column" | Ledger rows get re-pointed to scripts under `orchestration/spec-review/`. |

## Orchestrator estimate, not measured

Linear estimate: a constant 52% exposure would cut the 56.24% drawdown to about 29%. The scaler reached 34.76%. If the measured exposure-matched baseline confirms this, the scaler did worse than simply holding less on this input. SR-B1 measures it, on both input paths. This line is a hypothesis for the card, not a result.
