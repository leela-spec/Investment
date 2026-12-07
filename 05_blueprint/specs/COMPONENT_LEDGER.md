---
type: Ledger
id: IPOS-LEDGER-COMPONENTS-001
title: "Built-but-unwired component ledger"
description: "Measured state of the rule advisor, backtester, Telegram digest and Karakeep connector: wired or not, tested or not, valuable or not."
tags: [ipos, ledger, state, quant-engine]
status: draft
---

# Built-but-unwired component ledger

**Bottom line:** None of the four components runs in the weekly pipeline. One of them (the backtester) already produced a finding that matters for the regime scaler. This file holds measured state. The specs hold the contract. State here carries a date and the command that produced it.

State as of 2026-12-07. Re-measure before relying on any row.

## Wiring and evidence

| Component | Spec | Wired into weekly run | Tests | Last real run | Evidence level |
|---|---|---|---|---|---|
| ADVISOR | [advisor-rule-engine.md](advisor-rule-engine.md) | No | none | Scratch run on the 2026-12-04 snapshot | Smoke run only |
| BACKTEST | [backtester.md](backtester.md) | No | none | Scratch run on SPX weekly closes, real vintages only | Smoke run only |
| TELEGRAM | [telegram-digest.md](telegram-digest.md) | No | none | Dry run on the 2026-12-04 `report.md`, 2,116 characters, nothing sent | Dry run only |
| KARAKEEP | none, retired | No | `tests/test_karakeep_adapter.py` (fake client) | none | Retired by ADR-003 |

Commands behind the wiring column:

- `grep -rlE "rule_engine|backtest|export.telegram|etl.karakeep" tests ipos --include=*.py` lists `ipos/backtest/engine.py` (imports the advisor) and `tests/test_karakeep_adapter.py`. No file imports the backtester, the Telegram module or the Karakeep connector.
- The smoke script sits outside the repo: `C:\Users\gehma\AppData\Local\Temp\claude\5380db6ccb48ef4d\0a91a611-854e-45e0-874b-acda95a16423\scratchpad\smoke_unwired.py`. It reads the warehouse read-only.

## Measured findings

| Component | Finding | Command or source |
|---|---|---|
| ADVISOR | 126 rule ids. On the 2026-12-04 snapshot, 79 rules were skipped for missing registry indicators. | `grep -o '"R[0-9]\{3\}[A-Za-z0-9_]*"' ipos/advisor/rule_engine.py \| sort -u \| wc -l` returns 126. Skip count from the smoke script. |
| ADVISOR | 37 of 44 process steps are `lambda s: True` and cannot fail. | `grep -c "lambda s: True" ipos/advisor/rule_engine.py` returns 37. |
| ADVISOR | `RISK_SCALER` is defined twice with equal values: `ipos/aggregate/regime.py:25` and `ipos/advisor/rule_engine.py:43`. Spec rule P1 requires one owner. | `grep -n "RISK_SCALER *=" ipos/aggregate/regime.py ipos/advisor/rule_engine.py` |
| BACKTEST | Regime accuracy about 22.9% against the engine's own realized label. The reported drawdown suppression of about 38% coincides with an average exposure near 52%. | Smoke script, 2026-12-07. Re-run before citing. |
| BACKTEST | No transaction-cost parameter exists. | `ipos/backtest/engine.py` signature of `run_backtest` |
| TELEGRAM | The default digest includes Batch 1 ticket lines (broker, instrument name, shares, limit, value) and cash totals. Spec rule P0 forbids that by default. | Dry run on the real `report.md`, 2026-12-07 |
| TELEGRAM | Credentials are placeholders in `.env.example`. No send has been recorded. | `.env.example` |
| KARAKEEP | ADR-003 cites `tests/test_karakeep_ingest.py`. That file does not exist. | `ls tests` |
| KARAKEEP | The replacement intake stack named in ADR-003 (Docling, Trafilatura) appears in no code and not in `pyproject.toml`. | `grep -rniE "docling\|trafilatura" ipos pyproject.toml` |

## Value verdicts

Short answers. A verdict changes only with new evidence.

| Component | Adds value? | Ceremony? | Efficient? | Integrated? | Fit in the architecture |
|---|---|---|---|---|---|
| ADVISOR | Yes in principle: the only code that applies the seminar rules | The 37 constant-true steps are ceremony. The rules are not. | Pure function, runtime not measured | No | After aggregate, before report. 79 skipped rules block most of its value until the 120-indicator registry is adopted. |
| BACKTEST | Highest: it tests the regime scaler that Lane A rests on | No | Runs on a few thousand weekly rows, runtime not measured | No | Monthly offline job outside the weekly path |
| TELEGRAM | Low: convenience, not decision value | Unclear until a send is recorded | Not assessed | No | Last step after `report.md`, fail-open, opt-in for tickets |
| KARAKEEP | None | Yes, per ADR-003 | n/a | No | None |

## Dispositions

| Component | Disposition | Owner of the decision |
|---|---|---|
| ADVISOR | Open: wire after the registry decision, or park | Operator |
| BACKTEST | Open: add tests and a cost parameter, then judge the scaler | Operator |
| TELEGRAM | Open: decide ticket privacy, then one recorded real send, or park | Operator |
| KARAKEEP | Retired per [ADR-003](../decisions/ADR-003_RETIREMENT_OF_KARAKEEP_AND_EVALUATION_OF_ACTIVEPIECES.md). Connector code and its test await a delete decision. Stale ROADMAP step 1 awaits correction. | Operator |

## Failure guard

[P0] Update a row only with a dated command or artifact. A row that says "done" without an executed command is a claim, not state.
