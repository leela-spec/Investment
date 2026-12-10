---
type: Specification
id: DASH-PLAYBOOK
title: "Role of the playbook rules in the evaluation"
description: "Explains what the playbook rules would add to the scores, what they cannot add, what they would look like, and the test that decides."
tags: [ipos, machine-a, dashboard, playbook, advisor]
status: draft
---

# Role of the playbook rules

Phases and gates: [playbook-integration-plan.md](../playbook-integration-plan.md). Picture: [playbook-value.html](../playbook-value.html).

## Conclusion

- [P0] The rules re-express information that the 22 scores already hold. They add readable reasons, cross-series conditions and the owner's own framework. They add new information only when new inputs are added.
- [P0] The value is unproven. A shadow run and a backtest decide it before any effect on the budget.

## Evidence

Measured 2026-12-10 by running the existing advisor code read-only on the 2026-12-04 state.

| Fact | Value |
|---|---|
| Advisor rules | 126 |
| Fired / false / not evaluated | 9 / 38 / 79 |
| Series the rules refer to that are not among the 22 | 63 (60 are in the candidate registry) |
| Fired rules that read only existing scores or values | 6 of the 9 (R001, R003, R038, R064, R071, R111), checked in the rule code; R092 flags missing data; R013 and R046 not checked |
| Rules evaluated per rulebook (of total) | Equity 6 of 18, Rates 8 of 18, Credit 7 of 16, FX 6 of 14, Commodities 10 of 12, Positioning 1 of 14, Macro 5 of 18, Liquidity 4 of 16 |
| High-severity fired rules resting on a placeholder input | 2 of 3 (R038 and R064 read the placeholder `HY_OAS`) |

Reading: a rule such as R003 "VIX elevated stress" is the VIX score at 30 or below. That is the score with a name.

## What the rules add

| Tier | Adds | New information? | Cost |
|---|---|---|---|
| 1 Explain | a named reason per verdict ("R038 HY spreads widening") | no | low |
| 2 Interact | conditions across series, for example USD strong and credit stressed (R064), or a raw-value threshold such as an inverted curve | little: the same inputs, combined | medium |
| 3 Widen | the seminar's own indicators that the 22 lack: ISM, breadth, put/call, positioning, funding spreads | yes | highest: new sources, checks |

## What it would look like

Each module block in the report gains a line of fired rules and one coverage line, for example:

```
Credit   score 47   direction flat   confidence 52
  rules fired: R038 HY spreads widening (high), R046 module split (low)
  coverage: 7 of 16 credit rules could be evaluated; 9 need inputs not yet added
```

## Decision test

The playbook is wired into the numbers only if all hold:

- The owner has seen the rule-to-source map and accepts it.
- A shadow run shows the rules add something the contradictions engine does not.
- A backtest of the advisor overlay beats the module tilts on drawdown or risk-adjusted return.

## Failure guards

- Do not let rule tilts replace module tilts. Both start from the same scores and would count one signal twice.
- Do not show "rules fired" without the count of rules not evaluated.
- Do not trust a rule hit that reads a placeholder input.
