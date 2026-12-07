---
okf_version: "0.2"
type: Handover
id: IPOS-HANDOVER-PIPELINE-VERIFICATION-CONTINUATION-2026-12-07
title: "Pipeline verification: prove the critical path real, one step at a time"
description: "Executable continuation handover. Carries out the detail-level, real-artifact verification of the critical path defined in HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md. Read-only until the operator says otherwise."
status: draft
as_of: 2026-12-07
tags: [ipos, critical-path, handover, verification, qa-game]
---

# Pipeline verification — step by step

Start prompt for a new chat: **Open `HANDOVER_PIPELINE_VERIFICATION_CONTINUATION_2026-12-07.md` from the repository root `C:\GitDev\Investment` and carry it out. I am the owner. Run one step, show me the real artifact and the cross-check, wait for my verdict, then move to the next step. Do not write to OpenProject or any source file without my word.**

## 0. Binding constraints (restated; a delegated chat may not see AGENTS.md)

- Read-only against `Sources/`, `data/warehouse.duckdb`, and any broker export. Inspect, never mutate.
- Branch `main` only, no feature branches or worktrees. The working tree already carries unrelated changes (check `git status` first) — leave them untouched; stage only files this handover's work actually produces.
- **An output counts as verified only if:** (1) a real file exists that opens and reads end to end, (2) at least one number in it is cross-checked by hand against an independent real source (FRED/Stooq directly, or the real broker PDF), (3) the artifact carries a real run timestamp, not a fixture replay presented as live.
- A green test, a passing script, or a prior handover's "PASS" claim is not evidence by itself. Find the artifact behind the claim.
- No holdings, amounts, account identifiers, or credentials leave this file or chat beyond what the operator already has open.
- Governing axiom unchanged: code computes every number; the LLM only narrates and cross-checks.

## 1. Context carried over from the macro handover

- The weekly primary output (`report.html` / `snapshot.json`) was **not found** by a depth-3 search of `data/` and `ipos/`. Found instead: `data/exports/automation_status.json` (modified 2026-12-05) and a stale `ipos/report/explorer.html` (2026-08-25). Resolve this first — the path may simply be wrong.
- The C-to-B contract is one file, `data/action_watch_register.json`, schema in `ipos/evidence/schemas.py:59-78`, consumed by `ipos/portfolio/decision.py:147-161`.
- Known gap, not yet operator-triaged: `decision.py:160` swallows any read/parse exception on the register and silently returns "no active alerts." Report this to the operator as a finding in step 3; do not fix it without their word.
- Broker statement PDF for reconciliation: operator confirmed it is in `Sources/` (read-only; locate the exact filename in step 2, do not guess).

## 2. Steps

### Step 1 — Prove A's real output
1. Find where the weekly runner actually writes its output (read `ipos/run.py` / the CLI entry point rather than guessing the path again).
2. Open the most recent real report (by file mtime, not by name match) and read it, not just confirm it exists.
3. Pick one indicator value in it. Cross-check that value by hand against FRED or Stooq directly (not against the repo's own cached archive).
4. Report: file path, mtime, the indicator checked, the independent value, match or mismatch.

### Step 2 — Prove B's reconciliation
1. Locate the real broker statement PDF in `Sources/` (ask the operator for the filename if more than one plausible candidate exists).
2. Open the latest portfolio reconciliation output (same "find by real mtime" rule as step 1).
3. Diff at least 3 real holdings (ticker, quantity, cost basis) between the PDF and the output, by hand.
4. Report: match count, mismatch count, and show the operator the actual lines compared.

### Step 3 — Prove/harden the C-to-B gate
1. Read `data/action_watch_register.json` as it exists right now. If it's empty or absent, say so — that itself is a finding (C has produced zero real gating signals so far, or the file was never populated).
2. If it has rows: take one real `instrument_or_topic` value and confirm by hand whether `ipos/portfolio/decision.py`'s sector matcher (and `configs/portfolio_mapping.yaml`) actually resolves it to a sector, or silently drops it.
3. Present the `decision.py:160` silent-failure finding to the operator explicitly. Ask: fix now (small, isolated change — log and fail loud instead of swallowing), defer, or accept as-is. Do not decide this yourself.
4. Report the verdict in the log below.

Stop after step 3. Steps 4+ are not pre-built — propose them to the operator only once 1-3 are verified, based on what was actually found, not on the macro handover's assumptions.

## 3. Verdict log (fill in as you go — this file is the record, don't create a separate log file)

| Step | Artifact checked | Real value found | Cross-check source | Verdict | Notes |
|---|---|---|---|---|---|
| 1 | `data/exports/snapshots/2026-12-04/snapshot.json` + `report.html` + `report.md` (mtime 2026-12-05 09:54 CET; run `OK` in `run_log` 08:54Z; `synthetic_data: false`, `degraded: true`). Path found via `ipos/report/html.py:1083` and `data/exports/automation_status.json`; the macro handover's "not found" was a depth-3 search miss (files sit at depth 4). | 13 of 22 indicators fresh. DGS10 = 5.08, T10Y2Y = 0.22, VIXCLS = 21.67. 9 of 22 stale (DFF, DTWEXBGS, HY_OAS, ICSA, IG_OAS, NFCI, UMCSENT, WALCL, WRESBAL), last obs 2026-07-17 (UMCSENT 2026-06-26). | FRED direct: DGS10 5.08 (12-03), T10Y2Y 0.22 (12-04). Yahoo `^VIX` direct: 21.67 (12-04); FRED VIXCLS lags one day (last row 12-03 = 18.46, equals Yahoo 12-03). Stooq blocked by bot-check, not bypassed. Stale series vs FRED on 2026-07-17: DFF warehouse 4.499 vs FRED 3.63; HY_OAS 3.8965 vs FRED 2.73. | **Proposed: PARTIAL.** Fresh values MATCH (3/3). Stale values MISMATCH (2/2 checked): not real data. *(operator verdict pending)* | Output exists and is real for 13/22 series. Warehouse `fact_observation` holds `synthetic@DFF@...` vintages with value 4.499, and every later "real" vintage (`DFF@2026-09-25` .. `DFF@2026-12-04`) carries the same 4.499 and the same 220 rows ending 2026-07-17: synthetic values re-stamped under real vintage names — the bug class `scripts/purge_synthetic.py` documents. Affected modules include Credit, Liquidity, Fundamentals, FX, RatesLiquidity. `automation_status.json` says `execution_status: OK` while the run log says `status=DEGRADED`. Not fixed, not diagnosed past this point. |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |

## Continuation

- **Goal:** operator has a verdict on steps 1-3, backed by real artifacts they've seen.
- **Input:** this file's verdict log; `HANDOVER_MACRO_CRITICAL_PATH_2026-12-07.md` for why these three steps were chosen.
- **Process and Skills:** none beyond direct file/code inspection; invoke the `openproject` skill only if step 3 requires reading Epic `#223` live, read-only.
- **Output:** filled verdict log; any accepted code fix proposed separately as its own small patch, reviewed before commit.
- **Redraft:** step 1's cross-check, shown to the operator before steps 2-3 proceed.
