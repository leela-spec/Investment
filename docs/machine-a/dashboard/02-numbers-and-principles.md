---
type: Specification
id: DASH-MODEL
title: "Numbers and design principles behind the dashboard"
description: "Gives the score chain the dashboard draws and the principles that shaped it, and points to the single owner of the formulas."
tags: [ipos, machine-a, dashboard, model, principles]
status: draft
---

# Numbers and principles

Formulas live in one file: [01_METHOD_EXPLAINED.md](../research-pack/01_METHOD_EXPLAINED.md). This file keeps only the chain and the reasons.

## Invariants

- [P0] The dashboard draws stored numbers. It never recomputes a score.
- [P0] Higher score always means more supportive of risk.
- [P1] Every aggregate must be decomposable back to the inputs that produced it.

## The chain

| Level | Count | What it is | Range |
|---|---|---|---|
| Input series | 22 | one weekly value per measurement | raw units |
| Indicator score | 22 | the value against its own 2 to 3 year history | 0 to 100 |
| Module score | 8 | weighted mean of its indicator scores | 0 to 100 |
| Base risk budget | 1 | equal-weight mean of the 8 modules | 0 to 100 |
| Regime scaler | 1 | label from S&P 500 closes, scales the budget | 0.4 to 1.0 |
| Risk budget | 1 | base budget times the scaler | 0 to 100 |
| Stance tilt | 8 | (module score - 50) / 50 | -1 to +1 |
| Confidence | 1 | data freshness and score stability | 0 to 100 |

## Why it is built this way

| Principle | Reason | Consequence for the dashboard |
|---|---|---|
| Continuous scores, no traffic lights | a light hides how close a value is to its threshold | use continuous color scales and show the number |
| Score against own history | series with different units become comparable | one shared 0 to 100 axis works across all inputs |
| Equal module weights | first-version default, never tuned | show contributions, so a later weight change is visible |
| Code computes, an LLM narrates | numbers must be reproducible | the dashboard has no LLM-written numbers |
| Store the inputs of every result | the report must explain a change | views can show "because" tables |

## What is known to be weak

- The weights and the regime scaler values were never reviewed by the owner.
- A backtest found the scaler acts like a fixed half position ([E10](../findings.md#evidence-ledger)).
- Nine inputs are placeholders until the FRED key is set. The owner ruled this acceptable for now.

## Failure guards

- Do not copy a formula into this bundle. Link the owner.
- Do not present a module score without its member scores one click away.
- Do not draw the risk budget without the regime scaler next to it.
