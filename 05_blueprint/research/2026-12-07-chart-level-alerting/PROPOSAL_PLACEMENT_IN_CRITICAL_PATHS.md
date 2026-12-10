---
okf_version: "0.2"
type: Proposal
id: IPOS-PROPOSAL-CHART-ALERTING-PLACEMENT-2026-12-08
title: "Where chart-structure alerting belongs in the macro critical path, the critical-path page and the overview docs"
description: "Placement proposal for the new chart-structure alerting work, based on the 2026-12-08 deep research report. Nothing here is applied; each landing is an owner decision."
status: proposed
as_of: 2026-12-08
tags: [ipos, chart-alerting, critical-path, proposal, placement]
---

# Where chart-structure alerting goes

**Bottom line:** Put it on the critical path as a **new step 6, behind steps 1-3 of the macro path**, and on the critical-path page as **a separate group with no work package yet**. Only the part that does not touch the research-to-decision gate (a live data check and a geometry fixture) may start in parallel. Nothing is applied until you say so.

Source report: `05_blueprint/research/2026-12-07-chart-level-alerting/deepresearch_report/Automated Chart-Structure Detection to Alert Pipeline.md`. The report's numbers (stars, prices, "measured" benchmarks, the Stooq break) are the research agent's claims. Spot-check before relying on them (section 6).

## 1. What the research decided (one paragraph)

Build a hybrid: a weekly script proposes sloped lines, channels and zones from causal pivots; you approve them in one review; a 10-minute script watches only approved lines and sends Telegram alerts on state changes. All parts are SciPy, scikit-learn, TA-Lib, DuckDB and exchange_calendars plus about 600-900 lines of own code. The report estimates 5-6 build days for Phase 1 and 2-3 for the approval page. Elliott waves are excluded from alerts. A touched line is a trigger, not a forecast.

## 2. Facts from this repository that decide the placement (checked 2026-12-08)

| Fact | Evidence | Why it matters |
|---|---|---|
| The register gate swallows errors and reports "no alerts" | `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md` section 2: `except Exception: return []` at `decision.py:160` | Chart alerts written to the same register would vanish silently if the file broke. Fix first (macro step 3). |
| Register items have a class, `WATCH` or `ACTION`; only OPEN `ACTION` rows flip a sector to `HOLD (GATED)` | `ipos/evidence/schemas.py:59-70`; macro handover section 2 | Chart touches must be written as `WATCH`. An `ACTION` class would block buys on a line touch. |
| Matching to a sector uses the free-text field `instrument_or_topic` | macro handover section 2 | Chart symbols need a verified ticker-to-sector mapping, which is step 3's own open question. |
| The macro path says not to widen inputs to an unverified gate | macro handover section 5, item 4 | This is the rule that places the new work behind step 3. |
| Stooq is already failing for Machine A | `configs/registry.yaml:20-24` (Stooq returned an HTML block page); 18 Stooq entries remain in that file | Independently supports the report's finding. It also hits Machine A, not only the new work. |
| `yfinance` and `TA-Lib` are not listed in `pyproject.toml` | grep of `pyproject.toml` returned no line | A fresh install would fail the indicator engine and the loaders. |
| The critical-path page covers "building IPOS only" (Q6 recommendation A), one Epic #223 with nine tasks | `HANDOVER_CRITICAL_PATH_PAGE_2026-12-07.md` sections 1, 3, 5 | Chart alerting is a different subject and has no work package. It is not an output of #223. |

## 3. Placement in the macro critical path

Current order (macro handover section 5): 1 prove A's real output, 2 prove B's broker reconciliation, 3 prove and harden the C-to-B register gate, 4 only then widen C's intake, 5 infrastructure is off the path.

Proposed addition:

| New item | Position | Depends on | Why |
|---|---|---|---|
| **6. Chart-structure watchdog (Machine D proposal)** | after step 3; parallel to step 4 | step 3 passes (gate fails loud, sector mapping proven) | Its output enters the same register. |
| **6.0 Live harness and NVDA fixture** (report section 7.2 and test 1 of 8.2) | may start now, outside the path | none | Read-only data check and a pure-math test. It touches no register, no holdings and no gate. It answers the report's biggest gap: the live-market benchmark was **UNEXECUTED**. |
| **Side finding for step 1** | add to the Machine A verification | none | Stooq feeds 18 registry entries and is failing. Step 1 must say how many of the 22 inputs ride on it. |

Rule that stays: no chart alert reaches the decision gate before step 3 passes. Until then it can only go to Telegram as an advisory message.

## 4. Placement on the critical-path page (OpenProject #16)

- **Do not add to Epic #223.** Q6 option A fixes the page to research intake and evidence operations. Chart alerting is separate work.
- **Show it as one group below the residuals, "Proposed, no work package yet"**, in the same style as the "Done and reusable" group (Q4 option A): names only, dashed connectors, `no WP`.
- **If you want it tracked:** create one new Epic (OP) in project #16, "IPOS - Chart-Structure Alerting", with the tasks below. Creation needs the `openproject` skill's preview, your word for each write, and a reread. Order goes in as real `follows` relations, so the page can draw them solid.

| Task | Output (what you can open) | Follows | Done when |
|---|---|---|---|
| T0 Live data harness | one report on NVDA, SPY and a `.DE` stock: bar gaps, Yahoo delay, intraday wick behaviour | none | the three symbols run and you read the real file |
| T1 Geometry module and NVDA fixture | line values for the NVDA channel from stored anchors, matching the chart labels within 0.1% | T0 | the known-answer test passes and you compare three values with your chart |
| T2 Weekly proposer | review cards for 40-50 symbols, up to three proposed lines each | T1 | you review one week of real symbols and approve or reject |
| T3 10-minute watchdog, Telegram only | state-change messages, a daily "still running" message, stale-data warning | T1 and T2 | one dry run, then one real message on a real line |
| T4 Register wiring (`WATCH` rows only) | chart alerts appear in the weekly report and register | T3 and **macro step 3** | register read fails loudly on a bad file; sector mapping proven |
| T5 Approval page (browser) | one-click approve, reject and drag | T2 | optional; only if the weekly CLI review is too slow |

Residual, not started: pattern scanners and Elliott counts (the report excludes both from alerts).

## 5. Placement in the overview and state documents

| Document | Proposed edit (one line each; owner word first) |
|---|---|
| `PROJECT_STATE.md` | One row: "Chart-structure alerting: research report done 2026-12-08; nothing built; sequenced behind register-gate hardening." Update at session end, as that file's rule requires. |
| `06_modular_pipeline_alignment/00_INDEX.md` | One row naming the proposed Machine D and its hand-off: writes `WATCH` rows to the register; reads Machine A's regime only. |
| `05_blueprint/specs/COMPONENT_LEDGER.md` and a new `05_blueprint/specs/chart-watchdog.md` | A spec in the same form as the four existing component specs, with a ledger row "unbuilt, research done". Do not edit the existing four. |
| `docs/machine-a/` overview | No edit, except one cross-reference line on the Stooq problem if the Machine A verification confirms it. |
| M16 and M17 plans (`05_blueprint/research/2026-08-28-modular-rebuild/implementation-plans/`) | Do not change. They are historical. Link the new report as their successor in the spec above. |
| `HANDOVER_SPEC_REVIEW_CONTINUATION_2026-12-07.md` | Optional: add a fifth chat prompt for this component after the spec exists. |

## 6. Spot-checks before trusting the report

Five claims decide money or build time. Each is cheap to check:

1. Stooq automated access is broken (the registry already hints at this; confirm with one pull).
2. TradingView plan alert limits and prices (current plan page, your account).
3. `yfinance` intraday for `.DE` stocks: delay and gaps (this is T0).
4. DegenView star count was corrected from 298 to 74-132. Low stakes.
5. The NVDA fit (`P0 = 3.397`, `W = 1.955797`) reproduces from the screenshot labels. Your own calculator can check it in two minutes.

## 7. Questions for you (reply by letter; silence takes the default)

**Q1. Where does the work sit?** A new step 6 behind macro step 3, with T0 and T1 allowed to start now (default). B Start everything after step 3. C Start everything now.
**Q2. Track it in OpenProject?** A Show it on the page as "proposed, no work package" first; create the Epic after you have seen it (default). B Create the Epic and tasks now. C Keep it out of OpenProject.
**Q3. Alert class.** A Chart alerts are `WATCH` only, never `ACTION` (default). B Allow `ACTION` after 30 clean days.
**Q4. Stooq.** A Add the Stooq check to the Machine A verification (default). B Handle it only inside the new work.
**Q5. Specs and state files.** A Write the spec and the one-line rows in section 5 after your word (default). B Leave the repo untouched for now.

## 8. QMD index state

Measured 2026-12-08 with `qmd status`, `qmd update`, `qmd embed` and a structured `qmd query` (`intent:/lex:/vec:`):

- `qmd update`: all 77 collections re-indexed (exit 0). The report, the proposal and the bundle are in collection `ipos-former-blueprints`.
- `qmd embed` (all collections): exit 1 with no error text, twice. Pending fell only from 8,612 to 3,114 chunks. The remaining chunks sit in other collections.
- `qmd embed -c ipos-former-blueprints`: 200 chunks from 20 documents embedded, exit 0. This collection has no pending vectors.
- Vector query for the report's topic: the report is hit 1 (score 100%, `#4ee6a6`), ahead of the 2026-08 user stories (62%).
- Open: the global embed failure in the other collections is not diagnosed. Re-run per collection if one of them matters.
