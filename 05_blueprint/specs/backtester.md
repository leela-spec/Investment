---
type: Specification
id: IPOS-SPEC-BACKTEST-001
title: "Regime backtester"
description: "Contract of the offline backtest that tests whether the regime classifier and risk scaler earn their keep on real price history."
tags: [ipos, spec, quant-engine, backtest]
status: draft
---

# Regime backtester

**Bottom line:** The backtester answers one question: does scaling exposure by regime beat holding the benchmark, after you account for how much of the time you held less? It reads weekly closes, reuses the production classifier, and prints a report. It changes no live parameter.

| Field | In one line | Go to |
|---|---|---|
| Purpose | Test whether the regime classifier and risk scaler earn their keep on real price history | |
| Open | Whether the result gates any live parameter change is an operator decision. Measured results are state. | [COMPONENT_LEDGER.md](COMPONENT_LEDGER.md) row BACKTEST |
| User stories | none recorded | |
| Owns / Does not own | Owns the realized-regime label, the metrics and the text report. Does not own the classifier, `RISK_SCALER` or the price data. | [regime.py](../../ipos/aggregate/regime.py) |
| Neighbours | Receives weekly benchmark closes (highs and lows optional) from the warehouse. Hands a `BacktestReport` to the operator. Optionally calls the advisor. | [advisor-rule-engine.md](advisor-rule-engine.md) |
| Build | Code path and test status: see ledger. | [engine.py](../../ipos/backtest/engine.py) |
| Verified by | none recorded | |

## Rules

- **[P0] Real vintages only:** The caller passes real observations. A series that includes synthetic vintages makes the report invalid.
- **[P0] Production classifier:** The backtest calls `classify_history` from `ipos/aggregate/regime.py`. It never carries a copy of the classifier.
- **[P0] No look-ahead:** The classifier sees data up to week `i`. Only the realized-regime label sees weeks `i+1` to `i+horizon`.
- **[P0] Report exposure with suppression:** Every drawdown-suppression figure appears next to `avg_risk_budget` and `time_in_market_pct`.
- **[P1] Deterministic:** The report is a pure function of the input series and parameters.
- **[P1] State the cost assumption:** The report states that transaction costs are zero while the engine has no cost parameter.

## Input contract

`run_backtest(dates, closes, highs=None, lows=None, benchmark="SPX", horizon=8, floor=0.15, rf_weekly=0.0)`

| Parameter | Meaning |
|---|---|
| `dates`, `closes` | Weekly benchmark series, same length, ascending |
| `highs`, `lows` | Optional, improve the classifier |
| `horizon` | Weeks forward used for the realized-regime label (default 8) |
| `floor` | Minimum risk budget (default 0.15) |
| `rf_weekly` | Weekly risk-free rate (default 0) |

## Output contract

`BacktestReport`.

| Part | Meaning |
|---|---|
| `regime_accuracy` | Hits, misses, ambiguous labels, accuracy %, confusion matrix, recall per regime |
| `static_metrics`, `scaled_metrics` | Return, volatility, Sharpe, Sortino, Calmar, max drawdown for buy-and-hold and for the regime-scaled exposure |
| `drawdown_suppression` | Static and scaled max drawdown, relative suppression, worst week, average risk budget, time in market |
| `notes` | Warnings the engine raises |

## Assumptions

1. **[P1]** The benchmark's weekly closes are a fair proxy for the operator's equity exposure.
2. **[P1]** The realized-regime label (net move at least 3%, volatility acceleration at least 1.25x, efficiency ratio at least 0.4) is a valid truth. The label is the engine's own definition, not an external one.
3. **[P1]** Exposure equals `base * regime.risk_scaler`, rebalanced weekly, with a floor.
4. **[P1]** Transaction costs and taxes are zero. No parameter exists for them.
5. **[P2]** The risk-free rate is zero unless the caller passes a value.
6. **[P2]** Accuracy is scored only where the realized label is classifiable. Ambiguous weeks are excluded from the denominator.

## Value test

Target criteria. Measured answers go to the ledger.

| Criterion | Target |
|---|---|
| Adds value? | The result tells the operator whether to keep, change or drop the regime scaler. |
| Ceremony? | A metric that cannot change a decision (for example a third risk-adjusted ratio) is ceremony. |
| Efficient? | Seconds on a few thousand weekly rows, run on demand. |
| Integrated? | Its result is cited by the decision that changes or keeps `RISK_SCALER`. A report nobody reads is not integrated. |
| Architecture fit | Offline job on the warehouse, outside the weekly path. It never writes to production tables. |

## Failure guard

[P0] Never report drawdown suppression without average exposure beside it, and never change a live parameter on a backtest alone. A scaler that holds half the position halves the drawdown without knowing anything about regimes.
