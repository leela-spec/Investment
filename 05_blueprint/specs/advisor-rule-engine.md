---
type: Specification
id: IPOS-SPEC-ADVISOR-001
title: "Macro rule advisor"
description: "Contract of the deterministic rule engine that turns the weekly module and regime state into a posture, stance tilts and a rule audit trail."
tags: [ipos, spec, quant-engine, advisor]
status: draft
---

# Macro rule advisor

**Bottom line:** The advisor applies the seminar rules to one week of already computed scores and returns a posture label, stance tilts and the list of rules that fired or were skipped. It computes nothing from raw data and fetches nothing. Its output is decision support, never an order.

| Field | In one line | Go to |
|---|---|---|
| Purpose | Apply the seminar rulebooks to the weekly state and show which rules fired, which could not be evaluated, and what posture results | |
| Open | Whether the advisor joins the weekly run is an operator decision. Registry coverage and checklist steps are tracked as state. | [COMPONENT_LEDGER.md](COMPONENT_LEDGER.md) row ADVISOR |
| User stories | none recorded | |
| Owns / Does not own | Owns rule predicates, contradiction triggers, tilt arithmetic, posture label. Does not own module scores, regime label, `RISK_SCALER` or the indicator registry. | [regime.py](../../ipos/aggregate/regime.py), [registry.yaml](../../configs/registry.yaml) |
| Neighbours | Receives the weekly aggregate state (modules, indicators, regime, contradictions). Hands a verdict to the report writer or the backtester. | [snapshot.json contract](../../ipos/export/snapshot.py) |
| Build | Code path, rule count, test status: see ledger. | [rule_engine.py](../../ipos/advisor/rule_engine.py) |
| Verified by | none recorded | |

## Rules

- **[P0] Determinism:** The same `AdvisorState` always yields the same `AdvisorVerdict`. No clock, no network, no randomness.
- **[P0] Fail-degraded:** A rule whose inputs are missing or whose predicate raises returns `None`. The engine lists it in `skipped_rules`. The engine never counts it as fired and never counts it as passed.
- **[P0] No numbers from the LLM:** Tilts, posture and confidence come from code. Narration uses `summarize()` output only.
- **[P0] Show the skip count:** Any display of the posture shows the skipped-rule count and the confidence beside it.
- **[P1] One owner for the risk scaler:** `RISK_SCALER` is owned by `ipos/aggregate/regime.py`. The advisor reads that value and holds no second copy.
- **[P1] Contradictions damp, never add:** A fired contradiction trigger scales tilts down. It adds no directional tilt.
- **[P2] Registry-gated rules:** A rule that needs an indicator absent from the active registry is skipped by design until the registry carries it.

## Input contract

`AdvisorState` (defined in `ipos/advisor/rule_engine.py`). One instance per as-of week.

| Field | Meaning | Source |
|---|---|---|
| `as_of` | Week date | weekly run |
| `module_scores`, `module_confidence`, `module_spread` | Per-module score 0-100, confidence, member spread | `agg_module` |
| `indicator_scores`, `indicator_values` | Per-indicator score and raw value | `snapshot.json` indicators |
| `regime`, `regime_confidence` | `CHOPPY`, `TRENDY`, `MOMENTUM` or `UNCERTAIN`, and its confidence | `agg_regime` |
| `portfolio_weights` | Current weights, optional | portfolio ledger |
| `contradictions` | Contradictions already flagged by the aggregate step | `agg` contradictions |

## Output contract

`AdvisorVerdict`.

| Field | Meaning |
|---|---|
| `posture` | `RISK_ON`, `NEUTRAL`, `DEFENSIVE` or `HEDGED` |
| `tilts` | One value per stance dimension, bounded to [-1, +1] after regime damping |
| `regime_risk_scaler` | Scaler for the regime, from `RISK_SCALER` |
| `fired_rules` | Rule id, name, severity, rulebook |
| `skipped_rules` | Rule ids that could not be evaluated |
| `process_checklist` | The 44 process steps with `ok` true, false or `None` |
| `confidence` | 0-100, reduced when regime confidence is low or when more than 25% of rules are skipped |
| `notes` | Count of contradictions fired |

## Assumptions

1. **[P1]** The weekly aggregate state is real data. The advisor cannot detect a stale or synthetic series behind a score.
2. **[P1]** The seminar rulebooks, not the operator's own research, define the rules. Rule thresholds are the seminar's.
3. **[P1]** A base tilt of `(module score - 50) / 50` per module is a valid starting point. Rules then add bounded deltas.
4. **[P2]** Regime damping factors (`CHOPPY` 0.6, `TRENDY` 1.0, `MOMENTUM` 0.85, `UNCERTAIN` 0.4) are fixed constants, not fitted.
5. **[P2]** A process step with a constant-true predicate carries no information. Such a step is a placeholder.

## Value test

Target criteria. Measured answers go to the ledger.

| Criterion | Target |
|---|---|
| Adds value? | The verdict changes or confirms an operator decision that the scores alone would not. |
| Ceremony? | Every rule and every checklist step can fail. A step that cannot fail is ceremony and gets removed or given a real predicate. |
| Efficient? | One pure function call per week over in-memory state. |
| Integrated? | Its output appears in the weekly report or in the backtest. Unintegrated output is not value. |
| Architecture fit | Runs after the aggregate step and before the report. It reads state and writes nothing to the warehouse. |

## Failure guard

[P0] Never report a posture without its skipped-rule count and confidence. A posture built mostly from skipped rules is the regime scores restated, not seminar guidance.
