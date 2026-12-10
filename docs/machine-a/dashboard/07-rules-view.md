---
type: Specification
id: DASH-RULEVIEW
title: "Rules module: which playbook rules are active now"
description: "Defines a dashboard module that shows which rules fire this week, a signed rules stance from minus 100 to plus 100, a separate danger flag and the coverage of rules that could be evaluated."
tags: [ipos, machine-a, dashboard, playbook, rules, view]
status: draft
---

# Rules module (view V9)

Source of the rules: [06-playbook-role.md](06-playbook-role.md). Picture: [playbook-value.html](../playbook-value.html#9-a-rules-module-with-a-signed-stance).

## Invariants

- [P0] The module shows three readings side by side: stance, danger, coverage. It never merges them into one number.
- [P0] A danger flag is never cancelled by favorable rules.
- [P0] Coverage is always printed next to stance and danger.
- [P1] Zero means "no rule points either way". It never means "all is well".
- [P1] A rule hit that reads a placeholder input carries the placeholder mark.

## The three readings

| Reading | Range | Computed from | Meaning |
|---|---|---|---|
| Rules stance | -100 to +100 | severity-weighted fired rules, favorable minus danger, divided by the total severity weight of all rules that could be evaluated | negative: danger pressure; positive: favorable pressure; 0: balanced or silent |
| Danger flag | none, low, med, high | the highest severity among fired danger rules | something dangerous is active, even if the stance is near zero |
| Coverage | 0 to 100 percent | rules evaluated divided by 126 | how much of the playbook the 22 inputs can speak to |

Severity weights: low 1, med 2, high 3 (the weights used by the existing advisor labels). The owner may change them (D6).

## Worked example, 2026-12-04 (shadow run, placeholder inputs included)

| Item | Value |
|---|---|
| Fired favorable rules | R001, R071, R111 (low): weight 3 |
| Fired danger rules | R003, R038, R064 (high), R013, R046 (low): weight 11 |
| Evaluated rules | 47 of 126; total severity weight 80 |
| Rules stance | (3 - 11) / 80 x 100 = -10 |
| Danger flag | high (three high-severity rules fired; two of them read the placeholder HY spread series) |
| Coverage | 37% |

Reading: pressure is mildly negative overall, but three high-severity dangers are active. A single netted number (-10) would hide that. R092 flags missing positioning data and carries no weight.

## Why not one number

| Option | Range | Problem |
|---|---|---|
| A one score 0 to 100 | 0 danger, 100 favorable | 50 has no clear meaning; danger and silence look the same |
| B one score -100 to +100, normalized by fired rules | the example gives -57 | one fired low rule gives +100 or -100; unstable |
| C stance, danger flag and coverage (recommended) | -10, high, 37% | three readings to learn, but each is stable and honest |

## Where it appears

| Place | Content |
|---|---|
| Header strip of the report | stance, danger flag, coverage, as three small numbers |
| Per module block | the rules fired for that module with severity |
| Time charts | markers where a rule started or stopped firing; the stance as a thin line under the budget |
| Rules table | every fired rule: id, name, severity, direction, inputs read, placeholder mark |

## Failure guards

- Do not show the stance without the danger flag and coverage.
- Do not scale the stance by fired rules only. A quiet week would swing to the extremes.
- Do not call 0 "neutral and healthy". It can mean that no rule could be evaluated.
- Do not let the stance enter the risk budget until the playbook gate in [06-playbook-role.md](06-playbook-role.md) passes.
