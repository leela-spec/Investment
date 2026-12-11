---
okf_version: "0.2"
type: Reference
id: MA-RULE-MAP
title: "Rule-to-source map of the 126 advisor rules"
description: "Which advisor rules come from the owner's seminar, which are project-made, which can run on today's 22 inputs and which need new inputs."
status: draft
as_of: 2026-12-10
tags: [ipos, machine-a, critical-path, E2, advisor, rules, provenance]
---

# Rule-to-source map of the 126 advisor rules

## Bottom line

29 cited; 14 clean, 13 unverified direction, 2 contradicting. Of the 126 advisor rules, 29 cite a seminar rule, but only the 14 clean ones rest on a verified seminar direction; 13 cite a seminar rule that gives no direction (`needs_verification`) and 2 oppose theirs. 88 are project-made and 9 more cannot be classified. Only 37 rules can run on the 22 inputs.

| Bucket | Meaning | Rules |
|---|---|---|
| A | seminar rule, evaluable on the 22 | 5 |
| B | seminar rule, needs new inputs | 22 |
| C | project-made, evaluable on the 22 | 28 |
| D | project-made, needs new inputs | 60 |
| U | cannot be classified, or contradicts its cited seminar rule | 11 |
| | total | 126 |

- Seminar-cited total: A + B + 2 contradicting (in U) = 29; A + B = 27. Project-made total: C + D = 88. Evaluable today: A + C + 4 evaluable U rules (R023, R112, R105, R106) = 37.
- The advisor header says its 126 rules "map 1:1 to the seminar text" (`ipos/advisor/rule_engine.py:2,19-22`). No rule carries a seminar id. The 126 rules in `03_extract/rules.jsonl` are different objects: 57 process, 27 portfolio, 23 module and 19 indicator rules, mostly about trend structure, gates and buybacks. Only 16 of them matter for the advisor's series.
- Of the 37 evaluable rules, 16 read at least one of the 9 frozen series (`data_state` in `series-trace.csv`), so those hits are indicative only.
- 74 rules lack exactly one input; one added series therefore unlocks them one at a time (see ranking).

Rows: [rule-map.csv](rule-map.csv) (126 rules), [rule-map-series.csv](rule-map-series.csv) (22 series).

## How a rule was classified

- **Seminar**: every data series the rule reads is a seminar indicator in `03_extract/indicators.jsonl`, and a seminar rule or indicator id is cited in `source_ref`. The script verifies that each cited id exists.
- **Project-made**: none of the series the rule reads is a seminar indicator, and no `rules.jsonl` rule names the topic. SPX is only the seminar's reference benchmark (`equity_sp500_index`), and module scores are project aggregates; neither counts as seminar evidence.
- **U**: the link is partial or topic-level (mixed series, a derived series, or a quantity the seminar covers under a different series), or the advisor direction contradicts the cited seminar rule (R105, R106). `source_ref` states why.
- **seminar_quality** (column in `rule-map.csv`, rows that cite a seminar rule only): `clean` = cited seminar rule is verified and gives a direction (14); `unverified_direction` = cited seminar rule has `needs_verification: true` and no direction, R079-R091 cite `rule_positioning_cot_use_extremes` (`03_extract/rules.jsonl:108`: "reversal risk or contrarian indicator depending on asset") (13); `contradicts` = R105, R106 (2). R090 and R091 read `COT_AGG_SPEC_Z`, a project-derived aggregate (noted in `source_ref`).
- **Evaluable**: every series the rule reads is among the 22 active registry series. Module scores always exist.
- Thresholds in seminar-bucket rules are project-set (for example `<= 35`); the seminar gives direction and topic, not these numbers. Two rules contradict the seminar: R105 and R106 read consumer sentiment trend-following, while the seminar says it is contrarian at extremes (`rule_consumer_confidence_extremes_contrarian`); they sit in bucket U.

## Buckets

| Bucket | Count | Example rule ids | Note |
|---|---|---|---|
| A | 5 | R019, R020, R021 (also R022, R111) | curve, WALCL |
| B | 22 | R008, R009, R079 | put/call (2), COT (13), ISM sub-indices (7) |
| C | 28 | R001, R002, R003 | equity, credit, FX, commodity rules on registry series or module scores |
| D | 60 | R005, R010, R011 | 40 need none of the 22, 20 need some |
| U | 11 | R006, R007, R017 | R023, R112, R105, R106 are evaluable; the other 7 are not |

U members: R006, R007, R017 (breadth, topic-only), R023 (policy rate), R102, R103 (ISM services mixed with manufacturing), R105, R106 (consumer sentiment, contradicts the seminar), R112 (WALCL with WRESBAL), R115, R116 (net liquidity, derived from WALCL).

## Missing inputs ranked by rules unlocked

74 distinct series that rules read are not among the 22. Ranking key: rules reading the series (upper bound on rules it touches), then rules that become evaluable if only this series is added ("sole"). This ranks; it does not recommend adding anything (D1 stays with the owner).

| # | Series | Rules reading it | Sole unlock | Seminar indicator | In registry_120 |
|---|---|---|---|---|---|
| 1 | ISM_PMI | 4 | 2 | yes | yes |
| 2 | ISM_NEW_ORDERS | 3 | 2 | yes | yes |
| 3 | EEM | 3 | 1 | no | yes |
| 4 | EM_HY_OAS | 3 | 1 | no | yes |
| 5 | EU_HY_OAS | 3 | 1 | no | yes |
| 6 | AUDUSD | 2 | 2 | no | yes |
| 7 | BRENT | 2 | 2 | no | yes |
| 8 | COT_AGG_SPEC_Z | 2 | 2 | yes | yes |
| 9 | DFII10 | 2 | 2 | no | yes |
| 10 | DGS2 | 2 | 2 | no | yes |
| 11 | GLOBAL_M2_PROXY | 2 | 2 | no | yes |
| 12 | HYG | 2 | 2 | no | no |
| 13 | ISM_PRICES | 2 | 2 | no | yes |
| 14 | NET_LIQ_FED | 2 | 2 | no | yes |
| 15 | PUTCALL_CBOE | 2 | 2 | yes | yes |
| 16-18 | SPX_200DMA_BREADTH, SPX_RISK_PREMIUM_ERP, TED_SPREAD (tied with 15) | 2 each | 2 each | no | yes |

- The ranking is flat: the top series reaches only 4 rules, and 49 of the 74 series are read by one rule each. No single series unlocks more than 2 rules alone.
- The full ranking (all 74) prints from the build script. 71 of the 74 are in `configs/registry_120.yaml`; HYG, LQD and DE10Y are not.
- The 18 seminar-bucket inputs missing for bucket B: PUTCALL_CBOE, 12 COT series, ISM_PMI, ISM_NEW_ORDERS, ISM_EMPLOYMENT, ISM_INVENTORIES, ISM_SUPPLIER_DELIV.
- Series map: 21 of the 22 series are read by at least one rule; NDX is read by none. HY_OAS is read by 10 rules, SPX by 5, DTWEXBGS by 5.

## Reconciliation with the earlier shadow run

Earlier: 9 fired + 38 false = 47 evaluable, 79 not evaluable (`playbook-integration-plan.md`, "Where we start"; reproduced with `analysis/shadow_advisor.py`: fired 9, skipped 79, false 38).

- The engine returns a non-None result for 47 rules when the 22 series are present. The script reproduces this number: 47.
- My evaluable count is 37. The 10 rules that differ are evaluated by the engine without a needed input, because the lambda uses `x or default` and returns a bool: R067, R068, R070, R073, R074, R075, R092, R102, R110, R125. R125 reads three stress series and runs on NFCI alone, so it is partly legitimate.
- R092 is one of the 9 fired rules. It fires because the COT series are absent ("positioning data stale"). The honest fired count is 8 real hits plus 1 missing-data flag.
- No rule is evaluable by inputs yet skipped by the engine (empty set).
- The earlier plan states 84 series referred to by the advisor, 63 not in the registry. The script finds 95 distinct series read, 21 in the 22 and 74 not (71 of those in registry_120, plan said 60). The gap of 11 is likely series the earlier count missed (the COT rules are built from a table, `rule_engine.py:442-455`). This explanation is unverified.
- `series-trace.csv` column `advisor_rule_mentions` counts mentions, `rules_reading_it` counts distinct rules; they differ for 18 series (for example HY_OAS 19 mentions, 10 rules).

## How to regenerate

```
cd /mnt/c/GitDev/Investment && ./.venv/Scripts/python.exe -I docs/machine-a/analysis/build_rule_map.py
```

The script imports the 126 rules from `ipos/advisor/rule_engine.py`, discovers the inputs of each rule by running its lambda against recording probe states, and checks every cited seminar id against `03_extract/`. It needs no warehouse and no network. Two runs give byte-identical CSVs. It prints bucket counts, the full missing-input ranking and the reconciliation numbers.
